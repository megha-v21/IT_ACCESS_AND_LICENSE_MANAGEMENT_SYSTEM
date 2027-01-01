from exceptions import AppError
from models.ai_plan import OveragePolicy
from models.employee import Employee
from models.token_allocation import TargetType
from repositories.ai_seat_repository import IAISeatRepository
from repositories.allocation_repository import IAllocationRepository
from services.ai_plan_service import AIPlanService


class AIRequestValidator:
    """Checks the AI-specific rules of a request before it is stored."""

    def __init__(
        self,
        plans: AIPlanService,
        seats: IAISeatRepository,
        allocations: IAllocationRepository,
    ) -> None:
        self._plans = plans
        self._seats = seats
        self._allocations = allocations

    def validate_access(self, employee: Employee, item: str) -> str:
        plan = self._plans.get_plan(item)
        if self._seats.get(plan.plan_id, employee.employee_id) is not None:
            raise AppError(f"You already have access to {plan.plan_id}.")
        return plan.plan_id

    def validate_increase(
        self, employee: Employee, item: str, tokens: int | None
    ) -> str:
        plan = self._plans.get_plan(item)
        if plan.overage_policy != OveragePolicy.TOP_UP_REQUIRED:
            raise AppError(
                f"{plan.plan_id} does not take token increase requests "
                f"(its overage policy is {plan.overage_policy.value})."
            )
        if tokens is None or tokens < 1:
            raise AppError("Say how many extra tokens you need.")
        if self._seats.get(plan.plan_id, employee.employee_id) is None:
            raise AppError(f"You do not have access to {plan.plan_id}.")
        if self._allocations.get(
            plan.plan_id, TargetType.USER, employee.employee_id
        ) is None:
            raise AppError(
                f"You have no personal token budget on {plan.plan_id}. "
                "Ask an administrator to allocate one."
            )
        return plan.plan_id
