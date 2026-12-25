from dataclasses import dataclass
from datetime import date
from enum import Enum

from exceptions import AppError


class RequestType(Enum):
    ASSET = "ASSET"
    LICENSE = "LICENSE"
    AI_ACCESS = "AI_ACCESS"
    AI_TOKEN_INCREASE = "AI_TOKEN_INCREASE"  # used from Module 9


class RequestStatus(Enum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    FULFILLED = "FULFILLED"
    EXPIRED = "EXPIRED"


# The only place that says which status may follow which.
ALLOWED_TRANSITIONS: dict[RequestStatus, frozenset[RequestStatus]] = {
    RequestStatus.PENDING_APPROVAL: frozenset({
        RequestStatus.APPROVED,
        RequestStatus.REJECTED,
        RequestStatus.CANCELLED,
    }),
    RequestStatus.APPROVED: frozenset({
        RequestStatus.FULFILLED,
        RequestStatus.EXPIRED,
    }),
    RequestStatus.REJECTED: frozenset(),
    RequestStatus.CANCELLED: frozenset(),
    RequestStatus.FULFILLED: frozenset(),
    RequestStatus.EXPIRED: frozenset(),
}


def can_move_to(current: RequestStatus, new: RequestStatus) -> bool:
    return new in ALLOWED_TRANSITIONS[current]


@dataclass
class Request:
    request_id: str
    employee_id: str
    request_type: RequestType
    item: str
    reason: str
    created_on: date
    project_id: str | None = None
    needed_by: date | None = None
    approver_id: str | None = None
    status: RequestStatus = RequestStatus.PENDING_APPROVAL
    decision_comment: str | None = None
    decided_on: date | None = None
    is_replacement: bool = False
    reminder_sent: bool = False
    fulfilled_on: date | None = None
    escalated_on: date | None = None
    tokens: int | None = None

    def change_status(self, new_status: RequestStatus) -> None:
        """Move to new_status, or raise AppError if the move is not allowed."""
        if not can_move_to(self.status, new_status):
            raise AppError(
                f"Request {self.request_id} cannot move from "
                f"{self.status.value} to {new_status.value}."
            )
        self.status = new_status
