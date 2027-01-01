from dataclasses import dataclass
from datetime import date

import config
from exceptions import AppError
from models.ai_plan import AIPlan, OveragePolicy
from models.alert import Alert, AlertType
from models.employee import Employee, EmployeeStatus
from models.token_allocation import TargetType
from models.token_usage import TokenUsage
from models.top_up import BudgetLevel
from repositories.allocation_repository import IAllocationRepository
from repositories.employee_repository import IEmployeeRepository
from repositories.top_up_repository import ITopUpRepository
from repositories.usage_repository import IUsageRepository
from services.ai_plan_service import AIPlanService
from services.notification_service import INotificationService
from services.overage_policy import (
    DEFAULT_POLICIES,
    IOveragePolicy,
    OverageContext,
)
from utils.billing import cycle_start


@dataclass(frozen=True)
class UsageResult:
    usage: TokenUsage
    plan_used: int
    plan_limit: int
    user_used: int
    user_limit: int | None
    department_used_percent: int | None
    alerts: list[str]


@dataclass(frozen=True)
class _Level:
    kind: BudgetLevel
    target_id: str
    name: str
    limit: int
    used_before: int


class TokenUsageService:
    def __init__(
        self,
        plans: AIPlanService,
        allocations: IAllocationRepository,
        usages: IUsageRepository,
        top_ups: ITopUpRepository,
        employees: IEmployeeRepository,
        notifier: INotificationService,
        policies: dict[OveragePolicy, IOveragePolicy] | None = None,
    ) -> None:
        self._plans = plans
        self._allocations = allocations
        self._usages = usages
        self._top_ups = top_ups
        self._employees = employees
        self._notifier = notifier
        self._policies = policies or DEFAULT_POLICIES

    def record_usage(
        self,
        plan_id: str,
        employee_id: str,
        model: str,
        tokens_in: int,
        tokens_out: int,
        used_on: date,
    ) -> UsageResult:
        plan = self._plans.get_plan(plan_id)
        employee = self._employees.get(employee_id.strip())
        if employee is None:
            raise AppError(f"Employee {employee_id.strip()} not found.")
        if employee.status != EmployeeStatus.ACTIVE:
            raise AppError(f"{employee.name} is not active.")
        model = model.strip()
        if not model:
            raise AppError("The model name is required.")
        if tokens_in < 0 or tokens_out < 0:
            raise AppError("Token counts cannot be negative.")
        total = tokens_in + tokens_out
        if total < 1:
            raise AppError("Usage must be at least 1 token.")

        start = cycle_start(used_on, plan.billing_day)
        cycle_usages = self._cycle_usages(plan, start)
        levels = self._levels(plan, employee, cycle_usages)
        policy = self._policies[plan.overage_policy]

        # Check every level first, so a blocked record leaves nothing behind.
        overage_messages = []
        for level in levels:
            after = level.used_before + total
            if after > level.limit:
                approved = self._top_ups.approved_tokens(
                    plan.plan_id, level.kind, level.target_id, start
                )
                warning = policy.check(
                    OverageContext(level.name, level.limit, approved, after)
                )
                if warning:
                    overage_messages.append(warning)

        usage = TokenUsage(
            plan.plan_id, employee.employee_id, model,
            tokens_in, tokens_out, used_on,
        )
        self._usages.add(usage)

        threshold_messages = []
        for level in levels:
            after = level.used_before + total
            for percent in config.TOKEN_ALERT_THRESHOLDS:
                if level.used_before * 100 < percent * level.limit <= after * 100:
                    threshold_messages.append(
                        f"{level.name} has crossed {percent}% of its token budget"
                    )

        for message in overage_messages:
            self._notifier.send(
                Alert(AlertType.TOKEN_OVER_BUDGET, plan.plan_id, message)
            )
        for message in threshold_messages:
            self._notifier.send(
                Alert(AlertType.TOKEN_THRESHOLD, plan.plan_id, message)
            )

        return self._result(
            usage, levels, cycle_usages, employee, total,
            overage_messages + threshold_messages,
        )

    def _cycle_usages(self, plan: AIPlan, start: date) -> list[TokenUsage]:
        return [
            u for u in self._usages.list_for_plan(plan.plan_id)
            if cycle_start(u.used_on, plan.billing_day) == start
        ]

    def _levels(
        self, plan: AIPlan, employee: Employee, usages: list[TokenUsage]
    ) -> list[_Level]:
        department_of = {
            e.employee_id: e.department for e in self._employees.list_all()}
        levels = [_Level(
            BudgetLevel.PLAN, plan.plan_id, f"Plan {plan.plan_id}",
            plan.monthly_token_budget, sum(u.total for u in usages),
        )]
        department = self._allocations.get(
            plan.plan_id, TargetType.DEPARTMENT, employee.department
        )
        if department is not None:
            used = sum(
                u.total for u in usages
                if department_of.get(u.employee_id) == employee.department
            )
            levels.append(_Level(
                BudgetLevel.DEPARTMENT, employee.department,
                employee.department, department.tokens, used,
            ))
        user = self._allocations.get(
            plan.plan_id, TargetType.USER, employee.employee_id
        )
        if user is not None:
            used = sum(u.total for u in usages if u.employee_id ==
                       employee.employee_id)
            levels.append(_Level(
                BudgetLevel.USER, employee.employee_id,
                f"{employee.name} ({employee.employee_id})", user.tokens, used,
            ))
        return levels

    @staticmethod
    def _result(
        usage: TokenUsage,
        levels: list[_Level],
        cycle_usages: list[TokenUsage],
        employee: Employee,
        total: int,
        alerts: list[str],
    ) -> UsageResult:
        by_kind = {level.kind: level for level in levels}
        plan_level = by_kind[BudgetLevel.PLAN]
        user_level = by_kind.get(BudgetLevel.USER)
        department_level = by_kind.get(BudgetLevel.DEPARTMENT)
        user_used = sum(
            u.total for u in cycle_usages if u.employee_id == employee.employee_id
        ) + total
        department_percent = None
        if department_level is not None:
            department_percent = round(
                (department_level.used_before + total) *
                100 / department_level.limit
            )
        return UsageResult(
            usage=usage,
            plan_used=plan_level.used_before + total,
            plan_limit=plan_level.limit,
            user_used=user_used,
            user_limit=user_level.limit if user_level else None,
            department_used_percent=department_percent,
            alerts=alerts,
        )
