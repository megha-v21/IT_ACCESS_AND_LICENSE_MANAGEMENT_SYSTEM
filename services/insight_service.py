from datetime import date

from models.insights import Insight, InsightData, InsightQuestion
from repositories.ai_seat_repository import IAISeatRepository
from repositories.claim_repository import IClaimRepository
from repositories.employee_repository import IEmployeeRepository
from repositories.request_repository import IRequestRepository
from repositories.usage_repository import IUsageRepository
from services.ai_plan_service import AIPlanService
from services.asset_service import AssetService
from services.assignment_service import AssignmentService
from services.insight_provider import IInsightProvider
from services.license_service import LicenseService


class InsightService:
    def __init__(
        self,
        provider: IInsightProvider,
        assets: AssetService,
        licenses: LicenseService,
        assignments: AssignmentService,
        employees: IEmployeeRepository,
        plans: AIPlanService | None = None,
        usages: IUsageRepository | None = None,
        seats: IAISeatRepository | None = None,
        requests: IRequestRepository | None = None,
        claims: IClaimRepository | None = None,
    ) -> None:
        self._provider = provider
        self._assets = assets
        self._licenses = licenses
        self._assignments = assignments
        self._employees = employees
        self._plans = plans
        self._usages = usages
        self._seats = seats
        self._requests = requests
        self._claims = claims

    def get_insights(self, today: date) -> list[Insight]:
        return self._provider.insights(self._snapshot(today))

    def risk_summary(self, today: date) -> str:
        return self._provider.risk_summary(self._snapshot(today))

    def questions(self) -> list[InsightQuestion]:
        return list(InsightQuestion)

    def ask(self, question: InsightQuestion, today: date) -> str:
        return self._provider.answer(question, self._snapshot(today))

    def _snapshot(self, today: date) -> InsightData:
        plans = self._plans.list_plans() if self._plans is not None else []
        usages = []
        if self._usages is not None:
            for plan in plans:
                usages.extend(self._usages.list_for_plan(plan.plan_id))
        return InsightData(
            today=today,
            assets=self._assets.list_assets(),
            licenses=self._licenses.list_licenses(),
            active_assignments=self._assignments.active_assignments(),
            employees={e.employee_id: e for e in self._employees.list_all()},
            plans=plans,
            usages=usages,
            seats=self._seats.list_all() if self._seats is not None else [],
            requests=self._requests.list_all() if self._requests is not None else [],
            claims=self._claims.list_all() if self._claims is not None else [],
        )
