import unittest
from types import SimpleNamespace

from exceptions import AppError
from models.alert import AlertType
from services.claim_notifier import ClaimNotifier


class RecordingNotifier:
    def __init__(self):
        self.sent = []

    def send(self, alert):
        self.sent.append(alert)


def make_claim(claim_id="C1", **changes):
    values = dict(
        claim_id=claim_id, employee_id="E1", approver_id="E50", amount=1800,
        approved_amount=None, decision_comment=None, payment_reference=None)
    values.update(changes)
    return SimpleNamespace(**values)


class FakeReimbursement:
    def submit_claim(self, employee_id):
        return SimpleNamespace(claim=make_claim())

    def approve_claim(self, claim_id):
        return make_claim(approved_amount=1500)

    def reject_claim(self, claim_id):
        return make_claim(decision_comment="Bad receipt")

    def verify_claim(self, claim_id):
        return make_claim(approved_amount=1500)

    def mark_paid(self, claim_id):
        return make_claim(approved_amount=1500, payment_reference="PAY-1")

    def cancel_claim(self, claim_id):
        raise AppError("refused")

    def get_claim(self, claim_id):
        return make_claim(claim_id)


class ClaimNotifierTest(unittest.TestCase):
    def setUp(self):
        self.notifier = RecordingNotifier()
        self.service = ClaimNotifier(FakeReimbursement(), self.notifier)

    def last(self):
        return self.notifier.sent[-1]

    def test_submission_tells_who_must_approve(self):
        result = self.service.submit_claim("E1")
        self.assertEqual(result.claim.claim_id, "C1")
        self.assertEqual(self.last().alert_type, AlertType.CLAIM_UPDATE)
        self.assertIn("approval by E50", self.last().message)

    def test_approval_reports_the_approved_amount(self):
        self.service.approve_claim("C1")
        self.assertIn("approved for 1500", self.last().message)

    def test_rejection_includes_the_reason(self):
        self.service.reject_claim("C1")
        self.assertIn("Bad receipt", self.last().message)

    def test_verification_is_announced(self):
        self.service.verify_claim("C1")
        self.assertIn("verified by finance", self.last().message)

    def test_payment_has_its_own_alert_type(self):
        self.service.mark_paid("C1")
        self.assertEqual(self.last().alert_type, AlertType.CLAIM_PAID)
        self.assertIn("1500 paid to E1 (ref PAY-1)", self.last().message)

    def test_failed_calls_send_nothing(self):
        with self.assertRaises(AppError):
            self.service.cancel_claim("C1")
        self.assertEqual(self.notifier.sent, [])

    def test_other_methods_pass_through_silently(self):
        self.assertEqual(self.service.get_claim("C9").claim_id, "C9")
        self.assertEqual(self.notifier.sent, [])


if __name__ == "__main__":
    unittest.main()
