from dataclasses import dataclass

from services.ai_plan_service import AIPlanService
from services.reimbursement_service import ReimbursementService
from services.ai_seat_service import AISeatService
from services.alert_service import AlertService
from services.asset_service import AssetService
from services.assignment_service import AssignmentService
from services.auth_service import AuthService
from services.budget_status_service import BudgetStatusService
from services.delegation_service import DelegationService
from services.employee_service import EmployeeService
from services.fulfilment_service import FulfilmentService
from services.holdings_service import HoldingsService
from services.license_service import LicenseService
from services.offboarding_service import OffboardingService
from services.project_service import ProjectService
from services.report_service import ReportService
from services.request_alert_publisher import RequestAlertPublisher
from services.request_service import RequestService
from services.seat_allocator import SeatAllocator
from services.token_budget_service import TokenBudgetService
from services.token_usage_service import TokenUsageService
from services.top_up_service import TopUpService
from services.usage_import import UsageImportService
from services.ai_plan_service import AIPlanService
from services.ai_seat_service import AISeatService
from services.budget_status_service import BudgetStatusService
from services.token_budget_service import TokenBudgetService
from services.token_usage_service import TokenUsageService
from services.top_up_service import TopUpService
from services.usage_import import UsageImportService
from services.insight_service import InsightService
from services.audit_log import IAuditLog
from services.dashboard_service import DashboardService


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
    request_service: RequestService
    fulfilment_service: FulfilmentService
    request_alert_publisher: RequestAlertPublisher
    project_service: ProjectService
    delegation_service: DelegationService
    ai_plan_service: AIPlanService
    token_budget_service: TokenBudgetService
    ai_seat_service: AISeatService
    token_usage_service: TokenUsageService
    budget_status_service: BudgetStatusService
    top_up_service: TopUpService
    usage_import_service: UsageImportService
    ai_plan_service: AIPlanService
    token_budget_service: TokenBudgetService
    ai_seat_service: AISeatService
    token_usage_service: TokenUsageService
    budget_status_service: BudgetStatusService
    top_up_service: TopUpService
    usage_import_service: UsageImportService
    reimbursement_service: ReimbursementService
    insight_service: InsightService
    audit_log: IAuditLog
    dashboard_service: DashboardService
