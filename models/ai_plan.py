from dataclasses import dataclass
from enum import Enum


class PlanType(Enum):
    SEAT_BASED = "SEAT_BASED"
    USAGE_BASED = "USAGE_BASED"
    HYBRID = "HYBRID"


class OveragePolicy(Enum):
    HARD_CAP = "HARD_CAP"
    SOFT_CAP = "SOFT_CAP"
    TOP_UP_REQUIRED = "TOP_UP_REQUIRED"


@dataclass
class AIPlan:
    plan_id: str
    provider: str
    plan_type: PlanType
    monthly_token_budget: int
    cost_per_1k_tokens: float
    seat_cost: int
    overage_policy: OveragePolicy
    billing_day: int
