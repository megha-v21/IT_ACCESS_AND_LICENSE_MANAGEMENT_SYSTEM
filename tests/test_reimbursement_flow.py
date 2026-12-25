import unittest
from datetime import date
from types import SimpleNamespace

from exceptions import AppError
from models.claim import ClaimCategory, ClaimStatus
from models.delegation import Delegation
from models.employee import Employee, Role
from repositories.claim_repository import InMemoryClaimRepository
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.project_repository import InMemoryProjectRepository
from services.approver_service import ApproverService
from services.reimbursement_service import ReimbursementService

TODAY = date(2026, 12, 25)
PURCHASE = date(2026, 12, 5)


class RecordingPayout:
    def __init__(self) -> None:
        self.payments = []

    def pay(self, employee_id, amount, reference):
        self.payments.append((employee_id, amount, reference))
        return "ok"


class FakeAssets:
    def __init__(self, serials) -> None:
        self._serials = set(serials)

    def get_asset(self, serial):
        serial = serial.strip()
        if serial not in self._serials:
            raise AppError(f"Asset {serial} not found.")
        return SimpleNamespace(serial_number=serial)


def make_employee(employee_id, manager_id=None, role=Role.EMPLOYEE) -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}", department="IT",
        role=role, password_hash="unused", manager_id=manager_id,
    )


class ClaimFlowBase(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        for employee in (
            make_employee("E010"),
            make_employee("E050", "E010"),
            make_employee("E101", "E050"),
            make_employee("E102", "E050"),
            make_employee("E060"),
            make_employee("F010", role=Role.FINANCE),
        ):
            self.employees.add(employee)
        self.delegations = InMemoryDelegationRepository()
        approvers = ApproverService(
            self.employees, InMemoryProjectRepository(), self.delegations)
        self.claims = InMemoryClaimRepository()
        self.payout = RecordingPayout()
        self.service = ReimbursementService(
            self.claims, self.employees, approvers,
            payouts=self.payout, assets=FakeAssets(["SN-1", "SN-2"]),
        )

    def submit(self, **changes):
        values = dict(
            employee_id="E101", title="Headset", category=ClaimCategory.PERIPHERALS,
            amount=1000, purchase_date=PURCHASE, vendor="ShopCo",
            receipt_number="INV-1", today=TODAY,
        )
        values.update(changes)
        return self.service.submit_claim(**values).claim

    def approve(self, claim, amount=None, comment=None):
        return self.service.approve_claim(
            claim.claim_id, "E050", amount, comment, TODAY)

    def verified(self, **changes):
        claim = self.submit(**changes)
        self.approve(claim)
        return self.service.verify_claim(claim.claim_id, "F010", TODAY)


class ApprovalTest(ClaimFlowBase):
    def test_full_approval(self):
        claim = self.submit()
        result = self.approve(claim)
        self.assertEqual(result.status, ClaimStatus.MANAGER_APPROVED)
        self.assertEqual(result.approved_amount, 1000)
        self.assertEqual(result.decided_on, TODAY)

    def test_reduced_approval_with_a_comment(self):
        claim = self.submit(
            category=ClaimCategory.AI_SUBSCRIPTION, amount=1800,
            vendor="AssistantCo", receipt_number="INV-88231")
        result = self.approve(claim, 1500, "Monthly limit is 1500")
        self.assertEqual(result.approved_amount, 1500)

    def test_reduced_approval_needs_a_comment(self):
        claim = self.submit()
        with self.assertRaises(AppError):
            self.approve(claim, 900, "  ")

    def test_amount_outside_the_claimed_range_is_refused(self):
        claim = self.submit()
        for bad in (0, -1, 1001):
            with self.subTest(amount=bad):
                with self.assertRaises(AppError):
                    self.approve(claim, bad, "x")

    def test_approval_cannot_exceed_the_remaining_monthly_limit(self):
        claim = self.submit(
            category=ClaimCategory.AI_SUBSCRIPTION, amount=1800,
            vendor="AssistantCo", receipt_number="INV-88231")
        with self.assertRaises(AppError):
            self.approve(claim, 1600, "x")
        with self.assertRaises(AppError):
            self.approve(claim)
        self.assertEqual(
            self.service.get_claim(claim.claim_id).status, ClaimStatus.SUBMITTED)

    def test_unrelated_person_cannot_approve(self):
        claim = self.submit()
        with self.assertRaises(AppError):
            self.service.approve_claim(
                claim.claim_id, "E060", None, None, TODAY)

    def test_claimant_cannot_approve_their_own_claim(self):
        claim = self.submit(employee_id="E050")  # goes to E010
        with self.assertRaises(AppError):
            self.service.approve_claim(
                claim.claim_id, "E050", None, None, TODAY)

    def test_active_delegate_can_approve(self):
        self.delegations.add(
            Delegation("E050", "E060", date(2026, 12, 20), date(2026, 12, 31)))
        claim = self.submit()
        result = self.service.approve_claim(
            claim.claim_id, "E060", None, None, TODAY)
        self.assertEqual(result.status, ClaimStatus.MANAGER_APPROVED)

    def test_cannot_approve_twice(self):
        claim = self.submit()
        self.approve(claim)
        with self.assertRaises(AppError):
            self.approve(claim)

    def test_pending_list_shows_only_submitted_claims_for_that_approver(self):
        first = self.submit()
        self.submit(receipt_number="INV-2", amount=900)
        self.approve(first)
        pending = self.service.pending_for_approver("E050", TODAY)
        self.assertEqual([c.claim_id for c in pending], ["C2002"])
        self.assertEqual(self.service.pending_for_approver("E060", TODAY), [])


class RejectionTest(ClaimFlowBase):
    def test_reject_needs_a_reason(self):
        claim = self.submit()
        with self.assertRaises(AppError):
            self.service.reject_claim(claim.claim_id, "E050", " ", TODAY)

    def test_approver_can_reject_a_submitted_claim(self):
        claim = self.submit()
        result = self.service.reject_claim(
            claim.claim_id, "E050", "Not allowed", TODAY)
        self.assertEqual(result.status, ClaimStatus.REJECTED)
        self.assertEqual(result.decision_comment, "Not allowed")

    def test_finance_can_reject_a_manager_approved_claim(self):
        claim = self.submit()
        self.approve(claim)
        result = self.service.reject_claim(
            claim.claim_id, "F010", "Bad receipt", TODAY)
        self.assertEqual(result.status, ClaimStatus.REJECTED)

    def test_manager_cannot_reject_after_approving(self):
        claim = self.submit()
        self.approve(claim)
        with self.assertRaises(AppError):
            self.service.reject_claim(
                claim.claim_id, "E050", "Changed my mind", TODAY)

    def test_unrelated_person_cannot_reject(self):
        claim = self.submit()
        with self.assertRaises(AppError):
            self.service.reject_claim(claim.claim_id, "E060", "No", TODAY)


class VerificationTest(ClaimFlowBase):
    def test_finance_verifies_an_approved_claim(self):
        claim = self.submit()
        self.approve(claim)
        result = self.service.verify_claim(claim.claim_id, "F010", TODAY)
        self.assertEqual(result.status, ClaimStatus.VERIFIED)
        self.assertEqual(result.verified_by, "F010")

    def test_non_finance_cannot_verify(self):
        claim = self.submit()
        self.approve(claim)
        with self.assertRaises(AppError):
            self.service.verify_claim(claim.claim_id, "E050", TODAY)

    def test_unapproved_claim_cannot_be_verified(self):
        claim = self.submit()
        with self.assertRaises(AppError):
            self.service.verify_claim(claim.claim_id, "F010", TODAY)

    def test_finance_cannot_verify_their_own_claim(self):
        self.employees.get("F010").manager_id = "E050"
        claim = self.submit(employee_id="F010")
        self.approve(claim)
        with self.assertRaises(AppError):
            self.service.verify_claim(claim.claim_id, "F010", TODAY)

    def test_waiting_lists(self):
        claim = self.submit()
        self.approve(claim)
        self.assertEqual(len(self.service.awaiting_verification()), 1)
        self.service.verify_claim(claim.claim_id, "F010", TODAY)
        self.assertEqual(self.service.awaiting_verification(), [])
        self.assertEqual(len(self.service.awaiting_payment()), 1)


class PaymentTest(ClaimFlowBase):
    def test_verified_claim_is_paid_and_the_payout_is_recorded(self):
        claim = self.verified()
        result = self.service.mark_paid(
            claim.claim_id, "F010", "PAY-55120", TODAY)
        self.assertEqual(result.status, ClaimStatus.PAID)
        self.assertEqual(result.payment_reference, "PAY-55120")
        self.assertEqual(result.paid_on, TODAY)
        self.assertEqual(self.payout.payments, [("E101", 1000, "PAY-55120")])

    def test_the_approved_amount_is_what_gets_paid(self):
        claim = self.submit(
            category=ClaimCategory.AI_SUBSCRIPTION, amount=1800,
            vendor="AssistantCo", receipt_number="INV-88231")
        self.approve(claim, 1500, "Limit")
        self.service.verify_claim(claim.claim_id, "F010", TODAY)
        self.service.mark_paid(claim.claim_id, "F010", "PAY-1", TODAY)
        self.assertEqual(self.payout.payments[0][1], 1500)

    def test_unverified_claim_cannot_be_paid(self):
        claim = self.submit()
        self.approve(claim)
        with self.assertRaises(AppError) as error:
            self.service.mark_paid(claim.claim_id, "F010", "PAY-1", TODAY)
        self.assertIn("not verified", str(error.exception))
        self.assertEqual(self.payout.payments, [])

    def test_non_finance_cannot_pay(self):
        claim = self.verified()
        with self.assertRaises(AppError):
            self.service.mark_paid(claim.claim_id, "E050", "PAY-1", TODAY)

    def test_payment_reference_is_required(self):
        claim = self.verified()
        with self.assertRaises(AppError):
            self.service.mark_paid(claim.claim_id, "F010", "  ", TODAY)

    def test_cannot_pay_twice(self):
        claim = self.verified()
        self.service.mark_paid(claim.claim_id, "F010", "PAY-1", TODAY)
        with self.assertRaises(AppError):
            self.service.mark_paid(claim.claim_id, "F010", "PAY-2", TODAY)
        self.assertEqual(len(self.payout.payments), 1)

    def test_hardware_needs_a_registered_asset(self):
        claim = self.verified(category=ClaimCategory.HARDWARE, amount=20000)
        with self.assertRaises(AppError):
            self.service.mark_paid(claim.claim_id, "F010", "PAY-1", TODAY)
        with self.assertRaises(AppError):
            self.service.mark_paid(
                claim.claim_id, "F010", "PAY-1", TODAY, "SN-9")
        self.assertEqual(
            self.service.get_claim(claim.claim_id).status, ClaimStatus.VERIFIED)
        self.assertEqual(self.payout.payments, [])

    def test_hardware_is_paid_with_a_registered_serial(self):
        claim = self.verified(category=ClaimCategory.HARDWARE, amount=20000)
        result = self.service.mark_paid(
            claim.claim_id, "F010", "PAY-1", TODAY, "SN-1")
        self.assertEqual(result.registered_serial, "SN-1")

    def test_one_asset_cannot_back_two_claims(self):
        first = self.verified(category=ClaimCategory.HARDWARE, amount=20000)
        self.service.mark_paid(first.claim_id, "F010", "PAY-1", TODAY, "SN-1")
        second = self.verified(
            employee_id="E102", category=ClaimCategory.HARDWARE, amount=21000,
            receipt_number="INV-2", vendor="Other")
        with self.assertRaises(AppError):
            self.service.mark_paid(
                second.claim_id, "F010", "PAY-2", TODAY, "SN-1")

    def test_non_hardware_claims_need_no_serial(self):
        claim = self.verified()
        result = self.service.mark_paid(claim.claim_id, "F010", "PAY-1", TODAY)
        self.assertIsNone(result.registered_serial)

    def test_monthly_totals_count_paid_claims_only(self):
        paid = self.verified()
        self.service.mark_paid(paid.claim_id, "F010", "PAY-1", TODAY)
        self.verified(employee_id="E102",
                      receipt_number="INV-2", vendor="Other")
        self.assertEqual(self.service.monthly_totals(), {"2026-12": 1000})
        self.assertEqual(self.service.monthly_totals("E102"), {})


class ResubmissionTest(ClaimFlowBase):
    def reject(self, claim):
        self.service.reject_claim(
            claim.claim_id, "E050", "Fix the receipt", TODAY)

    def resubmit(self, claim_id="C2001", employee_id="E101", **changes):
        values = dict(
            title="Headset", category=ClaimCategory.PERIPHERALS, amount=1000,
            purchase_date=PURCHASE, vendor="ShopCo", receipt_number="INV-1",
            today=TODAY,
        )
        values.update(changes)
        return self.service.resubmit_claim(claim_id, employee_id, **values)

    def test_rejected_claim_can_be_resubmitted_once(self):
        claim = self.submit()
        self.reject(claim)
        result = self.resubmit(receipt_number="INV-1-CORRECTED")
        self.assertEqual(result.claim.resubmission_of, "C2001")
        self.assertEqual(result.claim.status, ClaimStatus.SUBMITTED)
        with self.assertRaises(AppError):
            self.resubmit(receipt_number="INV-3")

    def test_only_rejected_claims_can_be_resubmitted(self):
        self.submit()
        with self.assertRaises(AppError):
            self.resubmit()

    def test_only_the_owner_can_resubmit(self):
        claim = self.submit()
        self.reject(claim)
        with self.assertRaises(AppError):
            self.resubmit(employee_id="E102")

    def test_a_resubmission_that_is_rejected_again_is_final(self):
        claim = self.submit()
        self.reject(claim)
        second = self.resubmit().claim
        self.service.reject_claim(
            second.claim_id, "E050", "Still wrong", TODAY)
        with self.assertRaises(AppError):
            self.resubmit(claim_id=second.claim_id)


if __name__ == "__main__":
    unittest.main()
