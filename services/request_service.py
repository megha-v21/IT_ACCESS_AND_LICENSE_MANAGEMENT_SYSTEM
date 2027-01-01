from datetime import date

from exceptions import AppError
from models.asset import AssetType
from models.employee import EmployeeStatus
from models.request import Request, RequestStatus, RequestType
from repositories.employee_repository import IEmployeeRepository
from repositories.request_repository import IRequestRepository
from services.ai_request_validator import AIRequestValidator
from services.approver_service import ApproverService
from services.assignment_service import AssignmentService

ALWAYS_SUPPORTED = (
    RequestType.ASSET,
    RequestType.LICENSE,
    RequestType.AI_ACCESS,
)


class RequestService:
    def __init__(
        self,
        requests: IRequestRepository,
        employees: IEmployeeRepository,
        approvers: ApproverService,
        assignments: AssignmentService,
        ai_validator: AIRequestValidator | None = None,
    ) -> None:
        self._requests = requests
        self._employees = employees
        self._approvers = approvers
        self._assignments = assignments
        self._ai_validator = ai_validator

    def _is_supported(self, request_type: RequestType) -> bool:
        if request_type == RequestType.AI_TOKEN_INCREASE:
            return self._ai_validator is not None
        return request_type in ALWAYS_SUPPORTED

    def submit_request(
        self,
        employee_id: str,
        request_type: RequestType,
        item: str,
        reason: str,
        today: date,
        project_id: str | None = None,
        needed_by: date | None = None,
        tokens: int | None = None,
    ) -> Request:
        employee = self._employees.get(employee_id.strip())
        if employee is None:
            raise AppError(f"Employee {employee_id.strip()} not found.")
        if employee.status != EmployeeStatus.ACTIVE:
            raise AppError(f"{employee.name} is not active.")
        if not self._is_supported(request_type):
            raise AppError(
                f"{request_type.value} requests are not supported yet.")

        item, reason = item.strip(), reason.strip()
        if not item:
            raise AppError("Please say what you are requesting.")
        if not reason:
            raise AppError("A reason is required.")
        if needed_by is not None and needed_by < today:
            raise AppError("The needed-by date cannot be in the past.")

        is_replacement = False
        if request_type == RequestType.ASSET:
            asset_type = self._parse_asset_type(item)
            item = asset_type.value
            is_replacement = self._assignments.holds_asset_type(
                employee.employee_id, asset_type
            )

        request_tokens = None
        if self._ai_validator is not None:
            if request_type == RequestType.AI_ACCESS:
                item = self._ai_validator.validate_access(employee, item)
            elif request_type == RequestType.AI_TOKEN_INCREASE:
                item = self._ai_validator.validate_increase(
                    employee, item, tokens
                )
                request_tokens = tokens

        self._refuse_duplicate(employee.employee_id, request_type, item)

        project = (project_id or "").strip().upper() or None
        approver = self._approvers.find_approver(employee, project)

        request = Request(
            request_id=self._requests.next_id(),
            employee_id=employee.employee_id,
            request_type=request_type,
            item=item,
            reason=reason,
            created_on=today,
            project_id=project,
            needed_by=needed_by,
            approver_id=approver.employee_id,
            is_replacement=is_replacement,
            tokens=request_tokens,
        )
        self._requests.add(request)
        return request

    @staticmethod
    def _parse_asset_type(item: str) -> AssetType:
        try:
            return AssetType(item.upper())
        except ValueError:
            choices = ", ".join(t.value for t in AssetType)
            raise AppError(
                f"Unknown asset type '{item}'. Choose from: {choices}."
            ) from None

    def _refuse_duplicate(
        self, employee_id: str, request_type: RequestType, item: str
    ) -> None:
        for existing in self._requests.list_all():
            if (
                existing.employee_id == employee_id
                and existing.request_type == request_type
                and existing.item.casefold() == item.casefold()
                and existing.status == RequestStatus.PENDING_APPROVAL
            ):
                raise AppError(
                    f"You already have a pending request for {item} "
                    f"({existing.request_id})."
                )

    def get_request(self, request_id: str) -> Request:
        request = self._requests.get(request_id.strip().upper())
        if request is None:
            raise AppError(f"Request {request_id.strip()} not found.")
        return request

    def approve_request(
        self, request_id: str, decider_id: str, today: date,
        comment: str | None = None,
    ) -> Request:
        return self._decide(
            request_id, decider_id, today, RequestStatus.APPROVED, comment
        )

    def reject_request(
        self, request_id: str, decider_id: str, today: date, comment: str
    ) -> Request:
        if not comment or not comment.strip():
            raise AppError("A reason is required to reject a request.")
        return self._decide(
            request_id, decider_id, today, RequestStatus.REJECTED, comment.strip()
        )

    def cancel_request(
        self, request_id: str, employee_id: str, today: date
    ) -> Request:
        request = self.get_request(request_id)
        if request.employee_id != employee_id.strip():
            raise AppError("You can only cancel your own requests.")
        request.change_status(RequestStatus.CANCELLED)
        request.decided_on = today
        self._requests.update(request)
        return request

    def pending_for_approver(self, person_id: str, today: date) -> list[Request]:
        return [
            r for r in self._requests.list_all()
            if r.status == RequestStatus.PENDING_APPROVAL
            and self._approvers.may_decide(r, person_id.strip(), today)
        ]

    def requests_for_employee(self, employee_id: str) -> list[Request]:
        return [
            r for r in self._requests.list_all()
            if r.employee_id == employee_id.strip()
        ]

    def all_requests(self) -> list[Request]:
        return self._requests.list_all()

    def _decide(
        self, request_id: str, decider_id: str, today: date,
        new_status: RequestStatus, comment: str | None,
    ) -> Request:
        request = self.get_request(request_id)
        if not self._approvers.may_decide(request, decider_id.strip(), today):
            raise AppError("You are not allowed to decide this request.")
        request.change_status(new_status)  # raises if the move is not allowed
        request.decided_on = today
        request.decision_comment = comment
        self._requests.update(request)
        return request
