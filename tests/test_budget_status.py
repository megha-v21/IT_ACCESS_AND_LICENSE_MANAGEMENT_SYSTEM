import unittest
from datetime import date

from exceptions import AppError
from models.ai_plan import OveragePolicy, PlanType
from models.ai_seat import AISeat
from models.alert import AlertType
from models.employee import Employee, Role
from models.token_usage import TokenUsage
from repositories.ai_plan_repository import InMemoryAIPlanRepository
from repositories.ai_seat_repository import InMemoryAISeatRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.usage_repository import InMemoryUsageRepository
from services.ai_plan_service import AIPlanService
from services.budget_status_service import BudgetStatusService, RiskLevel

TODAY = date(2026, 12, 14)
BUDGET = 5_000_000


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


class StatusTestBase(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        for employee in (
            make_employee("E101"), make_employee("E102"),
            make_employee("E104"), make_employee("E105"),
            make_employee("E103", "Sales"),
        ):
            self.employees.add(employee)
        plans = AIPlanService(InMemoryAIPlanRepository())
        plans.add_plan(
            "AI1", "AssistantCo", PlanType.HYBRID, BUDGET, 0.02, 1500,
            OveragePolicy.SOFT_CAP, 1,
        )
        self.usages = InMemoryUsageRepository()
        self.seats = InMemoryAISeatRepository()
        self.notifier = RecordingNotifier()
        self.service = BudgetStatusService(
            plans, self.usages, self.seats, self.employees, self.notifier
        )

    def use(self, employee_id: str, tokens: int, day: date) -> None:
        self.usages.add(TokenUsage(
            "AI1", employee_id, "large", tokens, 0, day))

    def give_seat(self, employee_id: str, granted_on: date) -> None:
        self.seats.add(AISeat("AI1", employee_id, granted_on))


class StatusAndForecastTest(StatusTestBase):
    def test_the_documents_example(self):
        self.use("E101", 2_400_000, date(2026, 12, 10))
        status = self.service.get_status("AI1", TODAY)
        self.assertEqual(status.budget, BUDGET)
        self.assertEqual(status.used, 2_400_000)
        self.assertEqual(status.used_percent, 48)
        self.assertEqual(status.forecast_month_end, 5_314_286)
        self.assertEqual(status.overrun_risk, RiskLevel.HIGH)

    def test_the_first_day_counts_as_one_elapsed_day(self):
        self.use("E101", 100_000, date(2026, 12, 1))
        status = self.service.get_status("AI1", date(2026, 12, 1))
        self.assertEqual(status.forecast_month_end, 3_100_000)

    def test_low_risk(self):
        self.use("E101", 100_000, date(2026, 12, 10))
        self.assertEqual(
            self.service.get_status("AI1", TODAY).overrun_risk, RiskLevel.LOW
        )

    def test_medium_risk(self):
        self.use("E101", 1_900_000, date(2026, 12, 10))
        status = self.service.get_status("AI1", TODAY)
        self.assertEqual(status.forecast_month_end, 4_207_143)
        self.assertEqual(status.overrun_risk, RiskLevel.MEDIUM)

    def test_usage_from_an_earlier_cycle_is_not_counted(self):
        self.use("E101", 900_000, date(2026, 11, 20))
        self.assertEqual(self.service.get_status("AI1", TODAY).used, 0)

    def test_usage_after_today_is_not_counted(self):
        self.use("E101", 900_000, date(2026, 12, 20))
        self.assertEqual(self.service.get_status("AI1", TODAY).used, 0)

    def test_unknown_plan_is_refused(self):
        with self.assertRaises(AppError):
            self.service.get_status("AI9", TODAY)


class IdleSeatTest(StatusTestBase):
    def test_old_usage_makes_the_seat_idle(self):
        self.give_seat("E101", date(2026, 10, 1))
        self.use("E101", 1_000, date(2026, 11, 1))
        self.assertEqual(self.service.idle_seats("AI1", TODAY), ["E101"])

    def test_recent_usage_keeps_the_seat_active(self):
        self.give_seat("E101", date(2026, 10, 1))
        self.use("E101", 1_000, date(2026, 12, 10))
        self.assertEqual(self.service.idle_seats("AI1", TODAY), [])

    def test_thirty_days_without_usage_is_idle_and_twenty_nine_is_not(self):
        self.give_seat("E101", date(2026, 10, 1))
        self.give_seat("E102", date(2026, 10, 1))
        self.use("E101", 1_000, date(2026, 11, 14))  # 30 days ago
        self.use("E102", 1_000, date(2026, 11, 15))  # 29 days ago
        self.assertEqual(self.service.idle_seats("AI1", TODAY), ["E101"])

    def test_a_new_seat_without_usage_is_not_idle_yet(self):
        self.give_seat("E101", date(2026, 12, 1))
        self.assertEqual(self.service.idle_seats("AI1", TODAY), [])

    def test_an_old_seat_never_used_is_idle(self):
        self.give_seat("E101", date(2026, 11, 1))
        self.assertEqual(self.service.idle_seats("AI1", TODAY), ["E101"])

    def test_people_without_a_seat_are_never_listed(self):
        self.give_seat("E101", date(2026, 12, 1))
        self.assertEqual(self.service.idle_seats("AI1", TODAY), [])

    def test_status_includes_the_idle_seats(self):
        self.give_seat("E101", date(2026, 11, 1))
        self.assertEqual(self.service.get_status(
            "AI1", TODAY).idle_seats, ["E101"])


class HeavyUserTest(StatusTestBase):
    def team_usage(self, heavy: int, others: int) -> None:
        day = date(2026, 12, 10)
        self.use("E101", heavy, day)
        for employee_id in ("E102", "E104", "E105"):
            self.use(employee_id, others, day)

    def test_user_above_three_times_the_others_is_flagged(self):
        self.team_usage(100_000, 10_000)
        flagged = self.service.heavy_users("AI1", TODAY)
        self.assertEqual([h.employee_id for h in flagged], ["E101"])
        self.assertEqual(flagged[0].team_average, 10_000)

    def test_exactly_three_times_is_not_flagged(self):
        self.team_usage(30_000, 10_000)
        self.assertEqual(self.service.heavy_users("AI1", TODAY), [])

    def test_a_team_that_is_too_small_is_not_compared(self):
        self.use("E101", 100_000, date(2026, 12, 10))
        self.use("E102", 10_000, date(2026, 12, 10))
        self.assertEqual(self.service.heavy_users("AI1", TODAY), [])

    def test_other_departments_are_not_mixed_in(self):
        self.team_usage(100_000, 10_000)
        self.use("E103", 1_000_000, date(2026, 12, 10))
        flagged = self.service.heavy_users("AI1", TODAY)
        self.assertEqual([h.employee_id for h in flagged], ["E101"])

    def test_only_the_current_cycle_counts(self):
        self.use("E101", 100_000, date(2026, 11, 20))
        for employee_id in ("E102", "E104", "E105"):
            self.use(employee_id, 10_000, date(2026, 12, 10))
        self.assertEqual(self.service.heavy_users("AI1", TODAY), [])


class RunChecksTest(StatusTestBase):
    def test_a_quiet_plan_sends_nothing(self):
        self.give_seat("E101", date(2026, 12, 1))
        self.use("E101", 1_000, date(2026, 12, 10))
        self.assertEqual(self.service.run_checks(TODAY), [])
        self.assertEqual(self.notifier.received, [])

    def test_an_overrun_forecast_raises_an_alert(self):
        self.use("E101", 2_400_000, date(2026, 12, 10))
        alerts = self.service.run_checks(TODAY)
        self.assertEqual([a.alert_type for a in alerts],
                         [AlertType.AI_OVERRUN_RISK])
        self.assertEqual(self.notifier.received, alerts)

    def test_an_idle_seat_raises_an_alert(self):
        self.give_seat("E101", date(2026, 11, 1))
        alerts = self.service.run_checks(TODAY)
        self.assertEqual([a.alert_type for a in alerts],
                         [AlertType.AI_IDLE_SEAT])
        self.assertEqual(alerts[0].entity, "E101")

    def test_a_heavy_user_raises_an_alert(self):
        day = date(2026, 12, 10)
        self.use("E101", 100_000, day)
        for employee_id in ("E102", "E104", "E105"):
            self.use(employee_id, 10_000, day)
        alerts = self.service.run_checks(TODAY)
        self.assertEqual([a.alert_type for a in alerts],
                         [AlertType.AI_HEAVY_USER])


if __name__ == "__main__":
    unittest.main()
