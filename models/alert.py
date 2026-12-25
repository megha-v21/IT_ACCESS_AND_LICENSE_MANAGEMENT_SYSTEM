from dataclasses import dataclass
from enum import Enum


class AlertType(Enum):
    WARRANTY_EXPIRING = "WARRANTY_EXPIRING"
    WARRANTY_EXPIRED = "WARRANTY_EXPIRED"
    LICENSE_EXPIRING = "LICENSE_EXPIRING"
    LICENSE_EXPIRED = "LICENSE_EXPIRED"
    OVER_ALLOCATED = "OVER_ALLOCATED"


@dataclass
class Alert:
    alert_type: AlertType
    entity: str
    message: str
    days_left: int | None = None
