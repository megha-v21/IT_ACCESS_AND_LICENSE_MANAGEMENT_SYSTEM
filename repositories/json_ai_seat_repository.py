from datetime import date
from pathlib import Path

from models.ai_seat import AISeat
from repositories.ai_seat_repository import InMemoryAISeatRepository
from repositories.json_store import JsonFileStore


def seat_to_dict(seat: AISeat) -> dict:
    return {
        "plan_id": seat.plan_id,
        "employee_id": seat.employee_id,
        "granted_on": seat.granted_on.isoformat(),
    }


def seat_from_dict(data: dict) -> AISeat:
    return AISeat(
        plan_id=data["plan_id"],
        employee_id=data["employee_id"],
        granted_on=date.fromisoformat(data["granted_on"]),
    )


class JsonAISeatRepository(InMemoryAISeatRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        for record in self._store.load():
            super().add(seat_from_dict(record))

    def add(self, seat: AISeat) -> None:
        super().add(seat)
        self._save()

    def remove(self, plan_id: str, employee_id: str) -> None:
        super().remove(plan_id, employee_id)
        self._save()

    def _save(self) -> None:
        self._store.save([seat_to_dict(s) for s in self._seats.values()])
