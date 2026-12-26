from dataclasses import dataclass, field
from datetime import date
from enum import Enum

from models.ai_plan import AIPlan
from models.ai_seat import AISeat
from models.asset import Asset
from models.assignment import Assignment
from models.claim import Claim
from models.employee import Employee
from models.license import License
from models.request import Request
from models.token_usage import TokenUsage


class InsightCategory(Enum):
    LICENSE = "LICENSE"
    ASSET = "ASSET"
    COST = "COST"
    AI = "AI"
    APPROVAL = "APPROVAL"
    CLAIM = "CLAIM"


class InsightSeverity(Enum):
    INFO = "INFO"
    WARNING = "WARNING"


class InsightQuestion(Enum):
    MOST_ASSETS = "Who holds the most assets?"
    LOWEST_UTILIZATION = "Which license has the lowest utilization?"
    MOST_LAPTOPS_DEPARTMENT = "Which department owns the most laptops?"
    EXPIRING_THIS_MONTH = "What is expiring this month?"
    MOST_AI_TOKENS_TEAM = "Which team has used the most AI tokens this month?"
    MOST_PENDING_APPROVALS = "Who has the most pending approvals?"
    IDLE_AI_SEATS = "Which AI seats have not been used in 30 days?"
    REIMBURSED_THIS_QUARTER = "How much was reimbursed this quarter?"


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
    plans: list[AIPlan] = field(default_factory=list)
    usages: list[TokenUsage] = field(default_factory=list)
    seats: list[AISeat] = field(default_factory=list)
    requests: list[Request] = field(default_factory=list)
    claims: list[Claim] = field(default_factory=list)
