from dataclasses import dataclass
from datetime import date
from enum import Enum

import config
from models.employee import EmployeeStatus
from models.request import Request, RequestStatus
from repositories.employee_repository import IEmployeeRepository
from repositories.request_repository import IRequestRepository
from services.approver_service import ApproverService


class RequestEventKind(Enum):
    REMINDER = "REMINDER"
    ESCALATED = "ESCALATED"
    EXPIRED = "EXPIRED"


@dataclass(frozen=True)
class RequestEvent:
    kind: RequestEventKind
    request_id: str
    recipient_id: str
    message: str


class RequestMaintenanceService:
    def __init__(
        self,
        requests: IRequestRepository,
        employees: IEmployeeRepository,
        approvers: ApproverService,
    ) -> None:
        self._requests = requests
        self._employees = employees
        self._approvers = approvers

    def run_checks(self, today: date) -> list[RequestEvent]:
        events: list[RequestEvent] = []
        for request in self._requests.list_all():
            if request.status == RequestStatus.PENDING_APPROVAL:
                events.extend(self._check_pending(request, today))
            elif request.status == RequestStatus.APPROVED:
                events.extend(self._check_approved(request, today))
        return events

    def _check_pending(self, request: Request, today: date) -> list[RequestEvent]:
        age = (today - request.created_on).days
        if age >= config.ESCALATION_DAYS and request.escalated_on is None:
            escalation = self._escalate(request, age, today)
            if escalation is not None:
                return [escalation]
        if age >= config.REMINDER_DAYS and not request.reminder_sent:
            request.reminder_sent = True
            self._requests.update(request)
            recipient = self._approvers.acting_approver_id(
                request.approver_id, today)
            return [RequestEvent(
                RequestEventKind.REMINDER,
                request.request_id,
                recipient,
                f"Request {request.request_id} has been waiting {age} days "
                "for your decision.",
            )]
        return []

    def _escalate(
        self, request: Request, age: int, today: date
    ) -> RequestEvent | None:
        approver = self._employees.get(request.approver_id)
        if approver is None or approver.manager_id is None:
            return None
        target = self._employees.get(approver.manager_id)
        if (
            target is None
            or target.status != EmployeeStatus.ACTIVE
            or target.employee_id == request.employee_id
        ):
            return None
        request.approver_id = target.employee_id
        request.escalated_on = today
        request.reminder_sent = True  # no stale reminder after escalating
        self._requests.update(request)
        return RequestEvent(
            RequestEventKind.ESCALATED,
            request.request_id,
            target.employee_id,
            f"Request {request.request_id} was escalated to you after "
            f"{age} days without a decision.",
        )

    def _check_approved(self, request: Request, today: date) -> list[RequestEvent]:
        if request.decided_on is None:
            return []
        if (today - request.decided_on).days < config.REQUEST_EXPIRY_DAYS:
            return []
        request.change_status(RequestStatus.EXPIRED)
        self._requests.update(request)
        return [RequestEvent(
            RequestEventKind.EXPIRED,
            request.request_id,
            request.employee_id,
            f"Request {request.request_id} expired because it was not "
            "fulfilled in time. Please submit it again for approval.",
        )]
