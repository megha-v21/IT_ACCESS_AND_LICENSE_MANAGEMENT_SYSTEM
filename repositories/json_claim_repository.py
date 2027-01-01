from datetime import date
from pathlib import Path

from models.claim import Claim, ClaimCategory, ClaimStatus
from repositories.claim_repository import InMemoryClaimRepository
from repositories.json_store import JsonFileStore


def _date_to_text(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _text_to_date(text: str | None) -> date | None:
    return date.fromisoformat(text) if text else None


def claim_to_dict(claim: Claim) -> dict:
    return {
        "claim_id": claim.claim_id,
        "employee_id": claim.employee_id,
        "title": claim.title,
        "category": claim.category.value,
        "amount": claim.amount,
        "purchase_date": claim.purchase_date.isoformat(),
        "vendor": claim.vendor,
        "receipt_number": claim.receipt_number,
        "submitted_on": claim.submitted_on.isoformat(),
        "approver_id": claim.approver_id,
        "status": claim.status.value,
        "approved_amount": claim.approved_amount,
        "decision_comment": claim.decision_comment,
        "decided_on": _date_to_text(claim.decided_on),
        "verified_by": claim.verified_by,
        "verified_on": _date_to_text(claim.verified_on),
        "payment_reference": claim.payment_reference,
        "paid_on": _date_to_text(claim.paid_on),
        "resubmission_of": claim.resubmission_of,
        "registered_serial": claim.registered_serial,
    }


def claim_from_dict(data: dict) -> Claim:
    return Claim(
        claim_id=data["claim_id"],
        employee_id=data["employee_id"],
        title=data["title"],
        category=ClaimCategory(data["category"]),
        amount=data["amount"],
        purchase_date=date.fromisoformat(data["purchase_date"]),
        vendor=data["vendor"],
        receipt_number=data["receipt_number"],
        submitted_on=date.fromisoformat(data["submitted_on"]),
        approver_id=data.get("approver_id"),
        status=ClaimStatus(data["status"]),
        approved_amount=data.get("approved_amount"),
        decision_comment=data.get("decision_comment"),
        decided_on=_text_to_date(data.get("decided_on")),
        verified_by=data.get("verified_by"),
        verified_on=_text_to_date(data.get("verified_on")),
        payment_reference=data.get("payment_reference"),
        paid_on=_text_to_date(data.get("paid_on")),
        resubmission_of=data.get("resubmission_of"),
        registered_serial=data.get("registered_serial"),
    )


class JsonClaimRepository(InMemoryClaimRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        for record in self._store.load():
            claim = claim_from_dict(record)
            self._claims[claim.claim_id] = claim

    def add(self, claim: Claim) -> None:
        super().add(claim)
        self._save()

    def update(self, claim: Claim) -> None:
        super().update(claim)
        self._save()

    def _save(self) -> None:
        self._store.save([claim_to_dict(c) for c in self._claims.values()])
