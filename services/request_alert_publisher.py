from datetime import date

from models.alert import Alert, AlertType
from services.notification_service import INotificationService
from services.request_maintenance_service import (
    RequestEventKind,
    RequestMaintenanceService,
)

_ALERT_TYPES = {
    RequestEventKind.REMINDER: AlertType.APPROVAL_REMINDER,
    RequestEventKind.ESCALATED: AlertType.REQUEST_ESCALATED,
    RequestEventKind.EXPIRED: AlertType.REQUEST_EXPIRED,
}


class RequestAlertPublisher:
    """Runs the request time rules and sends each event as an alert."""

    def __init__(
        self,
        maintenance: RequestMaintenanceService,
        notifier: INotificationService,
    ) -> None:
        self._maintenance = maintenance
        self._notifier = notifier

    def run(self, today: date) -> list[Alert]:
        alerts = [
            Alert(
                _ALERT_TYPES[event.kind],
                event.request_id,
                f"To {event.recipient_id}: {event.message}",
            )
            for event in self._maintenance.run_checks(today)
        ]
        for alert in alerts:
            self._notifier.send(alert)
        return alerts
