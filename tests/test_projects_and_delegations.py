import unittest
from datetime import date

from exceptions import AppError
from models.employee import Employee, EmployeeStatus, Role
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.project_repository import InMemoryProjectRepository
from services.delegation_service import DelegationService
from services.project_service import ProjectService


def make_employee(employee_id: str) -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}",
        department="IT", role=Role.MANAGER, password_hash="unused",
    )


class ProjectServiceTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        self.employees.add(make_employee("E050"))
        self.service = ProjectService(
            InMemoryProjectRepository(), self.employees)

    def test_project_is_added_with_a_capitalised_id(self):
        project = self.service.add_project("p-alpha", "Alpha", "E050")
        self.assertEqual(project.project_id, "P-ALPHA")
        self.assertEqual(len(self.service.list_projects()), 1)

    def test_unknown_manager_is_refused(self):
        with self.assertRaises(AppError):
            self.service.add_project("P-ALPHA", "Alpha", "E999")

    def test_inactive_manager_is_refused(self):
        self.employees.get("E050").status = EmployeeStatus.EXITED
        with self.assertRaises(AppError):
            self.service.add_project("P-ALPHA", "Alpha", "E050")

    def test_duplicate_project_is_refused(self):
        self.service.add_project("P-ALPHA", "Alpha", "E050")
        with self.assertRaises(AppError):
            self.service.add_project("p-alpha", "Other", "E050")

    def test_blank_name_is_refused(self):
        with self.assertRaises(AppError):
            self.service.add_project("P-ALPHA", "  ", "E050")


class DelegationServiceTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        for employee_id in ("E050", "E060", "E070"):
            self.employees.add(make_employee(employee_id))
        self.service = DelegationService(
            InMemoryDelegationRepository(), self.employees
        )
        self.start, self.end = date(2026, 12, 20), date(2026, 12, 31)

    def test_delegate_is_saved(self):
        self.service.set_delegate("E050", "E060", self.start, self.end)
        found = self.service.delegations_for("E050")
        self.assertEqual([d.delegate_id for d in found], ["E060"])

    def test_cannot_delegate_to_yourself(self):
        with self.assertRaises(AppError):
            self.service.set_delegate("E050", "E050", self.start, self.end)

    def test_unknown_delegate_is_refused(self):
        with self.assertRaises(AppError):
            self.service.set_delegate("E050", "E999", self.start, self.end)

    def test_inactive_delegate_is_refused(self):
        self.employees.get("E060").status = EmployeeStatus.EXITED
        with self.assertRaises(AppError):
            self.service.set_delegate("E050", "E060", self.start, self.end)

    def test_end_before_start_is_refused(self):
        with self.assertRaises(AppError):
            self.service.set_delegate("E050", "E060", self.end, self.start)

    def test_delegations_are_listed_per_approver(self):
        self.service.set_delegate("E050", "E060", self.start, self.end)
        self.assertEqual(self.service.delegations_for("E070"), [])


if __name__ == "__main__":
    unittest.main()
