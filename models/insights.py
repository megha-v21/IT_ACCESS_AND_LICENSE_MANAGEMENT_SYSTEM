from dataclasses import dataclass
from datetime import date
from enum import Enum

from models.asset import Asset
from models.assignment import Assignment
from models.employee import Employee
from models.license import License


class InsightCategory(Enum):
    LICENSE = "LICENSE"
    ASSET = "ASSET"
    COST = "COST"


class InsightSeverity(Enum):
    INFO = "INFO"
    WARNING = "WARNING"


class InsightQuestion(Enum):
    MOST_ASSETS = "Who holds the most assets?"
    LOWEST_UTILIZATION = "Which license has the lowest utilization?"
    MOST_LAPTOPS_DEPARTMENT = "Which department owns the most laptops?"
    EXPIRING_THIS_MONTH = "What is expiring this month?"


@dataclass(frozen=True)
class Insight:
    category: InsightCategory
    severity: InsightSeverity
    message: str
    subject: str = ""


@dataclass(frozen=True)
class InsightData:
    """Plain snapshot of the system. Any provider, rule-based or AI, reads only this."""

    today: date
    assets: list[Asset]
    licenses: list[License]
    active_assignments: list[Assignment]
    employees: dict[str, Employee]
