import tempfile
import unittest
from datetime import date
from pathlib import Path

from exceptions import AppError
from models.ai_plan import OveragePolicy, PlanType
from models.employee import Employee, EmployeeStatus, Role
from models.token_allocation import TargetType
from models.token_usage import TokenUsage
from models.top_up import BudgetLevel, TopUp
from repositories.ai_plan_repository import InMemoryAIPlanRepository
from repositories.allocation_repository import InMemoryAllocationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.json_top_up_repository import JsonTopUpRepository
from repositories.json_usage_repository import JsonUsageRepository
from repositories.top_up_repository import InMemoryTopUpRepository
from repositories.usage_repository import InMemoryUsageRepository
from services.ai_plan_service import AIPlanService
from services.token_budget_service import TokenBudgetService
from services.token_usage_service import TokenUsageService
from utils.billing import cycle_length_days, cycle_start, next_cycle_start

DEC_10 = date(2026, 12, 10)
CYCLE = date(2026, 12, 1)


class RecordingNotifier:
    def __init__(self) -> None:
        self.received = []

    def send(self, alert) -> None:
        self.received.append(alert)


def make_employee(employee_id: str, department: str = "Engineering") -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}",
        department=department, role=Role.EMPLOYEE, password_hash="unused",
    )


class UsageTestBase(unittest.TestCase):
    policy = OveragePolicy.HARD_CAP

    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        for employee in (
            make_employee("E101"),
            make_employee("E102"),
            make_employee("E103", "Sales"),
        ):
            self.employees.add(employee)
        plans = AIPlanService(InMemoryAIPlanRepository())
        plans.add_plan(
            "AI1", "AssistantCo", PlanType.HYBRID, 1_000_000, 0.02, 1500,
            self.policy, 1,
        )
        allocations = InMemoryAllocationRepository()
        budgets = TokenBudgetService(plans, allocations, self.employees)
        budgets.allocate("AI1", TargetType.DEPARTMENT, "Engineering", 600_000)
        budgets.allocate("AI1", TargetType.USER, "E101", 300_000)
        self.usages = InMemoryUsageRepository()
        self.top_ups = InMemoryTopUpRepository()
        self.notifier = RecordingNotifier()
        self.service = TokenUsageService(
            plans, allocations, self.usages, self.top_ups,
            self.employees, self.notifier,
        )

    def use(self, employee_id: str, tokens: int, day: date = DEC_10):
        half = tokens // 2
        return self.service.record_usage(
            "AI1", employee_id, "large", half, tokens - half, day
        )

    def saved_records(self) -> int:
        return len(self.usages.list_for_plan("AI1"))


class UsageRecordingTest(UsageTestBase):
    def test_usage_is_recorded_and_totalled(self):
        result = self.use("E101", 100_000)
        self.assertEqual(result.user_used, 100_000)
        self.assertEqual(result.user_limit, 300_000)
        self.assertEqual(result.plan_used, 100_000)
        self.assertEqual(self.saved_records(), 1)

    def test_usage_adds_up_across_records(self):
        self.use("E101", 100_000)
        result = self.use("E101", 50_000)
        self.assertEqual(result.user_used, 150_000)

    def test_user_without_an_allocation_has_no_user_limit(self):
        result = self.use("E102", 1_000)
        self.assertIsNone(result.user_limit)

    def test_crossing_half_of_the_user_budget_raises_an_alert(self):
        result = self.use("E101", 160_000)
        self.assertTrue(
            any("50%" in a and "(E101)" in a for a in result.alerts))

    def test_each_threshold_alerts_only_once(self):
        self.use("E101", 160_000)
        quiet = self.use("E101", 20_000)
        self.assertEqual(quiet.alerts, [])
        later = self.use("E101", 70_000)
        self.assertTrue(any("80%" in a for a in later.alerts))
        self.assertFalse(any("50%" in a for a in later.alerts))

    def test_one_record_can_cross_several_thresholds(self):
        result = self.use("E101", 300_000)
        user_alerts = [a for a in result.alerts if "(E101)" in a]
        self.assertEqual(len(user_alerts), 3)

    def test_department_threshold_and_percentage(self):
        self.use("E101", 250_000)
        result = self.use("E102", 250_000)
        self.assertTrue(
            any("Engineering has crossed 80%" in a for a in result.alerts)
        )
        self.assertEqual(result.department_used_percent, 83)

    def test_alerts_are_sent_through_the_notifier(self):
        result = self.use("E101", 160_000)
        self.assertEqual(len(self.notifier.received), len(result.alerts))

    def test_hard_cap_allows_exactly_the_budget_and_blocks_more(self):
        self.use("E101", 300_000)
        with self.assertRaises(AppError):
            self.use("E101", 1)
        self.assertEqual(self.saved_records(), 1)

    def test_blocked_record_saves_nothing_and_alerts_nobody(self):
        with self.assertRaises(AppError):
            self.use("E101", 300_001)
        self.assertEqual(self.saved_records(), 0)
        self.assertEqual(self.notifier.received, [])

    def test_the_plan_budget_is_enforced_for_users_without_allocations(self):
        self.use("E103", 1_000_000)
        with self.assertRaises(AppError):
            self.use("E103", 1)

    def test_hard_cap_ignores_approved_top_ups(self):
        self.top_ups.add(
            TopUp("AI1", BudgetLevel.USER, "E101", 100_000, CYCLE))
        with self.assertRaises(AppError):
            self.use("E101", 350_000)

    def test_a_new_billing_cycle_resets_usage(self):
        self.use("E101", 300_000, DEC_10)
        result = self.use("E101", 300_000, date(2027, 1, 5))
        self.assertEqual(result.user_used, 300_000)

    def test_unknown_employee_is_refused(self):
        with self.assertRaises(AppError):
            self.use("E999", 1_000)

    def test_inactive_employee_is_refused(self):
        self.employees.get("E101").status = EmployeeStatus.EXITED
        with self.assertRaises(AppError):
            self.use("E101", 1_000)

    def test_unknown_plan_is_refused(self):
        with self.assertRaises(AppError):
            self.service.record_usage("AI9", "E101", "large", 1, 1, DEC_10)

    def test_blank_model_is_refused(self):
        with self.assertRaises(AppError):
            self.service.record_usage("AI1", "E101", "  ", 1, 1, DEC_10)

    def test_negative_tokens_are_refused(self):
        with self.assertRaises(AppError):
            self.service.record_usage("AI1", "E101", "large", -1, 5, DEC_10)

    def test_zero_tokens_are_refused(self):
        with self.assertRaises(AppError):
            self.service.record_usage("AI1", "E101", "large", 0, 0, DEC_10)


class SoftCapTest(UsageTestBase):
    policy = OveragePolicy.SOFT_CAP

    def test_usage_over_the_budget_is_allowed_with_an_alert(self):
        result = self.use("E101", 350_000)
        self.assertEqual(self.saved_records(), 1)
        self.assertTrue(
            any("over its token budget" in a for a in result.alerts))
        self.assertEqual(len(self.notifier.received), len(result.alerts))


class TopUpRequiredTest(UsageTestBase):
    policy = OveragePolicy.TOP_UP_REQUIRED

    def test_blocks_without_an_approved_top_up(self):
        self.use("E101", 300_000)
        with self.assertRaises(AppError):
            self.use("E101", 1)

    def test_allows_usage_covered_by_an_approved_top_up(self):
        self.top_ups.add(
            TopUp("AI1", BudgetLevel.USER, "E101", 100_000, CYCLE))
        result = self.use("E101", 350_000)
        self.assertEqual(self.saved_records(), 1)
        self.assertFalse(
            any("over its token budget" in a for a in result.alerts))

    def test_blocks_usage_beyond_the_top_up(self):
        self.top_ups.add(TopUp("AI1", BudgetLevel.USER, "E101", 10_000, CYCLE))
        with self.assertRaises(AppError):
            self.use("E101", 320_000)

    def test_top_up_for_another_cycle_does_not_count(self):
        self.top_ups.add(
            TopUp("AI1", BudgetLevel.USER, "E101", 100_000, date(2026, 11, 1))
        )
        with self.assertRaises(AppError):
            self.use("E101", 350_000)

    def test_top_up_for_another_person_does_not_count(self):
        self.top_ups.add(
            TopUp("AI1", BudgetLevel.USER, "E102", 100_000, CYCLE))
        with self.assertRaises(AppError):
            self.use("E101", 350_000)

    def test_plan_level_top_up_raises_the_plan_limit(self):
        self.use("E103", 1_000_000)
        self.top_ups.add(TopUp("AI1", BudgetLevel.PLAN, "AI1", 5_000, CYCLE))
        self.use("E103", 5_000)
        with self.assertRaises(AppError):
            self.use("E103", 1)


class BillingCycleTest(unittest.TestCase):
    def test_cycle_starts_on_the_billing_day_of_the_same_month(self):
        self.assertEqual(cycle_start(date(2026, 12, 14), 1), date(2026, 12, 1))

    def test_a_day_before_the_billing_day_is_in_the_previous_cycle(self):
        self.assertEqual(cycle_start(date(2026, 12, 10), 15),
                         date(2026, 11, 15))

    def test_the_billing_day_itself_starts_the_new_cycle(self):
        self.assertEqual(cycle_start(date(2026, 12, 15), 15),
                         date(2026, 12, 15))

    def test_a_cycle_can_start_in_the_previous_year(self):
        self.assertEqual(cycle_start(date(2027, 1, 3), 15), date(2026, 12, 15))

    def test_next_cycle_rolls_over_the_year(self):
        self.assertEqual(next_cycle_start(date(2026, 12, 1)), date(2027, 1, 1))

    def test_cycle_length_follows_the_month(self):
        self.assertEqual(cycle_length_days(date(2026, 12, 1)), 31)
        self.assertEqual(cycle_length_days(date(2027, 2, 1)), 28)


class JsonRepositoriesTest(unittest.TestCase):
    def test_usage_survives_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "usage.json"
            usage = TokenUsage("AI1", "E101", "large", 100, 200, DEC_10)
            JsonUsageRepository(path).add(usage)
            self.assertEqual(JsonUsageRepository(
                path).list_for_plan("AI1"), [usage])

    def test_top_up_survives_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "top_ups.json"
            JsonTopUpRepository(path).add(
                TopUp("AI1", BudgetLevel.USER, "E101", 5_000, CYCLE)
            )
            repository = JsonTopUpRepository(path)
            self.assertEqual(
                repository.approved_tokens(
                    "AI1", BudgetLevel.USER, "E101", CYCLE),
                5_000,
            )


if __name__ == "__main__":
    unittest.main()
