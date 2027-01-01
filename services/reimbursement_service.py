from dataclasses import dataclass
from datetime import date

import config
from exceptions import AppError
from models.claim import Claim, ClaimCategory, ClaimStatus
from models.employee import EmployeeStatus, Role
from repositories.claim_repository import IClaimRepository
from repositories.employee_repository import IEmployeeRepository
from services.approver_service import ApproverService
from services.claim_rules import (
    CategoryLimitRule,
    ClaimWindowRule,
    DuplicateReceiptRule,
    IClaimRule,
)
from services.payout_service import IPayoutService, SimulatedPayoutService

# Employees may claim while active or while offboarding, but not once exited.
CLAIMING_STATUSES = (EmployeeStatus.ACTIVE, EmployeeStatus.OFFBOARDING)


@dataclass(frozen=True)
class ClaimSubmission:
    claim: Claim
    warnings: list[str]


class ReimbursementService:
    def __init__(
        self,
        claims: IClaimRepository,
        employees: IEmployeeRepository,
        approvers: ApproverService,
        rules: list[IClaimRule] | None = None,
        payouts: IPayoutService | None = None,
        assets=None,  # AssetService: only get_asset(serial) is used
    ) -> None:
        self._claims = claims
        self._employees = employees
        self._approvers = approvers
        self._rules = rules if rules is not None else [
            ClaimWindowRule(),
            DuplicateReceiptRule(),
            CategoryLimitRule(config.CLAIM_CATEGORY_MONTHLY_LIMITS),
        ]
        self._limit_rule = next(
            (r for r in self._rules if isinstance(r, CategoryLimitRule)), None
        )
        self._payouts = payouts if payouts is not None else SimulatedPayoutService()
        self._assets = assets

    # ---------- employee ----------

    def submit_claim(
        self,
        employee_id: str,
        title: str,
        category: ClaimCategory,
        amount: int,
        purchase_date: date,
        vendor: str,
        receipt_number: str,
        today: date,
    ) -> ClaimSubmission:
        return self._create_claim(
            employee_id, title, category, amount, purchase_date, vendor,
            receipt_number, today, None,
        )

    def resubmit_claim(
        self,
        claim_id: str,
        employee_id: str,
        title: str,
        category: ClaimCategory,
        amount: int,
        purchase_date: date,
        vendor: str,
        receipt_number: str,
        today: date,
    ) -> ClaimSubmission:
        old = self.get_claim(claim_id)
        if old.employee_id != employee_id.strip():
            raise AppError("You can only resubmit your own claims.")
        if old.status != ClaimStatus.REJECTED:
            raise AppError("Only a rejected claim can be resubmitted.")
        if old.resubmission_of is not None:
            raise AppError(
                f"{old.claim_id} was already a resubmission and cannot be "
                "resubmitted again."
            )
        for other in self._claims.list_all():
            if other.resubmission_of == old.claim_id:
                raise AppError(
                    f"{old.claim_id} was already resubmitted ({other.claim_id}).")
        return self._create_claim(
            employee_id, title, category, amount, purchase_date, vendor,
            receipt_number, today, old.claim_id,
        )

    def cancel_claim(self, claim_id: str, employee_id: str, today: date) -> Claim:
        claim = self.get_claim(claim_id)
        if claim.employee_id != employee_id.strip():
            raise AppError("You can only cancel your own claims.")
        claim.change_status(ClaimStatus.CANCELLED)
        claim.decided_on = today
        self._claims.update(claim)
        return claim

    # ---------- manager ----------

    def approve_claim(
        self,
        claim_id: str,
        approver_id: str,
        approved_amount: int | None,
        comment: str | None,
        today: date,
    ) -> Claim:
        claim = self.get_claim(claim_id)
        if not self._approvers.may_decide(claim, approver_id.strip(), today):
            raise AppError("You are not allowed to decide this claim.")
        if claim.status != ClaimStatus.SUBMITTED:
            raise AppError(
                f"Claim {claim.claim_id} is {claim.status.value} and can no "
                "longer be approved."
            )
        amount = claim.amount if approved_amount is None else approved_amount
        if amount < 1 or amount > claim.amount:
            raise AppError(
                f"The approved amount must be between 1 and {claim.amount}."
            )
        comment = (comment or "").strip() or None
        if amount < claim.amount and comment is None:
            raise AppError(
                "A comment is required when approving a reduced amount.")
        self._check_remaining_limit(claim, amount)

        claim.change_status(ClaimStatus.MANAGER_APPROVED)
        claim.approved_amount = amount
        claim.decision_comment = comment
        claim.decided_on = today
        self._claims.update(claim)
        return claim

    def reject_claim(
        self, claim_id: str, person_id: str, comment: str, today: date
    ) -> Claim:
        if not comment or not comment.strip():
            raise AppError("A reason is required to reject a claim.")
        claim = self.get_claim(claim_id)
        if claim.status == ClaimStatus.SUBMITTED:
            if not self._approvers.may_decide(claim, person_id.strip(), today):
                raise AppError("You are not allowed to decide this claim.")
        elif claim.status == ClaimStatus.MANAGER_APPROVED:
            self._require_finance(person_id, claim)
        else:
            raise AppError(
                f"Claim {claim.claim_id} is {claim.status.value} and cannot be rejected."
            )
        claim.change_status(ClaimStatus.REJECTED)
        claim.decision_comment = comment.strip()
        claim.decided_on = today
        self._claims.update(claim)
        return claim

    # ---------- finance ----------

    def verify_claim(self, claim_id: str, finance_id: str, today: date) -> Claim:
        claim = self.get_claim(claim_id)
        finance = self._require_finance(finance_id, claim)
        if claim.status != ClaimStatus.MANAGER_APPROVED:
            raise AppError(
                f"Claim {claim.claim_id} is {claim.status.value} and cannot be verified."
            )
        claim.change_status(ClaimStatus.VERIFIED)
        claim.verified_by = finance.employee_id
        claim.verified_on = today
        self._claims.update(claim)
        return claim

    def mark_paid(
        self,
        claim_id: str,
        finance_id: str,
        payment_reference: str,
        today: date,
        registered_serial: str | None = None,
    ) -> Claim:
        claim = self.get_claim(claim_id)
        self._require_finance(finance_id, claim)
        if claim.status == ClaimStatus.PAID:
            raise AppError(f"Claim {claim.claim_id} is already paid.")
        if claim.status != ClaimStatus.VERIFIED:
            raise AppError(f"Claim {claim.claim_id} is not verified")
        reference = payment_reference.strip()
        if not reference:
            raise AppError("A payment reference is required.")

        serial = None
        if claim.category == ClaimCategory.HARDWARE:
            serial = self._registered_serial(claim, registered_serial)

        amount = claim.approved_amount if claim.approved_amount is not None else claim.amount
        self._payouts.pay(claim.employee_id, amount, reference)

        claim.change_status(ClaimStatus.PAID)
        claim.payment_reference = reference
        claim.paid_on = today
        claim.registered_serial = serial
        self._claims.update(claim)
        return claim

    # ---------- queries ----------

    def get_claim(self, claim_id: str) -> Claim:
        claim = self._claims.get(claim_id.strip().upper())
        if claim is None:
            raise AppError(f"Claim {claim_id.strip()} not found.")
        return claim

    def claims_for_employee(self, employee_id: str) -> list[Claim]:
        return [
            c for c in self._claims.list_all()
            if c.employee_id == employee_id.strip()
        ]

    def all_claims(self) -> list[Claim]:
        return self._claims.list_all()

    def pending_for_approver(self, person_id: str, today: date) -> list[Claim]:
        return [
            c for c in self._claims.list_all()
            if c.status == ClaimStatus.SUBMITTED
            and self._approvers.may_decide(c, person_id.strip(), today)
        ]

    def awaiting_verification(self) -> list[Claim]:
        return self._with_status(ClaimStatus.MANAGER_APPROVED)

    def awaiting_payment(self) -> list[Claim]:
        return self._with_status(ClaimStatus.VERIFIED)

    def monthly_totals(self, employee_id: str | None = None) -> dict[str, int]:
        """Amount reimbursed (PAID claims) per month, keyed 'YYYY-MM'."""
        totals: dict[str, int] = {}
        for claim in self._claims.list_all():
            if claim.status != ClaimStatus.PAID or claim.paid_on is None:
                continue
            if employee_id is not None and claim.employee_id != employee_id.strip():
                continue
            key = f"{claim.paid_on:%Y-%m}"
            amount = claim.approved_amount if claim.approved_amount is not None else claim.amount
            totals[key] = totals.get(key, 0) + amount
        return dict(sorted(totals.items()))

    # ---------- internals ----------

    def _create_claim(
        self, employee_id, title, category, amount, purchase_date, vendor,
        receipt_number, today, resubmission_of,
    ) -> ClaimSubmission:
        employee = self._employees.get(employee_id.strip())
        if employee is None:
            raise AppError(f"Employee {employee_id.strip()} not found.")
        if employee.status not in CLAIMING_STATUSES:
            raise AppError(f"{employee.name} can no longer submit claims.")

        title, vendor = title.strip(), vendor.strip()
        receipt_number = receipt_number.strip()
        if not title:
            raise AppError("A title is required.")
        if not vendor:
            raise AppError("A vendor is required.")
        if not receipt_number:
            raise AppError("A receipt number is required.")
        if amount < 1:
            raise AppError("The amount must be at least 1.")

        approver = self._approvers.find_approver(employee, None)
        claim = Claim(
            claim_id=self._claims.next_id(),
            employee_id=employee.employee_id,
            title=title,
            category=category,
            amount=amount,
            purchase_date=purchase_date,
            vendor=vendor,
            receipt_number=receipt_number,
            submitted_on=today,
            approver_id=approver.employee_id,
            resubmission_of=resubmission_of,
        )

        existing = self._claims.list_all()
        warnings = []
        for rule in self._rules:
            warning = rule.check(claim, existing, today)
            if warning:
                warnings.append(warning)

        self._claims.add(claim)
        return ClaimSubmission(claim, warnings)

    def _with_status(self, status: ClaimStatus) -> list[Claim]:
        return [c for c in self._claims.list_all() if c.status == status]

    def _require_finance(self, person_id: str, claim: Claim):
        person = self._employees.get(person_id.strip())
        if (
            person is None
            or person.role != Role.FINANCE
            or person.status != EmployeeStatus.ACTIVE
        ):
            raise AppError("Only a finance user can do this.")
        if person.employee_id == claim.employee_id:
            raise AppError("Nobody can process their own claim.")
        return person

    def _check_remaining_limit(self, claim: Claim, amount: int) -> None:
        if self._limit_rule is None:
            return
        others = [c for c in self._claims.list_all() if c.claim_id !=
                  claim.claim_id]
        remaining = self._limit_rule.remaining(
            claim.employee_id, claim.category, claim.purchase_date, others
        )
        if remaining is not None and amount > remaining:
            raise AppError(
                f"Only {max(remaining, 0)} of the monthly {claim.category.value} "
                "limit remains. Approve that amount or less."
            )

    def _registered_serial(self, claim: Claim, serial: str | None) -> str:
        if self._assets is None:
            raise AppError("Asset registration is not set up.")
        if serial is None or not serial.strip():
            raise AppError(
                "Hardware claims need the serial number of the asset registered "
                "for this purchase."
            )
        asset = self._assets.get_asset(serial)  # raises AppError if unknown
        for other in self._claims.list_all():
            if (
                other.claim_id != claim.claim_id
                and other.registered_serial is not None
                and other.registered_serial.casefold() == asset.serial_number.casefold()
            ):
                raise AppError(
                    f"Asset {asset.serial_number} is already linked to {other.claim_id}."
                )
        return asset.serial_number
