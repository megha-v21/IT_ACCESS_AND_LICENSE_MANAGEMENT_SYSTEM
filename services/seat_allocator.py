from dataclasses import dataclass
from datetime import date

from exceptions import AppError
from models.alert import Alert, AlertType
from models.employee import EmployeeStatus
from repositories.employee_repository import IEmployeeRepository
from services.license_service import LicenseService
from services.notification_service import INotificationService
from services.seat_policy import ISeatPolicy


@dataclass
class SeatResult:
    seats_used: int
    total_seats: int
    over_allocated: bool


class SeatAllocator:
    def __init__(
        self,
        license_service: LicenseService,
        employee_repository: IEmployeeRepository,
        policy: ISeatPolicy,
        notifier: INotificationService,
    ) -> None:
        self._licenses = license_service
        self._employees = employee_repository
        self._policy = policy
        self._notifier = notifier

    def allocate(self, license_id: str, employee_id: str, today: date) -> SeatResult:
        lic = self._licenses.get_license(license_id)
        employee = self._employees.get(employee_id.strip())
        if employee is None:
            raise AppError(f"Employee {employee_id.strip()} not found.")
        if employee.status != EmployeeStatus.ACTIVE:
            raise AppError(f"{employee.name} is not active.")
        if lic.expiry_date < today:
            raise AppError(f"{lic.software_name} expired on {lic.expiry_date}.")
        if employee.employee_id in lic.holders:
            raise AppError(f"{employee.name} already holds a seat of {lic.software_name}.")

        over_allocated = self._policy.check_allocation(lic)
        lic.holders.append(employee.employee_id)
        self._licenses.save(lic)
        if over_allocated:
            self._notifier.send(
                Alert(
                    AlertType.OVER_ALLOCATED,
                    lic.software_name,
                    f"FLAGGED: Over-allocation for {employee.name} ({employee.employee_id}) "
                    f"on {lic.software_name}: {lic.seats_used}/{lic.total_seats}",
                )
            )
        return SeatResult(lic.seats_used, lic.total_seats, over_allocated)

    def release(self, license_id: str, employee_id: str) -> SeatResult:
        lic = self._licenses.get_license(license_id)
        employee_id = employee_id.strip()
        if employee_id not in lic.holders:
            raise AppError(f"{employee_id} does not hold a seat of {lic.software_name}.")
        lic.holders.remove(employee_id)
        self._licenses.save(lic)
        return SeatResult(lic.seats_used, lic.total_seats, lic.seats_used > lic.total_seats)