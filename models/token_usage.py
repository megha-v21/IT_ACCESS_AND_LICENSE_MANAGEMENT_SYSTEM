from dataclasses import dataclass
from datetime import date


@dataclass
class TokenUsage:
    plan_id: str
    employee_id: str
    model: str
    tokens_in: int
    tokens_out: int
    used_on: date

    @property
    def total(self) -> int:
        return self.tokens_in + self.tokens_out
