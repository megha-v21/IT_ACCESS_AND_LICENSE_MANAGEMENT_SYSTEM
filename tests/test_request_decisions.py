import unittest
from datetime import date

from exceptions import AppError
from models.delegation import Delegation
from models.employee import Employee, EmployeeStatus, Role
from models.request import RequestStatus, RequestType
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.project_repository import InMemoryProjectRepository
from repositories.request_repository import InMemoryRequestRepository
from services.approver_service import ApproverService
from services.request_service import RequestService

TODAY = date(2026, 12, 23)


def make_employee(employee_id: str, manager_id: str | None = None) -> Employee:
    return Employee(
        employee_id=employee_id,
        name=f"Person {employee_id}",
        department="IT",
        role=Role.EMPLOYEE,
        password_hash="unused",
        manager_id=manager_id,
    )


class NoAssignments:
    """License requests never ask about held assets, so nothing is needed."""

    def holds_asset_type(self, employee_id, asset_type) -> bool:
        return False


class RequestDecisionTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        self.delegations = InMemoryDelegationRepository()
        self.requests = InMemoryRequestRepository()
        approvers = ApproverService(
            self.employees, InMemoryProjectRepository(), self.delegations
        )
        self.service = RequestService(
            self.requests, self.employees, approvers, NoAssignments()
        )
        # E101 reports to E050. E060 may be a delegate. E070 is unrelated.
        for employee in (
            make_employee("E050"),
            make_employee("E101", manager_id="E050"),
            make_employee("E060"),
            make_employee("E070"),
        ):
            self.employees.add(employee)
        self.request = self.service.submit_request(
            "E101", RequestType.LICENSE, "IDE Pro", "Needed for work", TODAY
        )

    def delegate_to_e060(self, start=date(2026, 12, 20), end=date(2026, 12, 31)):
        self.delegations.add(Delegation("E050", "E060", start, end))

    def test_stored_approver_can_approve(self):
        result = self.service.approve_request("R1001", "E050", TODAY, "Fine")
        self.assertEqual(result.status, RequestStatus.APPROVED)
        self.assertEqual(result.decided_on, TODAY)
        self.assertEqual(result.decision_comment, "Fine")

    def test_active_delegate_can_approve(self):
        self.delegate_to_e060()
        result = self.service.approve_request("R1001", "E060", TODAY)
        self.assertEqual(result.status, RequestStatus.APPROVED)

    def test_expired_delegate_cannot_approve(self):
        self.delegate_to_e060(date(2026, 12, 1), date(2026, 12, 10))
        with self.assertRaises(AppError):
            self.service.approve_request("R1001", "E060", TODAY)

    def test_unrelated_person_cannot_approve(self):
        with self.assertRaises(AppError):
            self.service.approve_request("R1001", "E070", TODAY)

    def test_requester_cannot_approve_own_request(self):
        with self.assertRaises(AppError):
            self.service.approve_request("R1001", "E101", TODAY)

    def test_inactive_approver_cannot_decide(self):
        self.employees.get("E050").status = EmployeeStatus.EXITED
        with self.assertRaises(AppError):
            self.service.approve_request("R1001", "E050", TODAY)

    def test_reject_requires_a_comment(self):
        with self.assertRaises(AppError):
            self.service.reject_request("R1001", "E050", TODAY, "   ")

    def test_reject_with_comment_records_it(self):
        result = self.service.reject_request(
            "R1001", "E050", TODAY, "Budget frozen"
        )
        self.assertEqual(result.status, RequestStatus.REJECTED)
        self.assertEqual(result.decision_comment, "Budget frozen")

    def test_cannot_decide_twice(self):
        self.service.approve_request("R1001", "E050", TODAY)
        with self.assertRaises(AppError):
            self.service.reject_request(
                "R1001", "E050", TODAY, "Changed my mind")
        self.assertEqual(
            self.service.get_request("R1001").status, RequestStatus.APPROVED
        )

    def test_refused_decision_leaves_request_pending(self):
        with self.assertRaises(AppError):
            self.service.approve_request("R1001", "E070", TODAY, "Sneaky")
        request = self.service.get_request("R1001")
        self.assertEqual(request.status, RequestStatus.PENDING_APPROVAL)
        self.assertIsNone(request.decision_comment)

    def test_unknown_request_is_refused(self):
        with self.assertRaises(AppError):
            self.service.approve_request("R9999", "E050", TODAY)

    def test_requester_can_cancel_while_pending(self):
        result = self.service.cancel_request("R1001", "E101", TODAY)
        self.assertEqual(result.status, RequestStatus.CANCELLED)

    def test_other_person_cannot_cancel(self):
        with self.assertRaises(AppError):
            self.service.cancel_request("R1001", "E070", TODAY)

    def test_cannot_cancel_after_approval(self):
        self.service.approve_request("R1001", "E050", TODAY)
        with self.assertRaises(AppError):
            self.service.cancel_request("R1001", "E101", TODAY)

    def test_pending_list_covers_approver_and_delegate_but_not_decided(self):
        self.delegate_to_e060()
        self.service.submit_request(
            "E101", RequestType.LICENSE, "Design Suite", "Work", TODAY
        )
        self.service.approve_request("R1001", "E050", TODAY)
        for person in ("E050", "E060"):
            pending = self.service.pending_for_approver(person, TODAY)
            self.assertEqual([r.request_id for r in pending], ["R1002"])
        self.assertEqual(self.service.pending_for_approver("E070", TODAY), [])

    def test_requests_for_employee_lists_only_their_own(self):
        self.assertEqual(len(self.service.requests_for_employee("E101")), 1)
        self.assertEqual(self.service.requests_for_employee("E070"), [])


if __name__ == "__main__":
    unittest.main()
