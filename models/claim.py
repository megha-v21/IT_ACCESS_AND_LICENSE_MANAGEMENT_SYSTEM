from dataclasses import dataclass
from datetime import date
from enum import Enum

from exceptions import AppError


class ClaimCategory(Enum):
    SOFTWARE = "SOFTWARE"
    HARDWARE = "HARDWARE"
    AI_SUBSCRIPTION = "AI_SUBSCRIPTION"
    PERIPHERALS = "PERIPHERALS"
    OTHERS = "OTHERS"


class ClaimStatus(Enum):
    SUBMITTED = "SUBMITTED"
    MANAGER_APPROVED = "MANAGER_APPROVED"
    VERIFIED = "VERIFIED"
    PAID = "PAID"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


ALLOWED_TRANSITIONS: dict[ClaimStatus, frozenset[ClaimStatus]] = {
    ClaimStatus.SUBMITTED: frozenset({
        ClaimStatus.MANAGER_APPROVED, ClaimStatus.REJECTED, ClaimStatus.CANCELLED,
    }),
    ClaimStatus.MANAGER_APPROVED: frozenset({
        ClaimStatus.VERIFIED, ClaimStatus.REJECTED,
    }),
    ClaimStatus.VERIFIED: frozenset({ClaimStatus.PAID}),
    ClaimStatus.PAID: frozenset(),
    ClaimStatus.REJECTED: frozenset(),
    ClaimStatus.CANCELLED: frozenset(),
}


def can_move_to(current: ClaimStatus, new: ClaimStatus) -> bool:
    return new in ALLOWED_TRANSITIONS[current]


@dataclass
class Claim:
    claim_id: str
    employee_id: str
    title: str
    category: ClaimCategory
    amount: int
    purchase_date: date
    vendor: str
    receipt_number: str
    submitted_on: date
    approver_id: str | None = None
    status: ClaimStatus = ClaimStatus.SUBMITTED
    approved_amount: int | None = None
    decision_comment: str | None = None
    decided_on: date | None = None
    verified_by: str | None = None
    verified_on: date | None = None
    payment_reference: str | None = None
    paid_on: date | None = None
    resubmission_of: str | None = None
    registered_serial: str | None = None

    @property
    def is_live(self) -> bool:
        """Rejected and cancelled claims no longer count against limits or duplicates."""
        return self.status not in (ClaimStatus.REJECTED, ClaimStatus.CANCELLED)

    def change_status(self, new_status: ClaimStatus) -> None:
        if not can_move_to(self.status, new_status):
            raise AppError(
                f"Claim {self.claim_id} cannot move from "
                f"{self.status.value} to {new_status.value}."
            )
        self.status = new_status
