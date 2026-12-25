from abc import ABC, abstractmethod
from datetime import date

from models.delegation import Delegation


class IDelegationRepository(ABC):
    @abstractmethod
    def add(self, delegation: Delegation) -> None: ...

    @abstractmethod
    def list_all(self) -> list[Delegation]: ...

    def active_for(self, approver_id: str, day: date) -> Delegation | None:
        """The delegation covering approver_id on that day (the latest if several)."""
        matches = [
            d for d in self.list_all()
            if d.approver_id == approver_id and d.is_active_on(day)
        ]
        return max(matches, key=lambda d: d.start_date, default=None)


class InMemoryDelegationRepository(IDelegationRepository):
    def __init__(self) -> None:
        self._delegations: list[Delegation] = []

    def add(self, delegation: Delegation) -> None:
        self._delegations.append(delegation)

    def list_all(self) -> list[Delegation]:
        return list(self._delegations)
