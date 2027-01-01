from pathlib import Path

from models.ai_plan import AIPlan, OveragePolicy, PlanType
from repositories.ai_plan_repository import InMemoryAIPlanRepository
from repositories.json_store import JsonFileStore


def plan_to_dict(plan: AIPlan) -> dict:
    return {
        "plan_id": plan.plan_id,
        "provider": plan.provider,
        "plan_type": plan.plan_type.value,
        "monthly_token_budget": plan.monthly_token_budget,
        "cost_per_1k_tokens": plan.cost_per_1k_tokens,
        "seat_cost": plan.seat_cost,
        "overage_policy": plan.overage_policy.value,
        "billing_day": plan.billing_day,
    }


def plan_from_dict(data: dict) -> AIPlan:
    return AIPlan(
        plan_id=data["plan_id"],
        provider=data["provider"],
        plan_type=PlanType(data["plan_type"]),
        monthly_token_budget=data["monthly_token_budget"],
        cost_per_1k_tokens=data["cost_per_1k_tokens"],
        seat_cost=data["seat_cost"],
        overage_policy=OveragePolicy(data["overage_policy"]),
        billing_day=data["billing_day"],
    )


class JsonAIPlanRepository(InMemoryAIPlanRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        for record in self._store.load():
            plan = plan_from_dict(record)
            self._plans[plan.plan_id] = plan

    def add(self, plan: AIPlan) -> None:
        super().add(plan)
        self._save()

    def _save(self) -> None:
        self._store.save([plan_to_dict(p) for p in self._plans.values()])