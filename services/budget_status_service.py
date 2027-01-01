from dataclasses import dataclass
from datetime import date
from enum import Enum

import config
from models.alert import Alert, AlertType
from models.ai_plan import AIPlan
from models.token_usage import TokenUsage
from repositories.ai_seat_repository import IAISeatRepository
from repositories.employee_repository import IEmployeeRepository
from repositories.usage_repository import IUsageRepository
from services.ai_plan_service import AIPlanService
from services.notification_service import INotificationService
from utils.billing import cycle_length_days, cycle_start


class RiskLevel(Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass(frozen=True)
class PlanStatus:
    plan_id: str
    budget: int
    used: int
    used_percent: int
    forecast_month_end: int
    overrun_risk: RiskLevel
    idle_seats: list[str]


@dataclass(frozen=True)
class HeavyUser:
    employee_id: str
    department: str
    used: int
    team_average: int


class BudgetStatusService:
    def __init__(
        self,
        plans: AIPlanService,
        usages: IUsageRepository,
        seats: IAISeatRepository,
        employees: IEmployeeRepository,
        notifier: INotificationService,
    ) -> None:
        self._plans = plans
        self._usages = usages
        self._seats = seats
        self._employees = employees
        self._notifier = notifier

    def get_status(self, plan_id: str, today: date) -> PlanStatus:
        plan = self._plans.get_plan(plan_id)
        start = cycle_start(today, plan.billing_day)
        used = sum(u.total for u in self._cycle_usages(plan, start, today))
        budget = plan.monthly_token_budget

        elapsed = (today - start).days + 1
        forecast = (used * cycle_length_days(start) + elapsed // 2) // elapsed
        return PlanStatus(
            plan_id=plan.plan_id,
            budget=budget,
            used=used,
            used_percent=(used * 100 + budget // 2) // budget,
            forecast_month_end=forecast,
            overrun_risk=self._risk(forecast, budget),
            idle_seats=self.idle_seats(plan.plan_id, today),
        )

    def idle_seats(self, plan_id: str, today: date) -> list[str]:
        plan = self._plans.get_plan(plan_id)
        last_used: dict[str, date] = {}
        for usage in self._usages.list_for_plan(plan.plan_id):
            if usage.used_on > today:
                continue
            known = last_used.get(usage.employee_id)
            if known is None or usage.used_on > known:
                last_used[usage.employee_id] = usage.used_on

        idle = []
        for seat in self._seats.list_for_plan(plan.plan_id):
            # A new seat counts from the day it was granted.
            reference = max(
                last_used.get(seat.employee_id,
                              seat.granted_on), seat.granted_on
            )
            if (today - reference).days >= config.IDLE_SEAT_DAYS:
                idle.append(seat.employee_id)
        return sorted(idle)

    def heavy_users(self, plan_id: str, today: date) -> list[HeavyUser]:
        plan = self._plans.get_plan(plan_id)
        start = cycle_start(today, plan.billing_day)
        department_of = {
            e.employee_id: e.department for e in self._employees.list_all()
        }

        per_user: dict[str, int] = {}
        for usage in self._cycle_usages(plan, start, today):
            per_user[usage.employee_id] = (
                per_user.get(usage.employee_id, 0) + usage.total
            )

        teams: dict[str, dict[str, int]] = {}
        for employee_id, used in per_user.items():
            department = department_of.get(employee_id)
            if department is not None:
                teams.setdefault(department, {})[employee_id] = used

        flagged = []
        for department, members in teams.items():
            for employee_id, used in members.items():
                others = [v for k, v in members.items() if k != employee_id]
                if len(others) < config.HEAVY_USER_MIN_OTHERS:
                    continue
                # used > factor * average(others), without floating point
                if used * len(others) > config.HEAVY_USER_FACTOR * sum(others):
                    flagged.append(HeavyUser(
                        employee_id, department, used,
                        round(sum(others) / len(others)),
                    ))
        return sorted(flagged, key=lambda h: h.employee_id)

    def run_checks(self, today: date) -> list[Alert]:
        alerts: list[Alert] = []
        for plan in self._plans.list_plans():
            status = self.get_status(plan.plan_id, today)
            if status.overrun_risk == RiskLevel.HIGH:
                alerts.append(Alert(
                    AlertType.AI_OVERRUN_RISK, plan.plan_id,
                    f"{plan.plan_id} is forecast to use "
                    f"{status.forecast_month_end} of {status.budget} tokens "
                    "by the end of this billing cycle",
                ))
            for employee_id in status.idle_seats:
                alerts.append(Alert(
                    AlertType.AI_IDLE_SEAT, employee_id,
                    f"{employee_id} has not used {plan.plan_id} for "
                    f"{config.IDLE_SEAT_DAYS} days. Consider reclaiming the seat",
                ))
            for heavy in self.heavy_users(plan.plan_id, today):
                alerts.append(Alert(
                    AlertType.AI_HEAVY_USER, heavy.employee_id,
                    f"{heavy.employee_id} used {heavy.used} tokens on "
                    f"{plan.plan_id}, more than {config.HEAVY_USER_FACTOR} times "
                    f"the {heavy.department} average of the others "
                    f"({heavy.team_average})",
                ))
        for alert in alerts:
            self._notifier.send(alert)
        return alerts

    def _cycle_usages(
        self, plan: AIPlan, start: date, today: date
    ) -> list[TokenUsage]:
        return [
            u for u in self._usages.list_for_plan(plan.plan_id)
            if u.used_on <= today and cycle_start(u.used_on, plan.billing_day) == start
        ]

    @staticmethod
    def _risk(forecast: int, budget: int) -> RiskLevel:
        if forecast > budget:
            return RiskLevel.HIGH
        if forecast * 100 >= 80 * budget:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW
