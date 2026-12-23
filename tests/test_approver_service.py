import unittest
from datetime import date

from exceptions import AppError
from models.delegation import Delegation
from models.employee import Employee, EmployeeStatus, Role
from models.project import Project
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.project_repository import InMemoryProjectRepository
from services.approver_service import ApproverService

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


class ApproverServiceTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        self.projects = InMemoryProjectRepository()
        self.delegations = InMemoryDelegationRepository()
        self.service = ApproverService(
            self.employees, self.projects, self.delegations
        )
        # E101 reports to E050, who reports to E010. E060 and E070 are others.
        for employee in (
            make_employee("E010"),
            make_employee("E050", manager_id="E010"),
            make_employee("E101", manager_id="E050"),
            make_employee("E060"),
            make_employee("E070"),
        ):
            self.employees.add(employee)
        self.requester = self.employees.get("E101")

    def test_direct_manager_approves_by_default(self):
        approver = self.service.find_approver(self.requester, None)
        self.assertEqual(approver.employee_id, "E050")

    def test_project_manager_approves_when_a_project_is_given(self):
        self.projects.add(Project("P-ALPHA", "Alpha", "E070"))
        approver = self.service.find_approver(self.requester, "P-ALPHA")
        self.assertEqual(approver.employee_id, "E070")

    def test_unknown_project_is_refused(self):
        with self.assertRaises(AppError):
            self.service.find_approver(self.requester, "P-NOPE")

    def test_no_manager_is_refused(self):
        top = self.employees.get("E010")
        with self.assertRaises(AppError):
            self.service.find_approver(top, None)

    def test_project_manager_requesting_goes_to_their_own_manager(self):
        self.projects.add(Project("P-ALPHA", "Alpha", "E101"))
        approver = self.service.find_approver(self.requester, "P-ALPHA")
        self.assertEqual(approver.employee_id, "E050")

    def test_request_still_belongs_to_the_approver_when_a_delegate_is_active(self):
        self.delegations.add(
            Delegation("E050", "E060", date(2026, 12, 20), date(2026, 12, 31))
        )
        approver = self.service.find_approver(self.requester, None)
        self.assertEqual(approver.employee_id, "E050")

    def test_inactive_approver_is_refused(self):
        self.employees.get("E050").status = EmployeeStatus.EXITED
        with self.assertRaises(AppError):
            self.service.find_approver(self.requester, None)

    def test_acting_approver_is_the_delegate_while_active(self):
        self.delegations.add(
            Delegation("E050", "E060", date(2026, 12, 20), date(2026, 12, 31))
        )
        self.assertEqual(
            self.service.acting_approver_id("E050", TODAY), "E060")

    def test_acting_approver_is_the_approver_when_no_delegation_applies(self):
        self.delegations.add(
            Delegation("E050", "E060", date(2026, 12, 1), date(2026, 12, 10))
        )
        self.assertEqual(
            self.service.acting_approver_id("E050", TODAY), "E050")


if __name__ == "__main__":
    unittest.main()
