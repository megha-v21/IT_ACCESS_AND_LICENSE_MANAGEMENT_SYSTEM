from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AuditEntry:
    timestamp: datetime
    actor: str
    action: str
    details: str = ""
