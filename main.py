from pathlib import Path
import config
from console.context import AppContext
from console.menus import login_menu
from models.employee import Role
from repositories.json_asset_repository import JsonAssetRepository
from repositories.json_assignment_repository import JsonAssignmentRepository
from repositories.json_employee_repository import JsonEmployeeRepository
from repositories.json_license_repository import JsonLicenseRepository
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
    data_dir = Path(config.DATA_DIR)
    employee_repository = JsonEmployeeRepository(data_dir / "employees.json")
    employee_service = EmployeeService(employee_repository)
    asset_service = AssetService(JsonAssetRepository(data_dir / "assets.json"))
    assignment_service = AssignmentService(
        JsonAssignmentRepository(data_dir / "assignments.json"),
        asset_service,
        employee_repository,
    )
    license_service = LicenseService(
        JsonLicenseRepository(data_dir / "licenses.json"))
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
