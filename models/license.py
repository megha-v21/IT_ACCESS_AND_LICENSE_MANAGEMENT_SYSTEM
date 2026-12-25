from dataclasses import dataclass, field
from datetime import date


@dataclass
class License:
    license_id: str
    software_name: str
    total_seats: int
    expiry_date: date
    cost: int
    holders: list[str] = field(default_factory=list)

    @property
    def seats_used(self) -> int:
        return len(self.holders)

    @property
    def utilization_percent(self) -> int:
        return round(100 * self.seats_used / self.total_seats)
