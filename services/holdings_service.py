from dataclasses import dataclass

from exceptions import AppError
from repositories.employee_repository import IEmployeeRepository
from services.assignment_service import AssignmentService
from services.license_service import LicenseService


@dataclass
class Holdings:
    assets: list[str]
    licenses: list[str]


class HoldingsService:
    def __init__(
        self,
        employee_repository: IEmployeeRepository,
        assignment_service: AssignmentService,
        license_service: LicenseService,
    ) -> None:
        self._employees = employee_repository
        self._assignments = assignment_service
        self._licenses = license_service

    def get_holdings(self, employee_id: str) -> Holdings:
        employee = self._employees.get(employee_id.strip())
        if employee is None:
            raise AppError(f"Employee {employee_id.strip()} not found.")
        return Holdings(
            assets=[
                a.serial_number
                for a in self._assignments.active_for_employee(employee.employee_id)
            ],
            licenses=[
                lic.software_name
                for lic in self._licenses.licenses_held_by(employee.employee_id)
            ],
        )
