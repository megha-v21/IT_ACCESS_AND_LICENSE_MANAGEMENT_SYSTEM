from dataclasses import dataclass
from datetime import date
from enum import Enum


class ReturnCondition(Enum):
    GOOD = "GOOD"
    DAMAGED = "DAMAGED"


@dataclass
class Assignment:
    serial_number: str
    employee_id: str
    assigned_date: date
    returned_date: date | None = None
    return_condition: ReturnCondition | None = None
    due_back_on: date | None = None

    @property
    def is_active(self) -> bool:
        return self.returned_date is None
