from datetime import date

from models.insights import Insight, InsightData, InsightQuestion
from repositories.employee_repository import IEmployeeRepository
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
    ) -> None:
        self._provider = provider
        self._assets = assets
        self._licenses = licenses
        self._assignments = assignments
        self._employees = employees

    def get_insights(self, today: date) -> list[Insight]:
        return self._provider.insights(self._snapshot(today))

    def risk_summary(self, today: date) -> str:
        return self._provider.risk_summary(self._snapshot(today))

    def questions(self) -> list[InsightQuestion]:
        return list(InsightQuestion)

    def ask(self, question: InsightQuestion, today: date) -> str:
        return self._provider.answer(question, self._snapshot(today))

    def _snapshot(self, today: date) -> InsightData:
        active = self._assignments.active_assignments()
        employees = {}
        for employee_id in {a.employee_id for a in active}:
            employee = self._employees.get(employee_id)
            if employee is not None:
                employees[employee_id] = employee
        return InsightData(
            today=today,
            assets=self._assets.list_assets(),
            licenses=self._licenses.list_licenses(),
            active_assignments=active,
            employees=employees,
        )
