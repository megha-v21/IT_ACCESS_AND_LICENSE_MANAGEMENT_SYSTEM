from dataclasses import dataclass
from datetime import date
from enum import Enum


class AssetType(Enum):
    LAPTOP = "LAPTOP"
    MONITOR = "MONITOR"
    KEYBOARD = "KEYBOARD"
    MOUSE = "MOUSE"
    PHONE = "PHONE"
    OTHERS = "OTHERS"


class AssetStatus(Enum):
    AVAILABLE = "AVAILABLE"
    ASSIGNED = "ASSIGNED"
    IN_REPAIR = "IN_REPAIR"
    RETIRED = "RETIRED"


@dataclass
class Asset:
    serial_number: str
    asset_type: AssetType
    brand_model: str
    purchase_date: date
    warranty_end: date
    status: AssetStatus = AssetStatus.AVAILABLE
    repair_count: int = 0
    repair_started_on: date | None = None
