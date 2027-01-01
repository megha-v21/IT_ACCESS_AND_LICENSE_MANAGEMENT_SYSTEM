from dataclasses import dataclass
from datetime import date


@dataclass
class AISeat:
    plan_id: str
    employee_id: str
    granted_on: date
