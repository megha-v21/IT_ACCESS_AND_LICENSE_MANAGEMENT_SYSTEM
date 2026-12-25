from dataclasses import dataclass

from services.alert_service import AlertService
from services.asset_service import AssetService
from services.assignment_service import AssignmentService
from services.auth_service import AuthService
from services.employee_service import EmployeeService
from services.holdings_service import HoldingsService
from services.license_service import LicenseService
from services.offboarding_service import OffboardingService
from services.report_service import ReportService
from services.seat_allocator import SeatAllocator


@dataclass
class AppContext:
    auth_service: AuthService
    employee_service: EmployeeService
    asset_service: AssetService
    assignment_service: AssignmentService
    license_service: LicenseService
    seat_allocator: SeatAllocator
    alert_service: AlertService
    holdings_service: HoldingsService
    offboarding_service: OffboardingService
    report_service: ReportService