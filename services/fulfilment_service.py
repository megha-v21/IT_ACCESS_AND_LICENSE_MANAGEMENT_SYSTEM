from datetime import date
from models.top_up import BudgetLevel
from services.ai_seat_service import AISeatService
from services.top_up_service import TopUpService
from exceptions import AppError
from models.assignment import ReturnCondition
from models.employee import EmployeeStatus, Role
from models.request import Request, RequestStatus, RequestType, can_move_to
from repositories.employee_repository import IEmployeeRepository
from repositories.request_repository import IRequestRepository
from services.asset_service import AssetService
from services.assignment_service import AssignmentService
from services.license_service import LicenseService
from services.seat_allocator import SeatAllocator


class FulfilmentService:
    def __init__(
        self,
        requests: IRequestRepository,
        employees: IEmployeeRepository,
        assignments: AssignmentService,
        assets: AssetService,
        licenses: LicenseService | None = None,
        seats: SeatAllocator | None = None,
        ai_seats: AISeatService | None = None,
        top_ups: TopUpService | None = None,
    ) -> None:
        self._requests = requests
        self._employees = employees
        self._assignments = assignments
        self._assets = assets
        self._licenses = licenses
        self._seats = seats
        self._ai_seats = ai_seats
        self._top_ups = top_ups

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
        request = self._get_fulfillable(request_id, RequestType.ASSET)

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
        return self._mark_fulfilled(request, today)

    def fulfil_license_request(
        self, request_id: str, admin_id: str, license_id: str, today: date
    ) -> Request:
        if self._licenses is None or self._seats is None:
            raise AppError("License fulfilment is not set up.")
        self._require_admin(admin_id)
        request = self._get_fulfillable(request_id, RequestType.LICENSE)

        lic = self._licenses.get_license(license_id)
        if lic.software_name.casefold() != request.item.casefold():
            raise AppError(
                f"{request.request_id} asks for {request.item}, "
                f"but {license_id.strip()} is {lic.software_name}."
            )
        # Raises (and leaves the request APPROVED) if no seat can be given.
        self._seats.allocate(license_id, request.employee_id, today)
        return self._mark_fulfilled(request, today)

    def fulfil_ai_access_request(
        self, request_id: str, admin_id: str, today: date
    ) -> Request:
        if self._ai_seats is None:
            raise AppError("AI access fulfilment is not set up.")
        self._require_admin(admin_id)
        request = self._get_fulfillable(request_id, RequestType.AI_ACCESS)
        self._ai_seats.grant(request.item, request.employee_id, today)
        return self._mark_fulfilled(request, today)

    def fulfil_token_increase_request(
        self, request_id: str, admin_id: str, today: date
    ) -> Request:
        if self._top_ups is None:
            raise AppError("Token increase fulfilment is not set up.")
        self._require_admin(admin_id)
        request = self._get_fulfillable(
            request_id, RequestType.AI_TOKEN_INCREASE)
        if request.tokens is None:
            raise AppError(f"{request.request_id} has no token amount.")
        self._top_ups.grant_top_up(
            request.item, BudgetLevel.USER, request.employee_id,
            request.tokens, today,
        )
        return self._mark_fulfilled(request, today)

    def _get_fulfillable(
        self, request_id: str, expected_type: RequestType
    ) -> Request:
        request = self._requests.get(request_id.strip().upper())
        if request is None:
            raise AppError(f"Request {request_id.strip()} not found.")
        if request.request_type != expected_type:
            raise AppError(
                f"{request.request_id} is not a "
                f"{expected_type.value.lower()} request."
            )
        if not can_move_to(request.status, RequestStatus.FULFILLED):
            raise AppError(
                f"{request.request_id} is {request.status.value}, "
                "so it cannot be fulfilled."
            )
        return request

    def _mark_fulfilled(self, request: Request, today: date) -> Request:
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
