from dataclasses import dataclass

from models.assignment import Assignment
from repositories.employee_repository import IEmployeeRepository
from services.asset_service import AssetService
from services.assignment_service import AssignmentService
from services.license_service import LicenseService


@dataclass
class CostReport:
    total_spend: float
    unused_seat_cost: float
    lines: list[str]


class ReportService:
    def __init__(
        self,
        asset_service: AssetService,
        license_service: LicenseService,
        assignment_service: AssignmentService,
        employee_repository: IEmployeeRepository,
    ) -> None:
        self._assets = asset_service
        self._licenses = license_service
        self._assignments = assignment_service
        self._employees = employee_repository

    def inventory_report(self) -> dict[str, dict[str, int]]:
        report: dict[str, dict[str, int]] = {}
        for asset in self._assets.list_assets():
            by_type = report.setdefault(asset.status.value, {})
            by_type[asset.asset_type.value] = by_type.get(asset.asset_type.value, 0) + 1
        return report

    def license_utilization(self) -> list[str]:
        return [
            f"{lic.software_name}: {lic.seats_used}/{lic.total_seats} seats used "
            f"({lic.utilization_percent}%)"
            for lic in self._licenses.list_licenses()
        ]

    def assets_per_department(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for assignment in self._assignments.active_assignments():
            employee = self._employees.get(assignment.employee_id)
            department = employee.department if employee else "Unknown"
            counts[department] = counts.get(department, 0) + 1
        return counts

    def assignment_history(self) -> list[Assignment]:
        return self._assignments.all_assignments()

    def cost_report(self) -> CostReport:
        total_spend = 0.0
        unused_cost = 0.0
        lines = []
        for lic in self._licenses.list_licenses():
            seat_cost = lic.cost / lic.total_seats
            unused_seats = max(0, lic.total_seats - lic.seats_used)
            unused = seat_cost * unused_seats
            total_spend += lic.cost
            unused_cost += unused
            lines.append(
                f"{lic.software_name}: cost {lic.cost}, "
                f"{unused_seats} unused seat(s) worth {unused:.2f}"
            )
        return CostReport(total_spend, unused_cost, lines)