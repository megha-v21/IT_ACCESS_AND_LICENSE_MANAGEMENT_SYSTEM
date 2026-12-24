from datetime import date
from pathlib import Path

from models.request import Request, RequestStatus, RequestType
from repositories.json_store import JsonFileStore
from repositories.request_repository import InMemoryRequestRepository


def _date_to_text(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _text_to_date(text: str | None) -> date | None:
    return date.fromisoformat(text) if text else None


def request_to_dict(request: Request) -> dict:
    return {
        "request_id": request.request_id,
        "employee_id": request.employee_id,
        "request_type": request.request_type.value,
        "item": request.item,
        "reason": request.reason,
        "created_on": request.created_on.isoformat(),
        "project_id": request.project_id,
        "needed_by": _date_to_text(request.needed_by),
        "approver_id": request.approver_id,
        "status": request.status.value,
        "decision_comment": request.decision_comment,
        "decided_on": _date_to_text(request.decided_on),
        "is_replacement": request.is_replacement,
        "reminder_sent": request.reminder_sent,
        "fulfilled_on": _date_to_text(request.fulfilled_on),
        "escalated_on": _date_to_text(request.escalated_on),
        "tokens": request.tokens,
    }


def request_from_dict(data: dict) -> Request:
    return Request(
        request_id=data["request_id"],
        employee_id=data["employee_id"],
        request_type=RequestType(data["request_type"]),
        item=data["item"],
        reason=data["reason"],
        created_on=date.fromisoformat(data["created_on"]),
        project_id=data["project_id"],
        needed_by=_text_to_date(data["needed_by"]),
        approver_id=data["approver_id"],
        status=RequestStatus(data["status"]),
        decision_comment=data["decision_comment"],
        decided_on=_text_to_date(data["decided_on"]),
        is_replacement=data["is_replacement"],
        reminder_sent=data["reminder_sent"],
        fulfilled_on=_text_to_date(data["fulfilled_on"]),
        escalated_on=_text_to_date(data.get("escalated_on")),
        tokens=data.get("tokens"),
    )


class JsonRequestRepository(InMemoryRequestRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        for record in self._store.load():
            request = request_from_dict(record)
            self._requests[request.request_id] = request

    def add(self, request: Request) -> None:
        super().add(request)
        self._save()

    def update(self, request: Request) -> None:
        super().update(request)
        self._save()

    def _save(self) -> None:
        self._store.save([request_to_dict(r) for r in self._requests.values()])
