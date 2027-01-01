from datetime import date

from exceptions import AppError
from models.ai_plan import OveragePolicy
from models.token_allocation import TargetType
from models.top_up import BudgetLevel, TopUp
from repositories.top_up_repository import ITopUpRepository
from services.ai_plan_service import AIPlanService
from services.token_budget_service import TokenBudgetService
from utils.billing import cycle_start


class TopUpService:
    def __init__(
        self,
        plans: AIPlanService,
        budgets: TokenBudgetService,
        top_ups: ITopUpRepository,
    ) -> None:
        self._plans = plans
        self._budgets = budgets
        self._top_ups = top_ups

    def grant_top_up(
        self,
        plan_id: str,
        level: BudgetLevel,
        target_id: str,
        tokens: int,
        today: date,
    ) -> TopUp:
        plan = self._plans.get_plan(plan_id)
        if plan.overage_policy != OveragePolicy.TOP_UP_REQUIRED:
            raise AppError(
                f"{plan.plan_id} does not use top-ups "
                f"(its overage policy is {plan.overage_policy.value})."
            )
        if tokens < 1:
            raise AppError("The number of tokens must be at least 1.")

        if level == BudgetLevel.PLAN:
            target = plan.plan_id
        elif level == BudgetLevel.USER:
            target = self._budgets.resolve_target(TargetType.USER, target_id)
        else:
            target = self._budgets.resolve_target(TargetType.DEPARTMENT, target_id)

        top_up = TopUp(
            plan.plan_id, level, target, tokens,
            cycle_start(today, plan.billing_day),
        )
        self._top_ups.add(top_up)
        return top_up
