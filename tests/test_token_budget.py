import tempfile
import unittest
from pathlib import Path

from exceptions import AppError
from models.ai_plan import OveragePolicy, PlanType
from models.employee import Employee, EmployeeStatus, Role
from models.token_allocation import TargetType
from repositories.ai_plan_repository import InMemoryAIPlanRepository
from repositories.allocation_repository import InMemoryAllocationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.json_allocation_repository import JsonAllocationRepository
from services.ai_plan_service import AIPlanService
from services.token_budget_service import TokenBudgetService

BUDGET = 5_000_000


def make_employee(employee_id: str, department: str) -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}",
        department=department, role=Role.EMPLOYEE, password_hash="unused",
    )


def make_plan_service() -> AIPlanService:
    plans = AIPlanService(InMemoryAIPlanRepository())
    plans.add_plan(
        "AI1", "AssistantCo Team", PlanType.HYBRID, BUDGET, 0.02, 1500,
        OveragePolicy.TOP_UP_REQUIRED, 1,
    )
    return plans


class TokenBudgetServiceTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        self.employees.add(make_employee("E101", "Engineering"))
        self.employees.add(make_employee("E102", "Sales"))
        self.service = TokenBudgetService(
            make_plan_service(), InMemoryAllocationRepository(), self.employees
        )

    def test_department_allocation_reports_the_unallocated_tokens(self):
        result = self.service.allocate(
            "AI1", TargetType.DEPARTMENT, "Engineering", 3_000_000
        )
        self.assertEqual(result.unallocated_tokens, 2_000_000)

    def test_exceeding_the_plan_budget_says_by_how_much(self):
        self.service.allocate("AI1", TargetType.DEPARTMENT,
                              "Engineering", 3_000_000)
        with self.assertRaises(AppError) as error:
            self.service.allocate("AI1", TargetType.USER, "E101", 2_500_000)
        self.assertIn("500000", str(error.exception))

    def test_allocating_the_whole_budget_is_allowed(self):
        result = self.service.allocate(
            "AI1", TargetType.DEPARTMENT, "Engineering", BUDGET
        )
        self.assertEqual(result.unallocated_tokens, 0)

    def test_allocating_again_replaces_the_old_amount(self):
        self.service.allocate("AI1", TargetType.DEPARTMENT,
                              "Engineering", 3_000_000)
        result = self.service.allocate(
            "AI1", TargetType.DEPARTMENT, "Engineering", 4_000_000
        )
        self.assertEqual(result.unallocated_tokens, 1_000_000)
        self.assertEqual(len(self.service.list_allocations("AI1")), 1)

    def test_refused_allocation_keeps_the_old_amount(self):
        self.service.allocate("AI1", TargetType.DEPARTMENT,
                              "Engineering", 3_000_000)
        with self.assertRaises(AppError):
            self.service.allocate(
                "AI1", TargetType.DEPARTMENT, "Engineering", BUDGET + 1
            )
        self.assertEqual(self.service.unallocated_tokens("AI1"), 2_000_000)

    def test_department_and_user_budgets_share_the_same_total(self):
        self.service.allocate("AI1", TargetType.DEPARTMENT,
                              "Engineering", 3_000_000)
        self.service.allocate("AI1", TargetType.USER, "E102", 1_000_000)
        self.assertEqual(self.service.unallocated_tokens("AI1"), 1_000_000)

    def test_department_name_is_stored_as_employees_spell_it(self):
        result = self.service.allocate(
            "AI1", TargetType.DEPARTMENT, "engineering", 1_000
        )
        self.assertEqual(result.allocation.target_id, "Engineering")

    def test_unknown_department_is_refused(self):
        with self.assertRaises(AppError):
            self.service.allocate(
                "AI1", TargetType.DEPARTMENT, "Marketing", 1_000)

    def test_unknown_user_is_refused(self):
        with self.assertRaises(AppError):
            self.service.allocate("AI1", TargetType.USER, "E999", 1_000)

    def test_inactive_user_is_refused(self):
        self.employees.get("E101").status = EmployeeStatus.EXITED
        with self.assertRaises(AppError):
            self.service.allocate("AI1", TargetType.USER, "E101", 1_000)

    def test_unknown_plan_is_refused(self):
        with self.assertRaises(AppError):
            self.service.allocate("AI9", TargetType.USER, "E101", 1_000)

    def test_zero_tokens_are_refused(self):
        with self.assertRaises(AppError):
            self.service.allocate("AI1", TargetType.USER, "E101", 0)

    def test_allocations_are_listed_per_plan(self):
        self.service.allocate("AI1", TargetType.USER, "E101", 1_000)
        self.service.allocate("AI1", TargetType.USER, "E102", 2_000)
        listed = {
            a.target_id: a.tokens for a in self.service.list_allocations("AI1")}
        self.assertEqual(listed, {"E101": 1_000, "E102": 2_000})


class JsonAllocationRepositoryTest(unittest.TestCase):
    def test_allocations_survive_a_restart(self):
        employees = InMemoryEmployeeRepository()
        employees.add(make_employee("E101", "Engineering"))
        plans = make_plan_service()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "allocations.json"
            first = TokenBudgetService(
                plans, JsonAllocationRepository(path), employees)
            first.allocate("AI1", TargetType.DEPARTMENT,
                           "Engineering", 3_000_000)
            second = TokenBudgetService(
                plans, JsonAllocationRepository(path), employees)
            self.assertEqual(second.unallocated_tokens("AI1"), 2_000_000)


if __name__ == "__main__":
    unittest.main()
