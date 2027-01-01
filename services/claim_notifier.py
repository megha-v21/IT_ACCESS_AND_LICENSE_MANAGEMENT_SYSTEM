import functools

from models.alert import Alert, AlertType
from services.notification_service import INotificationService


def _amount(claim) -> int:
    return claim.approved_amount if claim.approved_amount is not None else claim.amount


_MESSAGES = {
    "submit_claim": lambda c: (
        AlertType.CLAIM_UPDATE,
        f"Claim {c.claim_id} submitted by {c.employee_id}. "
        f"Waiting for approval by {c.approver_id}."),
    "resubmit_claim": lambda c: (
        AlertType.CLAIM_UPDATE,
        f"Claim {c.claim_id} resubmitted by {c.employee_id}. "
        f"Waiting for approval by {c.approver_id}."),
    "cancel_claim": lambda c: (
        AlertType.CLAIM_UPDATE, f"Claim {c.claim_id} was cancelled."),
    "approve_claim": lambda c: (
        AlertType.CLAIM_UPDATE,
        f"Claim {c.claim_id} approved for {_amount(c)}. "
        "Waiting for finance verification."),
    "reject_claim": lambda c: (
        AlertType.CLAIM_UPDATE,
        f"Claim {c.claim_id} was rejected: {c.decision_comment}"),
    "verify_claim": lambda c: (
        AlertType.CLAIM_UPDATE,
        f"Claim {c.claim_id} verified by finance. Waiting for payment."),
    "mark_paid": lambda c: (
        AlertType.CLAIM_PAID,
        f"Payment completed: claim {c.claim_id}, {_amount(c)} paid to "
        f"{c.employee_id} (ref {c.payment_reference})."),
}


class ClaimNotifier:
    """Wraps the reimbursement service and sends a notification after each claim step."""

    def __init__(self, inner, notifier: INotificationService) -> None:
        self._inner = inner
        self._notifier = notifier

    def __getattr__(self, name: str):
        attribute = getattr(self._inner, name)
        build = _MESSAGES.get(name)
        if build is None or not callable(attribute):
            return attribute

        @functools.wraps(attribute)
        def notified_call(*args, **kwargs):
            result = attribute(*args, **kwargs)
            # submit returns a wrapper
            claim = getattr(result, "claim", result)
            alert_type, message = build(claim)
            self._notifier.send(Alert(alert_type, claim.claim_id, message))
            return result

        return notified_call
