from pathlib import Path

import config
from console.context import AppContext
from console.menus import login_menu
from models.employee import Role
from repositories.json_ai_plan_repository import JsonAIPlanRepository
from repositories.json_ai_seat_repository import JsonAISeatRepository
from repositories.json_allocation_repository import JsonAllocationRepository
from repositories.json_asset_repository import JsonAssetRepository
from repositories.json_assignment_repository import JsonAssignmentRepository
from repositories.json_claim_repository import JsonClaimRepository
from repositories.json_delegation_repository import JsonDelegationRepository
from repositories.json_employee_repository import JsonEmployeeRepository
from repositories.json_license_repository import JsonLicenseRepository
from repositories.json_project_repository import JsonProjectRepository
from repositories.json_request_repository import JsonRequestRepository
from repositories.json_top_up_repository import JsonTopUpRepository
from repositories.json_usage_repository import JsonUsageRepository
from services import audit_actions as actions
from services.ai_plan_service import AIPlanService
from services.ai_request_validator import AIRequestValidator
from services.ai_seat_service import AISeatService
from services.alert_service import AlertService
from services.approver_service import ApproverService
from services.asset_service import AssetService
from services.assignment_service import AssignmentService
from services.audit_log import FileAuditLog
from services.audited import Audited
from services.auth_service import AuthService
from services.budget_status_service import BudgetStatusService
from services.claim_notifier import ClaimNotifier
from services.dashboard_service import DashboardService
from services.delegation_service import DelegationService
from services.employee_service import EmployeeService
from services.fulfilment_service import FulfilmentService
from services.holdings_service import HoldingsService
from services.insight_service import InsightService
from services.license_service import LicenseService
from services.notification_service import (
    ConsoleNotificationService,
    FileNotificationService,
    MultiChannelNotificationService,
)
from services.offboarding_service import OffboardingService
from services.payout_service import SimulatedPayoutService
from services.project_service import ProjectService
from services.reimbursement_service import ReimbursementService
from services.report_service import ReportService
from services.request_alert_publisher import RequestAlertPublisher
from services.request_maintenance_service import RequestMaintenanceService
from services.request_service import RequestService
from services.rule_based_insights import RuleBasedInsightProvider
from services.seat_allocator import SeatAllocator
from services.seat_policy import WarnOnlySeatPolicy
from services.token_budget_service import TokenBudgetService
from services.token_usage_service import TokenUsageService
from services.top_up_service import TopUpService
from services.usage_import import UsageImportService


def seed_admin(employee_service: EmployeeService) -> None:
    if not employee_service.list_employees():
        employee_service.add_employee(
            "A001", "Admin", "IT", Role.ADMIN, "admin123")


def build_context(data_dir: Path) -> AppContext:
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
        [
            ConsoleNotificationService(),
            FileNotificationService(data_dir / config.ALERT_LOG_FILE),
        ]
    )
    seat_allocator = SeatAllocator(
        license_service, employee_repository, WarnOnlySeatPolicy(), notifier
    )

    project_repository = JsonProjectRepository(data_dir / "projects.json")
    delegation_repository = JsonDelegationRepository(
        data_dir / "delegations.json")
    request_repository = JsonRequestRepository(data_dir / "requests.json")
    approver_service = ApproverService(
        employee_repository, project_repository, delegation_repository
    )

    # --- AI plans, budgets and usage (Module 9) ---
    ai_plan_service = AIPlanService(
        JsonAIPlanRepository(data_dir / "ai_plans.json"))
    allocation_repository = JsonAllocationRepository(
        data_dir / "allocations.json")
    ai_seat_repository = JsonAISeatRepository(data_dir / "ai_seats.json")
    usage_repository = JsonUsageRepository(data_dir / "usage.json")
    top_up_repository = JsonTopUpRepository(data_dir / "top_ups.json")

    token_budget_service = TokenBudgetService(
        ai_plan_service, allocation_repository, employee_repository
    )
    ai_seat_service = AISeatService(
        ai_plan_service, ai_seat_repository, employee_repository
    )
    token_usage_service = TokenUsageService(
        ai_plan_service, allocation_repository, usage_repository,
        top_up_repository, employee_repository, notifier,
    )
    budget_status_service = BudgetStatusService(
        ai_plan_service, usage_repository, ai_seat_repository,
        employee_repository, notifier,
    )
    top_up_service = TopUpService(
        ai_plan_service, token_budget_service, top_up_repository
    )
    ai_validator = AIRequestValidator(
        ai_plan_service, ai_seat_repository, allocation_repository
    )
    # A bulk import must not write one audit line per row, so it gets the plain service.
    usage_import_service = UsageImportService(token_usage_service)

    # --- Reimbursements (Module 10) ---
    claim_repository = JsonClaimRepository(data_dir / "claims.json")
    reimbursement_service = ClaimNotifier(
        ReimbursementService(
            claim_repository,
            employee_repository,
            approver_service,
            payouts=SimulatedPayoutService(),
            assets=asset_service,
        ),
        notifier,
    )

    # --- Services that need names so they can be audited ---
    alert_service = AlertService(
        asset_service, license_service, notifier,
        assignments=assignment_service,
        employees=employee_repository,
        claims=claim_repository,
    )
    request_service = RequestService(
        request_repository, employee_repository, approver_service,
        assignment_service, ai_validator,
    )
    offboarding_service = OffboardingService(
        employee_repository,
        asset_service,
        assignment_service,
        license_service,
        seat_allocator,
        ai_seats=ai_seat_service,
        requests=request_repository,
    )

    # --- Insights, audit log and dashboard ---
    insight_service = InsightService(
        RuleBasedInsightProvider(),
        asset_service,
        license_service,
        assignment_service,
        employee_repository,
        plans=ai_plan_service,
        usages=usage_repository,
        seats=ai_seat_repository,
        requests=request_repository,
        claims=claim_repository,
    )
    audit_log = FileAuditLog(data_dir / "audit.log")
    dashboard_service = DashboardService(
        asset_service, license_service, alert_service, employee_repository,
        audit_log,
    )

    # From here on, the services handed to the console are audited.
    asset_service = Audited(asset_service, audit_log, actions.ASSET_ACTIONS)
    assignment_service = Audited(
        assignment_service, audit_log, actions.ASSIGNMENT_ACTIONS)
    employee_service = Audited(
        employee_service, audit_log, actions.EMPLOYEE_ACTIONS)
    license_service = Audited(
        license_service, audit_log, actions.LICENSE_ACTIONS)
    request_service = Audited(
        request_service, audit_log, actions.REQUEST_ACTIONS)
    reimbursement_service = Audited(
        reimbursement_service, audit_log, actions.CLAIM_ACTIONS)
    ai_plan_service = Audited(
        ai_plan_service, audit_log, actions.AI_PLAN_ACTIONS)
    ai_seat_service = Audited(
        ai_seat_service, audit_log, actions.AI_SEAT_ACTIONS)
    token_budget_service = Audited(
        token_budget_service, audit_log, actions.TOKEN_BUDGET_ACTIONS)
    top_up_service = Audited(top_up_service, audit_log, actions.TOP_UP_ACTIONS)
    token_usage_service = Audited(
        token_usage_service, audit_log, actions.USAGE_ACTIONS)
    offboarding_service = Audited(
        offboarding_service, audit_log, actions.OFFBOARDING_ACTIONS)
    alert_service = Audited(alert_service, audit_log, actions.ALERT_ACTIONS)

    return AppContext(
        auth_service=AuthService(employee_repository),
        employee_service=employee_service,
        asset_service=asset_service,
        assignment_service=assignment_service,
        insight_service=insight_service,
        license_service=license_service,
        seat_allocator=seat_allocator,
        audit_log=audit_log,
        dashboard_service=dashboard_service,
        alert_service=alert_service,
        holdings_service=HoldingsService(
            employee_repository, assignment_service, license_service
        ),
        offboarding_service=offboarding_service,
        report_service=ReportService(
            asset_service, license_service, assignment_service, employee_repository
        ),
        request_service=request_service,
        fulfilment_service=Audited(
            FulfilmentService(
                request_repository, employee_repository, assignment_service,
                asset_service, license_service, seat_allocator,
                ai_seats=ai_seat_service, top_ups=top_up_service,
            ),
            audit_log,
            actions.FULFILMENT_ACTIONS,
        ),
        request_alert_publisher=RequestAlertPublisher(
            RequestMaintenanceService(
                request_repository, employee_repository, approver_service
            ),
            notifier,
        ),
        project_service=Audited(
            ProjectService(project_repository, employee_repository),
            audit_log,
            actions.PROJECT_ACTIONS,
        ),
        delegation_service=Audited(
            DelegationService(delegation_repository, employee_repository),
            audit_log,
            actions.DELEGATION_ACTIONS,
        ),
        ai_plan_service=ai_plan_service,
        token_budget_service=token_budget_service,
        ai_seat_service=ai_seat_service,
        token_usage_service=token_usage_service,
        budget_status_service=budget_status_service,
        top_up_service=top_up_service,
        usage_import_service=usage_import_service,
        reimbursement_service=reimbursement_service,
    )


def main() -> None:
    context = build_context(Path(config.DATA_DIR))
    seed_admin(context.employee_service)
    login_menu(context)


if __name__ == "__main__":
    main()
