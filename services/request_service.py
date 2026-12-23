from datetime import date

from exceptions import AppError
from models.asset import AssetType
from models.employee import EmployeeStatus
from models.request import Request, RequestStatus, RequestType
from repositories.employee_repository import IEmployeeRepository
from repositories.request_repository import IRequestRepository
from services.approver_service import ApproverService
from services.assignment_service import AssignmentService

# AI_TOKEN_INCREASE is added in Module 9.
SUPPORTED_TYPES = (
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
    ) -> None:
        self._requests = requests
        self._employees = employees
        self._approvers = approvers
        self._assignments = assignments

    def submit_request(
        self,
        employee_id: str,
        request_type: RequestType,
        item: str,
        reason: str,
        today: date,
        project_id: str | None = None,
        needed_by: date | None = None,
    ) -> Request:
        employee = self._employees.get(employee_id.strip())
        if employee is None:
            raise AppError(f"Employee {employee_id.strip()} not found.")
        if employee.status != EmployeeStatus.ACTIVE:
            raise AppError(f"{employee.name} is not active.")
        if request_type not in SUPPORTED_TYPES:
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

        self._refuse_duplicate(employee.employee_id, request_type, item)
        approver = self._approvers.find_approver(
            employee, (project_id or "").strip() or None, today
        )

        request = Request(
            request_id=self._requests.next_id(),
            employee_id=employee.employee_id,
            request_type=request_type,
            item=item,
            reason=reason,
            created_on=today,
            project_id=(project_id or "").strip() or None,
            needed_by=needed_by,
            approver_id=approver.employee_id,
            is_replacement=is_replacement,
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
