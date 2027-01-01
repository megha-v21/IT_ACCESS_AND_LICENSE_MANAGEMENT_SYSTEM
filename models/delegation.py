from dataclasses import dataclass
from datetime import date


@dataclass
class Delegation:
    """While active, requests meant for approver_id go to delegate_id."""

    approver_id: str
    delegate_id: str
    start_date: date
    end_date: date

    def is_active_on(self, day: date) -> bool:
        return self.start_date <= day <= self.end_date