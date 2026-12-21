from dataclasses import dataclass
from datetime import date

from exceptions import AppError
from models.asset import Asset
from models.assignment import ReturnCondition
from models.employee import Employee, EmployeeStatus
from repositories.employee_repository import IEmployeeRepository
from services.asset_service import AssetService
from services.assignment_service import AssignmentService
from services.license_service import LicenseService
from services.seat_allocator import SeatAllocator


@dataclass
class Checklist:
    employee_id: str
    employee_name: str
    items: list[str]


@dataclass
class OffboardingSummary:
    employee_name: str
    released_licenses: list[str]


class OffboardingService:
    def __init__(
        self,
        employee_repository: IEmployeeRepository,
        asset_service: AssetService,
        assignment_service: AssignmentService,
        license_service: LicenseService,
        seat_allocator: SeatAllocator,
    ) -> None:
        self._employees = employee_repository
        self._assets = asset_service
        self._assignments = assignment_service
        self._licenses = license_service
        self._allocator = seat_allocator

    def start_offboarding(self, employee_id: str) -> Checklist:
        employee = self._get_employee(employee_id)
        if employee.status != EmployeeStatus.ACTIVE:
            raise AppError(
                f"{employee.name} is {employee.status.value}; "
                "offboarding can start only for active employees."
            )
        employee.status = EmployeeStatus.OFFBOARDING
        self._employees.update(employee)
        return self.get_checklist(employee.employee_id)

    def get_checklist(self, employee_id: str) -> Checklist:
        employee = self._get_employee(employee_id)
        items = []
        for assignment in self._assignments.active_for_employee(employee.employee_id):
            asset = self._assets.get_asset(assignment.serial_number)
            items.append(
                f"Return {asset.asset_type.value} {asset.serial_number}")
        for lic in self._licenses.licenses_held_by(employee.employee_id):
            items.append(f"Release license {lic.software_name}")
        return Checklist(employee.employee_id, employee.name, items)

    def record_return(
        self,
        employee_id: str,
        serial_number: str,
        condition: ReturnCondition,
        returned_date: date,
    ) -> Asset:
        employee = self._get_offboarding_employee(employee_id)
        held = [
            a.serial_number
            for a in self._assignments.active_for_employee(employee.employee_id)
        ]
        if serial_number.strip() not in held:
            raise AppError(
                f"{employee.name} does not hold asset {serial_number.strip()}.")
        return self._assignments.return_asset(serial_number, condition, returned_date)

    def finish_offboarding(self, employee_id: str) -> OffboardingSummary:
        employee = self._get_offboarding_employee(employee_id)
        remaining = [
            a.serial_number
            for a in self._assignments.active_for_employee(employee.employee_id)
        ]
        if remaining:
            raise AppError("Assets not returned yet: " + ", ".join(remaining))

        released = []
        for lic in self._licenses.licenses_held_by(employee.employee_id):
            self._allocator.release(lic.license_id, employee.employee_id)
            released.append(lic.software_name)

        employee.status = EmployeeStatus.EXITED
        self._employees.update(employee)
        return OffboardingSummary(employee.name, released)

    def _get_employee(self, employee_id: str) -> Employee:
        employee = self._employees.get(employee_id.strip())
        if employee is None:
            raise AppError(f"Employee {employee_id.strip()} not found.")
        return employee

    def _get_offboarding_employee(self, employee_id: str) -> Employee:
        employee = self._get_employee(employee_id)
        if employee.status != EmployeeStatus.OFFBOARDING:
            raise AppError(
                f"Offboarding has not been started for {employee.name}.")
        return employee
