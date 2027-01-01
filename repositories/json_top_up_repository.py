from datetime import date
from pathlib import Path

from models.top_up import BudgetLevel, TopUp
from repositories.json_store import JsonFileStore
from repositories.top_up_repository import InMemoryTopUpRepository


def top_up_to_dict(top_up: TopUp) -> dict:
    return {
        "plan_id": top_up.plan_id,
        "level": top_up.level.value,
        "target_id": top_up.target_id,
        "tokens": top_up.tokens,
        "cycle_start": top_up.cycle_start.isoformat(),
    }


def top_up_from_dict(data: dict) -> TopUp:
    return TopUp(
        plan_id=data["plan_id"],
        level=BudgetLevel(data["level"]),
        target_id=data["target_id"],
        tokens=data["tokens"],
        cycle_start=date.fromisoformat(data["cycle_start"]),
    )


class JsonTopUpRepository(InMemoryTopUpRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        self._top_ups = [top_up_from_dict(r) for r in self._store.load()]

    def add(self, top_up: TopUp) -> None:
        super().add(top_up)
        self._save()

    def _save(self) -> None:
        self._store.save([top_up_to_dict(t) for t in self._top_ups])
