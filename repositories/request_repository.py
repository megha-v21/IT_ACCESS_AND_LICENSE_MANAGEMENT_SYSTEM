from abc import ABC, abstractmethod

from exceptions import AppError
from models.request import Request


class IRequestRepository(ABC):
    """What the services need from request storage, however it is stored."""

    @abstractmethod
    def add(self, request: Request) -> None: ...

    @abstractmethod
    def get(self, request_id: str) -> Request | None: ...

    @abstractmethod
    def update(self, request: Request) -> None: ...

    @abstractmethod
    def list_all(self) -> list[Request]: ...

    def next_id(self) -> str:
        """R1001, R1002, ... built from the requests already stored."""
        numbers = [int(r.request_id[1:]) for r in self.list_all()]
        return f"R{max(numbers, default=1000) + 1}"


class InMemoryRequestRepository(IRequestRepository):
    def __init__(self) -> None:
        self._requests: dict[str, Request] = {}

    def add(self, request: Request) -> None:
        if request.request_id in self._requests:
            raise AppError(f"Request {request.request_id} already exists.")
        self._requests[request.request_id] = request

    def get(self, request_id: str) -> Request | None:
        return self._requests.get(request_id)

    def update(self, request: Request) -> None:
        if request.request_id not in self._requests:
            raise AppError(f"Request {request.request_id} does not exist.")
        self._requests[request.request_id] = request

    def list_all(self) -> list[Request]:
        return list(self._requests.values())
