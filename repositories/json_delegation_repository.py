from datetime import date
from pathlib import Path

from models.delegation import Delegation
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.json_store import JsonFileStore


def delegation_to_dict(delegation: Delegation) -> dict:
    return {
        "approver_id": delegation.approver_id,
        "delegate_id": delegation.delegate_id,
        "start_date": delegation.start_date.isoformat(),
        "end_date": delegation.end_date.isoformat(),
    }


def delegation_from_dict(data: dict) -> Delegation:
    return Delegation(
        approver_id=data["approver_id"],
        delegate_id=data["delegate_id"],
        start_date=date.fromisoformat(data["start_date"]),
        end_date=date.fromisoformat(data["end_date"]),
    )


class JsonDelegationRepository(InMemoryDelegationRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        for record in self._store.load():
            self._delegations.append(delegation_from_dict(record))

    def add(self, delegation: Delegation) -> None:
        super().add(delegation)
        self._save()

    def _save(self) -> None:
        self._store.save([delegation_to_dict(d) for d in self._delegations])
