from dataclasses import dataclass
from datetime import date
from enum import Enum


class BudgetLevel(Enum):
    PLAN = "PLAN"
    DEPARTMENT = "DEPARTMENT"
    USER = "USER"


@dataclass
class TopUp:
    plan_id: str
    level: BudgetLevel
    target_id: str  # the plan ID itself for PLAN level
    tokens: int
    cycle_start: date
