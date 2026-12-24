from dataclasses import dataclass
from enum import Enum


class TargetType(Enum):
    DEPARTMENT = "DEPARTMENT"
    USER = "USER"


@dataclass
class TokenAllocation:
    plan_id: str
    target_type: TargetType
    target_id: str
    tokens: int
