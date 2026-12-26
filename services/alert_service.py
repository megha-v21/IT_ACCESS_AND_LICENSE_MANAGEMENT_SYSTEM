from services.notification_service import INotificationService
from services.license_service import LicenseService
from services.asset_service import AssetService
from models.asset import AssetStatus
from models.alert import Alert, AlertType
import config
from datetime import date


class AlertService:
    def __init__(
        self,
        asset_service: AssetService,
        license_service: LicenseService,
        notifier: INotificationService,
    ) -> None:
        self._assets = asset_service
        self._licenses = license_service
        self._notifier = notifier

    def run_checks(self, today: date) -> list[Alert]:
        alerts = (
            self.warranty_alerts(today)
            + self.license_alerts(today)
            + self.over_allocation_alerts()
        )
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

    def active_alerts(self, today: date) -> list[Alert]:
        """Everything that needs attention now, without sending notifications."""
        return (
            self.warranty_alerts(today)
            + self.license_alerts(today)
            + self.over_allocation_alerts()
        )

    def run_checks(self, today: date) -> list[Alert]:
        alerts = self.active_alerts(today)
        for alert in alerts:
            self._notifier.send(alert)
        return alerts
