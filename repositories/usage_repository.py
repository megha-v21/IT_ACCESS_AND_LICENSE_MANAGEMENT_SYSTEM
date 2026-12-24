from abc import ABC, abstractmethod

from models.token_usage import TokenUsage


class IUsageRepository(ABC):
    @abstractmethod
    def add(self, usage: TokenUsage) -> None: ...

    @abstractmethod
    def list_for_plan(self, plan_id: str) -> list[TokenUsage]: ...


class InMemoryUsageRepository(IUsageRepository):
    def __init__(self) -> None:
        self._usages: list[TokenUsage] = []

    def add(self, usage: TokenUsage) -> None:
        self._usages.append(usage)

    def list_for_plan(self, plan_id: str) -> list[TokenUsage]:
        return [u for u in self._usages if u.plan_id == plan_id]
