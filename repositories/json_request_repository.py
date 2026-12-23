from datetime import date

from exceptions import AppError
from models.request import Request, RequestStatus, RequestType
from repositories.json_store import JsonFileStore
from repositories.request_repository import IRequestRepository


def _date_to_text(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _text_to_date(text: str | None) -> date | None:
    return date.fromisoformat(text) if text else None


def _to_dict(request: Request) -> dict:
    return {
        "request_id": request.request_id,
        "employee_id": request.employee_id,
        "request_type": request.request_type.value,
        "item": request.item,
        "reason": request.reason,
        "created_on": _date_to_text(request.created_on),
        "project_id": request.project_id,
        "needed_by": _date_to_text(request.needed_by),
        "approver_id": request.approver_id,
        "status": request.status.value,
        "decision_comment": request.decision_comment,
        "decided_on": _date_to_text(request.decided_on),
        "is_replacement": request.is_replacement,
        "reminder_sent": request.reminder_sent,
    }


def _from_dict(data: dict) -> Request:
    return Request(
        request_id=data["request_id"],
        employee_id=data["employee_id"],
        request_type=RequestType(data["request_type"]),
        item=data["item"],
        reason=data["reason"],
        created_on=_text_to_date(data["created_on"]),
        project_id=data["project_id"],
        needed_by=_text_to_date(data["needed_by"]),
        approver_id=data["approver_id"],
        status=RequestStatus(data["status"]),
        decision_comment=data["decision_comment"],
        decided_on=_text_to_date(data["decided_on"]),
        is_replacement=data["is_replacement"],
        reminder_sent=data["reminder_sent"],
    )


class JsonRequestRepository(IRequestRepository):
    def __init__(self, store: JsonFileStore) -> None:
        self._store = store

    def _load(self) -> list[Request]:
        return [_from_dict(record) for record in self._store.load()]

    def _save(self, requests: list[Request]) -> None:
        self._store.save([_to_dict(request) for request in requests])

    def add(self, request: Request) -> None:
        requests = self._load()
        if any(r.request_id == request.request_id for r in requests):
            raise AppError(f"Request {request.request_id} already exists.")
        requests.append(request)
        self._save(requests)

    def get(self, request_id: str) -> Request | None:
        for request in self._load():
            if request.request_id == request_id:
                return request
        return None

    def update(self, request: Request) -> None:
        requests = self._load()
        for index, existing in enumerate(requests):
            if existing.request_id == request.request_id:
                requests[index] = request
                self._save(requests)
                return
        raise AppError(f"Request {request.request_id} does not exist.")

    def list_all(self) -> list[Request]:
        return self._load()