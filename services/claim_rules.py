from abc import ABC, abstractmethod
from datetime import date

import config
from exceptions import AppError
from models.claim import Claim, ClaimCategory


class IClaimRule(ABC):
    @abstractmethod
    def check(self, claim: Claim, existing: list[Claim], today: date) -> str | None:
        """Raise AppError to block the claim, or return a warning to allow it."""


class ClaimWindowRule(IClaimRule):
    def check(self, claim: Claim, existing: list[Claim], today: date) -> str | None:
        age = (today - claim.purchase_date).days
        if age < 0:
            raise AppError("The purchase date cannot be in the future.")
        if age > config.CLAIM_WINDOW_DAYS:
            raise AppError(
                f"Claims must be submitted within {config.CLAIM_WINDOW_DAYS} "
                f"days of the purchase ({age} days have passed)."
            )
        return None


class DuplicateReceiptRule(IClaimRule):
    def check(self, claim: Claim, existing: list[Claim], today: date) -> str | None:
        receipt = claim.receipt_number.casefold()
        for other in existing:
            if not other.is_live or other.claim_id == claim.claim_id:
                continue
            if other.receipt_number.casefold() == receipt:
                raise AppError(
                    f"Receipt {claim.receipt_number} was already claimed "
                    f"({other.claim_id})"
                )
            if (
                other.vendor.casefold() == claim.vendor.casefold()
                and other.amount == claim.amount
                and other.purchase_date == claim.purchase_date
            ):
                raise AppError(
                    "A claim with the same vendor, amount and date already "
                    f"exists ({other.claim_id})."
                )
        return None


class CategoryLimitRule(IClaimRule):
    def __init__(self, limits: dict[str, int]) -> None:
        self._limits = limits

    def remaining(
        self, employee_id: str, category: ClaimCategory,
        month_of: date, existing: list[Claim],
    ) -> int | None:
        """Tokens left of this month's limit, or None if the category has no limit."""
        limit = self._limits.get(category.value)
        if limit is None:
            return None
        used = sum(
            c.approved_amount if c.approved_amount is not None else c.amount
            for c in existing
            if c.is_live
            and c.employee_id == employee_id
            and c.category == category
            and (c.purchase_date.year, c.purchase_date.month)
            == (month_of.year, month_of.month)
        )
        return limit - used

    def check(self, claim: Claim, existing: list[Claim], today: date) -> str | None:
        others = [c for c in existing if c.claim_id != claim.claim_id]
        remaining = self.remaining(
            claim.employee_id, claim.category, claim.purchase_date, others
        )
        if remaining is None:
            return None
        if remaining <= 0:
            raise AppError(
                f"The monthly {claim.category.value} limit is already used up "
                f"for {claim.purchase_date:%B %Y}."
            )
        if claim.amount > remaining:
            return (
                f"Only {remaining} of the monthly {claim.category.value} limit "
                "remains. The manager may approve a reduced amount."
            )
        return None