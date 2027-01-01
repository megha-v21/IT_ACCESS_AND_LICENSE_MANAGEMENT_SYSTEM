from dataclasses import dataclass
from datetime import date

from models.alert import Alert
from models.asset import AssetStatus
from models.audit import AuditEntry
from models.employee import Employee, EmployeeStatus
from repositories.employee_repository import IEmployeeRepository
from services.alert_service import AlertService
from services.asset_service import AssetService
from services.audit_log import IAuditLog
from services.license_service import LicenseService


@dataclass(frozen=True)
class Dashboard:
    assets_by_status: dict[AssetStatus, int]
    license_lines: list[str]
    alerts: list[Alert]
    pending_offboardings: list[Employee]
    recent_activities: list[AuditEntry]


class DashboardService:
    def __init__(
        self,
        assets: AssetService,
        licenses: LicenseService,
        alerts: AlertService,
        employees: IEmployeeRepository,
        audit: IAuditLog,
    ) -> None:
        self._assets = assets
        self._licenses = licenses
        self._alerts = alerts
        self._employees = employees
        self._audit = audit

    def build(self, today: date, recent: int = 5) -> Dashboard:
        counts = {status: 0 for status in AssetStatus}
        for asset in self._assets.list_assets():
            counts[asset.status] += 1
        license_lines = [
            f"{lic.software_name}: {lic.seats_used}/{lic.total_seats} seats "
            f"({lic.utilization_percent}%)"
            for lic in self._licenses.list_licenses()
        ]
        offboarding = sorted(
            (e for e in self._employees.list_all()
             if e.status == EmployeeStatus.OFFBOARDING),
            key=lambda e: e.employee_id,
        )
        return Dashboard(
            counts,
            license_lines,
            self._alerts.active_alerts(today),
            offboarding,
            self._audit.recent(recent),
        )
