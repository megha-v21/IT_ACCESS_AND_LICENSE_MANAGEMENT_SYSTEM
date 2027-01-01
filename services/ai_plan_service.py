from exceptions import AppError
from models.ai_plan import AIPlan, OveragePolicy, PlanType
from repositories.ai_plan_repository import IAIPlanRepository


class AIPlanService:
    def __init__(self, repository: IAIPlanRepository) -> None:
        self._repository = repository

    def add_plan(
        self,
        plan_id: str,
        provider: str,
        plan_type: PlanType,
        monthly_token_budget: int,
        cost_per_1k_tokens: float,
        seat_cost: int,
        overage_policy: OveragePolicy,
        billing_day: int,
    ) -> AIPlan:
        plan_id = plan_id.strip().upper()
        provider = provider.strip()
        if not plan_id or not provider:
            raise AppError("Plan ID and provider are required.")
        if monthly_token_budget < 1:
            raise AppError("The monthly token budget must be at least 1.")
        if cost_per_1k_tokens < 0 or seat_cost < 0:
            raise AppError("Costs cannot be negative.")
        if not 1 <= billing_day <= 28:
            raise AppError("The billing day must be between 1 and 28.")
        if plan_type == PlanType.SEAT_BASED and seat_cost <= 0:
            raise AppError("A seat-based plan needs a seat cost.")
        if plan_type == PlanType.USAGE_BASED and cost_per_1k_tokens <= 0:
            raise AppError("A usage-based plan needs a cost per 1,000 tokens.")
        if plan_type == PlanType.HYBRID and (
            seat_cost <= 0 or cost_per_1k_tokens <= 0
        ):
            raise AppError(
                "A hybrid plan needs both a seat cost and a cost per 1,000 tokens."
            )
        plan = AIPlan(
            plan_id, provider, plan_type, monthly_token_budget,
            cost_per_1k_tokens, seat_cost, overage_policy, billing_day,
        )
        self._repository.add(plan)  # refuses a duplicate ID
        return plan

    def get_plan(self, plan_id: str) -> AIPlan:
        plan = self._repository.get(plan_id.strip().upper())
        if plan is None:
            raise AppError(f"AI plan {plan_id.strip()} not found.")
        return plan

    def list_plans(self) -> list[AIPlan]:
        return self._repository.list_all()
