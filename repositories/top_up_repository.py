from abc import ABC, abstractmethod
from datetime import date

from models.top_up import BudgetLevel, TopUp


class ITopUpRepository(ABC):
    @abstractmethod
    def add(self, top_up: TopUp) -> None: ...

    @abstractmethod
    def list_for_plan(self, plan_id: str) -> list[TopUp]: ...

    def approved_tokens(
        self, plan_id: str, level: BudgetLevel, target_id: str, cycle_start: date
    ) -> int:
        return sum(
            t.tokens for t in self.list_for_plan(plan_id)
            if t.level == level
            and t.target_id == target_id
            and t.cycle_start == cycle_start
        )


class InMemoryTopUpRepository(ITopUpRepository):
    def __init__(self) -> None:
        self._top_ups: list[TopUp] = []

    def add(self, top_up: TopUp) -> None:
        self._top_ups.append(top_up)

    def list_for_plan(self, plan_id: str) -> list[TopUp]:
        return [t for t in self._top_ups if t.plan_id == plan_id]
