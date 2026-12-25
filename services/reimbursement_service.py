from dataclasses import dataclass
from datetime import date

import config
from exceptions import AppError
from models.claim import Claim, ClaimCategory, ClaimStatus
from models.employee import EmployeeStatus
from repositories.claim_repository import IClaimRepository
from repositories.employee_repository import IEmployeeRepository
from services.approver_service import ApproverService
from services.claim_rules import (
    CategoryLimitRule,
    ClaimWindowRule,
    DuplicateReceiptRule,
    IClaimRule,
)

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
    ) -> None:
        self._claims = claims
        self._employees = employees
        self._approvers = approvers
        self._rules = rules if rules is not None else [
            ClaimWindowRule(),
            DuplicateReceiptRule(),
            CategoryLimitRule(config.CLAIM_CATEGORY_MONTHLY_LIMITS),
        ]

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
        )

        existing = self._claims.list_all()
        warnings = []
        for rule in self._rules:
            warning = rule.check(claim, existing, today)
            if warning:
                warnings.append(warning)

        self._claims.add(claim)
        return ClaimSubmission(claim, warnings)

    def cancel_claim(self, claim_id: str, employee_id: str, today: date) -> Claim:
        claim = self.get_claim(claim_id)
        if claim.employee_id != employee_id.strip():
            raise AppError("You can only cancel your own claims.")
        claim.change_status(ClaimStatus.CANCELLED)
        claim.decided_on = today
        self._claims.update(claim)
        return claim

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
