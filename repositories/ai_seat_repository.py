from abc import ABC, abstractmethod

from exceptions import AppError
from models.ai_seat import AISeat


class IAISeatRepository(ABC):
    @abstractmethod
    def add(self, seat: AISeat) -> None: ...

    @abstractmethod
    def get(self, plan_id: str, employee_id: str) -> AISeat | None: ...

    @abstractmethod
    def remove(self, plan_id: str, employee_id: str) -> None: ...

    @abstractmethod
    def list_all(self) -> list[AISeat]: ...

    def list_for_plan(self, plan_id: str) -> list[AISeat]:
        return [s for s in self.list_all() if s.plan_id == plan_id]


class InMemoryAISeatRepository(IAISeatRepository):
    def __init__(self) -> None:
        self._seats: dict[tuple[str, str], AISeat] = {}

    def add(self, seat: AISeat) -> None:
        key = (seat.plan_id, seat.employee_id)
        if key in self._seats:
            raise AppError(
                f"{seat.employee_id} already has a seat on {seat.plan_id}."
            )
        self._seats[key] = seat

    def get(self, plan_id: str, employee_id: str) -> AISeat | None:
        return self._seats.get((plan_id, employee_id))

    def remove(self, plan_id: str, employee_id: str) -> None:
        self._seats.pop((plan_id, employee_id), None)

    def list_all(self) -> list[AISeat]:
        return list(self._seats.values())