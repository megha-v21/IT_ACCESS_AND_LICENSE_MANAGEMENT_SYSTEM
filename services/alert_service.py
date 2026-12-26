from datetime import date

import config
from models.alert import Alert, AlertType
from models.asset import AssetStatus
from models.claim import ClaimStatus
from models.employee import EmployeeStatus
from services.asset_service import AssetService
from services.license_service import LicenseService
from services.notification_service import INotificationService

UNPAID_CLAIM_STATUSES = (
    ClaimStatus.SUBMITTED, ClaimStatus.MANAGER_APPROVED, ClaimStatus.VERIFIED)


class AlertService:
    def __init__(
        self,
        asset_service: AssetService,
        license_service: LicenseService,
        notifier: INotificationService,
        assignments=None,  # AssignmentService: return and offboarding rules
        employees=None,    # IEmployeeRepository: offboarding rules
        claims=None,       # IClaimRepository: unpaid claims at offboarding
    ) -> None:
        self._assets = asset_service
        self._licenses = license_service
        self._notifier = notifier
        self._assignments = assignments
        self._employees = employees
        self._claims = claims

    def active_alerts(self, today: date) -> list[Alert]:
        """Everything that needs attention now, without sending notifications."""
        return (
            self.warranty_alerts(today)
            + self.license_alerts(today)
            + self.over_allocation_alerts()
            + self.repair_overdue_alerts(today)
            + self.return_overdue_alerts(today)
            + self.offboarding_alerts()
        )

    def run_checks(self, today: date) -> list[Alert]:
        alerts = self.active_alerts(today)
        for alert in alerts:
            self._notifier.send(alert)
        return alerts

    def warranty_alerts(self, today: date, within_days: int | None = None) -> list[Alert]:
        limit = within_days if within_days is not None else max(
            config.EXPIRY_ALERT_DAYS)
        alerts = []
        for asset in self._assets.list_assets():
            if asset.status == AssetStatus.RETIRED:
                continue
            days_left = (asset.warranty_end - today).days
            serial = asset.serial_number
            if days_left < 0:
                message = f"Warranty of {serial} expired {-days_left} days ago"
                alerts.append(Alert(AlertType.WARRANTY_EXPIRED,
                              serial, message, days_left))
            elif days_left <= limit:
                message = f"Warranty of {serial} expires in {days_left} days"
                alerts.append(Alert(AlertType.WARRANTY_EXPIRING,
                              serial, message, days_left))
        return alerts

    def license_alerts(self, today: date, within_days: int | None = None) -> list[Alert]:
        limit = within_days if within_days is not None else max(
            config.EXPIRY_ALERT_DAYS)
        alerts = []
        for lic in self._licenses.list_licenses():
            days_left = (lic.expiry_date - today).days
            name = lic.software_name
            if days_left < 0:
                message = f"{name} expired {-days_left} days ago"
                alerts.append(Alert(AlertType.LICENSE_EXPIRED,
                              name, message, days_left))
            elif days_left <= limit:
                message = f"{name} expires in {days_left} days"
                alerts.append(Alert(AlertType.LICENSE_EXPIRING,
                              name, message, days_left))
        return alerts

    def over_allocation_alerts(self) -> list[Alert]:
        return [
            Alert(
                AlertType.OVER_ALLOCATED,
                lic.software_name,
                f"{lic.software_name} is over-allocated ({lic.seats_used}/{lic.total_seats})",
            )
            for lic in self._licenses.list_licenses()
            if lic.seats_used > lic.total_seats
        ]

    def repair_overdue_alerts(self, today: date) -> list[Alert]:
        alerts = []
        for asset in self._assets.list_assets():
            if asset.status != AssetStatus.IN_REPAIR or asset.repair_started_on is None:
                continue
            days = (today - asset.repair_started_on).days
            if days > config.REPAIR_OVERDUE_DAYS:
                alerts.append(Alert(
                    AlertType.REPAIR_OVERDUE, asset.serial_number,
                    f"Asset {asset.serial_number} has been in repair for {days} days "
                    f"(limit {config.REPAIR_OVERDUE_DAYS})", days))
        return alerts

    def return_overdue_alerts(self, today: date) -> list[Alert]:
        if self._assignments is None:
            return []
        alerts = []
        for assignment in self._assignments.active_assignments():
            due = assignment.due_back_on
            if due is not None and today > due:
                late = (today - due).days
                alerts.append(Alert(
                    AlertType.RETURN_OVERDUE, assignment.serial_number,
                    f"Asset {assignment.serial_number} held by {assignment.employee_id} "
                    f"was due back on {due} ({late} days ago)", -late))
        return alerts

    def offboarding_alerts(self) -> list[Alert]:
        """Leaving employees who still hold assets, and unpaid claims for finance."""
        if self._employees is None:
            return []
        alerts = []
        for employee in self._employees.list_all():
            leaving = employee.status == EmployeeStatus.OFFBOARDING
            gone = employee.status == EmployeeStatus.EXITED
            who = f"{employee.name} ({employee.employee_id})"
            if leaving and self._assignments is not None:
                held = self._assignments.active_for_employee(
                    employee.employee_id)
                if held:
                    serials = ", ".join(a.serial_number for a in held)
                    alerts.append(Alert(
                        AlertType.OFFBOARDING_ASSETS_HELD, employee.employee_id,
                        f"{who} is leaving but still holds {len(held)} asset(s): {serials}"))
            if (leaving or gone) and self._claims is not None:
                unpaid = [
                    c for c in self._claims.list_all()
                    if c.employee_id == employee.employee_id
                    and c.status in UNPAID_CLAIM_STATUSES
                ]
                if unpaid:
                    ids = ", ".join(c.claim_id for c in unpaid)
                    alerts.append(Alert(
                        AlertType.UNPAID_CLAIMS, employee.employee_id,
                        f"Finance: {who} is leaving with {len(unpaid)} unpaid "
                        f"claim(s): {ids}"))
        return alerts
