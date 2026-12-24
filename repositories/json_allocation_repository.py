from pathlib import Path

from models.token_allocation import TargetType, TokenAllocation
from repositories.allocation_repository import InMemoryAllocationRepository
from repositories.json_store import JsonFileStore


def allocation_to_dict(allocation: TokenAllocation) -> dict:
    return {
        "plan_id": allocation.plan_id,
        "target_type": allocation.target_type.value,
        "target_id": allocation.target_id,
        "tokens": allocation.tokens,
    }


def allocation_from_dict(data: dict) -> TokenAllocation:
    return TokenAllocation(
        plan_id=data["plan_id"],
        target_type=TargetType(data["target_type"]),
        target_id=data["target_id"],
        tokens=data["tokens"],
    )


class JsonAllocationRepository(InMemoryAllocationRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        for record in self._store.load():
            super().save(allocation_from_dict(record))

    def save(self, allocation: TokenAllocation) -> None:
        super().save(allocation)
        self._save()

    def _save(self) -> None:
        self._store.save(
            [allocation_to_dict(a) for a in self._allocations.values()]
        )
