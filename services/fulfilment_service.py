from datetime import date

from exceptions import AppError
from models.assignment import ReturnCondition
from models.employee import EmployeeStatus, Role
from models.request import Request, RequestStatus, RequestType, can_move_to
from repositories.employee_repository import IEmployeeRepository
from repositories.request_repository import IRequestRepository
from services.asset_service import AssetService
from services.assignment_service import AssignmentService


class FulfilmentService:
    def __init__(
        self,
        requests: IRequestRepository,
        employees: IEmployeeRepository,
        assignments: AssignmentService,
        assets: AssetService,
    ) -> None:
        self._requests = requests
        self._employees = employees
        self._assignments = assignments
        self._assets = assets

    def approved_requests(self) -> list[Request]:
        return [
            r for r in self._requests.list_all()
            if r.status == RequestStatus.APPROVED
        ]

    def fulfil_asset_request(
        self,
        request_id: str,
        admin_id: str,
        serial_number: str,
        today: date,
        old_condition: ReturnCondition | None = None,
    ) -> Request:
        self._require_admin(admin_id)
        request = self._requests.get(request_id.strip().upper())
        if request is None:
            raise AppError(f"Request {request_id.strip()} not found.")
        if request.request_type != RequestType.ASSET:
            raise AppError(f"{request.request_id} is not an asset request.")
        if not can_move_to(request.status, RequestStatus.FULFILLED):
            raise AppError(
                f"{request.request_id} is {request.status.value}, "
                "so it cannot be fulfilled."
            )

        asset = self._assets.get_asset(serial_number)
        if asset.asset_type.value != request.item:
            raise AppError(
                f"{request.request_id} asks for a {request.item}, "
                f"but {asset.serial_number} is a {asset.asset_type.value}."
            )

        old_serial = self._assignments.held_serial_of_type(
            request.employee_id, asset.asset_type
        )
        if old_serial is None:
            self._assignments.assign_asset(
                asset.serial_number, request.employee_id, today
            )
        else:
            if old_condition is None:
                raise AppError(
                    f"The employee already holds a {request.item} "
                    f"({old_serial}). Say what condition it is returned in."
                )
            self._assignments.replace_asset(
                old_serial, asset.serial_number, old_condition, today
            )

        request.change_status(RequestStatus.FULFILLED)
        request.fulfilled_on = today
        self._requests.update(request)
        return request

    def _require_admin(self, admin_id: str) -> None:
        admin = self._employees.get(admin_id.strip())
        if (
            admin is None
            or admin.role != Role.ADMIN
            or admin.status != EmployeeStatus.ACTIVE
        ):
            raise AppError("Only an administrator can fulfil requests.")
