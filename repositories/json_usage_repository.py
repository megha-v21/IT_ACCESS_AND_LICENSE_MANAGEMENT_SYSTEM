from datetime import date
from pathlib import Path

from models.token_usage import TokenUsage
from repositories.json_store import JsonFileStore
from repositories.usage_repository import InMemoryUsageRepository


def usage_to_dict(usage: TokenUsage) -> dict:
    return {
        "plan_id": usage.plan_id,
        "employee_id": usage.employee_id,
        "model": usage.model,
        "tokens_in": usage.tokens_in,
        "tokens_out": usage.tokens_out,
        "used_on": usage.used_on.isoformat(),
    }


def usage_from_dict(data: dict) -> TokenUsage:
    return TokenUsage(
        plan_id=data["plan_id"],
        employee_id=data["employee_id"],
        model=data["model"],
        tokens_in=data["tokens_in"],
        tokens_out=data["tokens_out"],
        used_on=date.fromisoformat(data["used_on"]),
    )


class JsonUsageRepository(InMemoryUsageRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        self._usages = [usage_from_dict(r) for r in self._store.load()]

    def add(self, usage: TokenUsage) -> None:
        super().add(usage)
        self._save()

    def _save(self) -> None:
        self._store.save([usage_to_dict(u) for u in self._usages])
