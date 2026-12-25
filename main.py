from console.context import AppContext
from console.menus import login_menu
from models.employee import Role
from repositories.asset_repository import InMemoryAssetRepository
from repositories.assignment_repository import InMemoryAssignmentRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.license_repository import InMemoryLicenseRepository
from services.alert_service import AlertService
from services.asset_service import AssetService
from services.assignment_service import AssignmentService
from services.auth_service import AuthService
from services.employee_service import EmployeeService
from services.holdings_service import HoldingsService
from services.license_service import LicenseService
from services.notification_service import (
    ConsoleNotificationService,
    FileNotificationService,
    MultiChannelNotificationService,
)
from services.offboarding_service import OffboardingService
from services.report_service import ReportService
from services.seat_allocator import SeatAllocator
from services.seat_policy import WarnOnlySeatPolicy


def seed_admin(employee_service: EmployeeService) -> None:
    if not employee_service.list_employees():
        employee_service.add_employee(
            "A001", "Admin", "IT", Role.ADMIN, "admin123")


def main() -> None:
    employee_repository = InMemoryEmployeeRepository()
    employee_service = EmployeeService(employee_repository)
    asset_service = AssetService(InMemoryAssetRepository())
    assignment_service = AssignmentService(
        InMemoryAssignmentRepository(), asset_service, employee_repository
    )
    license_service = LicenseService(InMemoryLicenseRepository())
    notifier = MultiChannelNotificationService(
        [ConsoleNotificationService(), FileNotificationService()]
    )
    seat_allocator = SeatAllocator(
        license_service, employee_repository, WarnOnlySeatPolicy(), notifier
    )
    context = AppContext(
        auth_service=AuthService(employee_repository),
        employee_service=employee_service,
        asset_service=asset_service,
        assignment_service=assignment_service,
        license_service=license_service,
        seat_allocator=seat_allocator,
        alert_service=AlertService(asset_service, license_service, notifier),
        holdings_service=HoldingsService(
            employee_repository, assignment_service, license_service
        ),
        offboarding_service=OffboardingService(
            employee_repository,
            asset_service,
            assignment_service,
            license_service,
            seat_allocator,
        ),
        report_service=ReportService(
            asset_service, license_service, assignment_service, employee_repository
        ),
    )
    seed_admin(employee_service)
    login_menu(context)


if __name__ == "__main__":
    main()
