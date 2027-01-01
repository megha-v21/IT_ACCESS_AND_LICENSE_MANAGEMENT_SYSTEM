from abc import ABC, abstractmethod

from exceptions import AppError
from models.ai_plan import AIPlan


class IAIPlanRepository(ABC):
    @abstractmethod
    def add(self, plan: AIPlan) -> None: ...

    @abstractmethod
    def get(self, plan_id: str) -> AIPlan | None: ...

    @abstractmethod
    def list_all(self) -> list[AIPlan]: ...


class InMemoryAIPlanRepository(IAIPlanRepository):
    def __init__(self) -> None:
        self._plans: dict[str, AIPlan] = {}

    def add(self, plan: AIPlan) -> None:
        if plan.plan_id in self._plans:
            raise AppError(f"AI plan {plan.plan_id} already exists.")
        self._plans[plan.plan_id] = plan

    def get(self, plan_id: str) -> AIPlan | None:
        return self._plans.get(plan_id)

    def list_all(self) -> list[AIPlan]:
        return list(self._plans.values())
