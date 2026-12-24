from dataclasses import dataclass

from exceptions import AppError
from models.employee import EmployeeStatus
from models.token_allocation import TargetType, TokenAllocation
from repositories.allocation_repository import IAllocationRepository
from repositories.employee_repository import IEmployeeRepository
from services.ai_plan_service import AIPlanService


@dataclass(frozen=True)
class AllocationResult:
    allocation: TokenAllocation
    unallocated_tokens: int


class TokenBudgetService:
    def __init__(
        self,
        plans: AIPlanService,
        allocations: IAllocationRepository,
        employees: IEmployeeRepository,
    ) -> None:
        self._plans = plans
        self._allocations = allocations
        self._employees = employees

    def allocate(
        self,
        plan_id: str,
        target_type: TargetType,
        target_id: str,
        tokens: int,
    ) -> AllocationResult:
        plan = self._plans.get_plan(plan_id)
        if tokens < 1:
            raise AppError("The number of tokens must be at least 1.")
        target_id = self._resolve_target(target_type, target_id)

        # Everything already allocated, except what this target held before.
        others = sum(
            a.tokens
            for a in self._allocations.list_for_plan(plan.plan_id)
            if not (a.target_type == target_type and a.target_id == target_id)
        )
        total = others + tokens
        if total > plan.monthly_token_budget:
            raise AppError(
                "Allocation exceeds the plan budget by "
                f"{total - plan.monthly_token_budget} tokens."
            )

        allocation = TokenAllocation(
            plan.plan_id, target_type, target_id, tokens)
        self._allocations.save(allocation)
        return AllocationResult(allocation, plan.monthly_token_budget - total)

    def list_allocations(self, plan_id: str) -> list[TokenAllocation]:
        plan = self._plans.get_plan(plan_id)
        return self._allocations.list_for_plan(plan.plan_id)

    def unallocated_tokens(self, plan_id: str) -> int:
        plan = self._plans.get_plan(plan_id)
        used = sum(
            a.tokens for a in self._allocations.list_for_plan(plan.plan_id))
        return plan.monthly_token_budget - used

    def _resolve_target(self, target_type: TargetType, target_id: str) -> str:
        target_id = target_id.strip()
        if target_type == TargetType.USER:
            employee = self._employees.get(target_id)
            if employee is None:
                raise AppError(f"Employee {target_id} not found.")
            if employee.status != EmployeeStatus.ACTIVE:
                raise AppError(f"{employee.name} is not active.")
            return employee.employee_id

        departments = {e.department for e in self._employees.list_all()}
        for department in departments:
            if department.casefold() == target_id.casefold():
                return department  # the spelling employees actually use
        raise AppError(f"Department {target_id} does not exist.")
