import unittest
from datetime import date

from exceptions import AppError
from models.asset import AssetType
from models.employee import Employee, EmployeeStatus, Role
from models.project import Project
from models.request import RequestStatus, RequestType
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.project_repository import InMemoryProjectRepository
from repositories.request_repository import InMemoryRequestRepository
from services.approver_service import ApproverService
from services.request_service import RequestService

TODAY = date(2026, 12, 23)
SOME_TYPE = next(iter(AssetType))  # works whatever your asset types are


def make_employee(employee_id: str, manager_id: str | None = None) -> Employee:
    return Employee(
        employee_id=employee_id,
        name=f"Person {employee_id}",
        department="IT",
        role=Role.EMPLOYEE,
        password_hash="unused",
        manager_id=manager_id,
    )


class FakeAssignments:
    """Stands in for AssignmentService: it only answers holds_asset_type."""

    def __init__(self) -> None:
        self.held: set[tuple[str, AssetType]] = set()

    def holds_asset_type(self, employee_id: str, asset_type: AssetType) -> bool:
        return (employee_id, asset_type) in self.held


class RequestServiceTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        self.projects = InMemoryProjectRepository()
        self.requests = InMemoryRequestRepository()
        self.assignments = FakeAssignments()
        approvers = ApproverService(
            self.employees, self.projects, InMemoryDelegationRepository()
        )
        self.service = RequestService(
            self.requests, self.employees, approvers, self.assignments
        )
        for employee in (
            make_employee("E010"),
            make_employee("E050", manager_id="E010"),
            make_employee("E101", manager_id="E050"),
            make_employee("E070"),
        ):
            self.employees.add(employee)

    def submit_license(self, item="IDE Pro", reason="Needed for work", **extra):
        return self.service.submit_request(
            "E101", RequestType.LICENSE, item, reason, TODAY, **extra
        )

    def test_submit_creates_pending_request_for_the_manager(self):
        request = self.submit_license()
        self.assertEqual(request.request_id, "R1001")
        self.assertEqual(request.status, RequestStatus.PENDING_APPROVAL)
        self.assertEqual(request.approver_id, "E050")
        self.assertEqual(request.created_on, TODAY)

    def test_ids_continue_in_sequence(self):
        self.submit_license("IDE Pro")
        second = self.submit_license("Design Suite")
        self.assertEqual(second.request_id, "R1002")

    def test_unknown_employee_is_refused(self):
        with self.assertRaises(AppError):
            self.service.submit_request(
                "E999", RequestType.LICENSE, "IDE Pro", "Work", TODAY
            )

    def test_inactive_employee_is_refused(self):
        self.employees.get("E101").status = EmployeeStatus.OFFBOARDING
        with self.assertRaises(AppError):
            self.submit_license()

    def test_blank_reason_is_refused(self):
        with self.assertRaises(AppError):
            self.submit_license(reason="   ")

    def test_needed_by_in_the_past_is_refused(self):
        with self.assertRaises(AppError):
            self.submit_license(needed_by=date(2026, 12, 1))

    def test_duplicate_pending_request_is_refused(self):
        self.submit_license("IDE Pro")
        with self.assertRaises(AppError):
            self.submit_license("ide pro")

    def test_new_request_allowed_after_previous_was_cancelled(self):
        first = self.submit_license("IDE Pro")
        first.change_status(RequestStatus.CANCELLED)
        self.requests.update(first)
        second = self.submit_license("IDE Pro")
        self.assertEqual(second.request_id, "R1002")

    def test_unknown_asset_type_is_refused(self):
        with self.assertRaises(AppError):
            self.service.submit_request(
                "E101", RequestType.ASSET, "TIME MACHINE", "Work", TODAY
            )

    def test_replacement_is_flagged_when_the_type_is_already_held(self):
        self.assignments.held.add(("E101", SOME_TYPE))
        request = self.service.submit_request(
            "E101", RequestType.ASSET, SOME_TYPE.value, "Old one broke", TODAY
        )
        self.assertTrue(request.is_replacement)

    def test_not_a_replacement_when_the_type_is_not_held(self):
        request = self.service.submit_request(
            "E101", RequestType.ASSET, SOME_TYPE.value, "New joiner", TODAY
        )
        self.assertFalse(request.is_replacement)

    def test_token_increase_is_not_supported_yet(self):
        with self.assertRaises(AppError):
            self.service.submit_request(
                "E101", RequestType.AI_TOKEN_INCREASE, "More tokens", "Work", TODAY
            )

    def test_project_request_goes_to_the_project_manager(self):
        self.projects.add(Project("P-ALPHA", "Alpha", "E070"))
        request = self.submit_license(project_id="P-ALPHA")
        self.assertEqual(request.approver_id, "E070")

    def test_failed_submit_stores_nothing(self):
        with self.assertRaises(AppError):
            self.submit_license(project_id="P-NOPE")
        self.assertEqual(self.requests.list_all(), [])


if __name__ == "__main__":
    unittest.main()
