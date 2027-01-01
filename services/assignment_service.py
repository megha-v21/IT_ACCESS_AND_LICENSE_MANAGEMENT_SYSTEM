from datetime import date

from exceptions import AppError
from models.asset import Asset, AssetStatus, AssetType
from models.assignment import Assignment, ReturnCondition
from models.employee import EmployeeStatus
from repositories.assignment_repository import IAssignmentRepository
from repositories.employee_repository import IEmployeeRepository
from services.asset_service import AssetService


class AssignmentService:
    def __init__(
        self,
        repository: IAssignmentRepository,
        asset_service: AssetService,
        employee_repository: IEmployeeRepository,
    ) -> None:
        self._repository = repository
        self._assets = asset_service
        self._employees = employee_repository

    def assign_asset(
        self,
        serial_number: str,
        employee_id: str,
        assigned_date: date,
        due_back_on: date | None = None,
    ) -> Assignment:
        asset = self._assets.get_asset(serial_number)
        employee = self._employees.get(employee_id.strip())
        if employee is None:
            raise AppError(f"Employee {employee_id.strip()} not found.")
        if employee.status != EmployeeStatus.ACTIVE:
            raise AppError(f"{employee.name} is not active.")
        if asset.status != AssetStatus.AVAILABLE:
            raise AppError(
                f"Asset {asset.serial_number} is not available "
                f"(status: {asset.status.value})."
            )
        if due_back_on is not None and due_back_on < assigned_date:
            raise AppError(
                "The return-by date cannot be before the assigned date.")
        held = self._find_held_of_type(employee.employee_id, asset.asset_type)
        if held is not None:
            raise AppError(
                f"{employee.name} already holds a {asset.asset_type.value} "
                f"({held.serial_number})."
            )
        self._assets.change_status(asset.serial_number, AssetStatus.ASSIGNED)
        assignment = Assignment(
            asset.serial_number, employee.employee_id, assigned_date,
            due_back_on=due_back_on,
        )
        self._repository.add(assignment)
        return assignment

    def return_asset(
        self, serial_number: str, condition: ReturnCondition, returned_date: date
    ) -> Asset:
        assignment = self._active_for_serial(serial_number)
        if returned_date < assignment.assigned_date:
            raise AppError("Return date cannot be before the assigned date.")
        new_status = (
            AssetStatus.AVAILABLE if condition == ReturnCondition.GOOD else AssetStatus.IN_REPAIR
        )
        asset = self._assets.change_status(
            assignment.serial_number, new_status, via_return=True, on=returned_date)
        assignment.returned_date = returned_date
        assignment.return_condition = condition
        self._repository.update(assignment)
        return asset

    def replace_asset(
        self,
        old_serial: str,
        new_serial: str,
        old_condition: ReturnCondition,
        on_date: date,
    ) -> Assignment:
        current = self._active_for_serial(old_serial)
        new_asset = self._assets.get_asset(new_serial)
        if new_asset.status != AssetStatus.AVAILABLE:
            raise AppError(
                f"Asset {new_asset.serial_number} is not available.")
        self.return_asset(old_serial, old_condition, on_date)
        return self.assign_asset(new_serial, current.employee_id, on_date)

    def active_assignments(self) -> list[Assignment]:
        return [a for a in self._repository.list_all() if a.is_active]

    def active_for_employee(self, employee_id: str) -> list[Assignment]:
        return [a for a in self.active_assignments() if a.employee_id == employee_id]

    def all_assignments(self) -> list[Assignment]:
        return self._repository.list_all()

    def get_history(self, serial_number: str) -> list[Assignment]:
        asset = self._assets.get_asset(serial_number)
        return [a for a in self._repository.list_all() if a.serial_number == asset.serial_number]

    def _active_for_serial(self, serial_number: str) -> Assignment:
        serial_number = serial_number.strip()
        for assignment in self.active_assignments():
            if assignment.serial_number == serial_number:
                return assignment
        raise AppError(f"Asset {serial_number} is not currently assigned.")

    def _find_held_of_type(self, employee_id: str, asset_type: AssetType) -> Assignment | None:
        for assignment in self.active_assignments():
            if assignment.employee_id != employee_id:
                continue
            if self._assets.get_asset(assignment.serial_number).asset_type == asset_type:
                return assignment
        return None

    def holds_asset_type(self, employee_id: str, asset_type: AssetType) -> bool:
        return self._find_held_of_type(employee_id, asset_type) is not None

    def held_serial_of_type(self, employee_id: str, asset_type: AssetType) -> str | None:
        held = self._find_held_of_type(employee_id, asset_type)
        return held.serial_number if held else None
