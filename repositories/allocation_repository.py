from abc import ABC, abstractmethod

from models.token_allocation import TargetType, TokenAllocation


class IAllocationRepository(ABC):
    @abstractmethod
    def save(self, allocation: TokenAllocation) -> None:
        """Insert the allocation, or replace the one for the same target."""

    @abstractmethod
    def get(
        self, plan_id: str, target_type: TargetType, target_id: str
    ) -> TokenAllocation | None: ...

    @abstractmethod
    def list_for_plan(self, plan_id: str) -> list[TokenAllocation]: ...


class InMemoryAllocationRepository(IAllocationRepository):
    def __init__(self) -> None:
        self._allocations: dict[tuple[str,
                                      TargetType, str], TokenAllocation] = {}

    def save(self, allocation: TokenAllocation) -> None:
        key = (allocation.plan_id, allocation.target_type, allocation.target_id)
        self._allocations[key] = allocation

    def get(
        self, plan_id: str, target_type: TargetType, target_id: str
    ) -> TokenAllocation | None:
        return self._allocations.get((plan_id, target_type, target_id))

    def list_for_plan(self, plan_id: str) -> list[TokenAllocation]:
        return [a for a in self._allocations.values() if a.plan_id == plan_id]
