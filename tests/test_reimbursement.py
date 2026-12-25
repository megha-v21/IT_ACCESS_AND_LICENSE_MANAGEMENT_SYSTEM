import tempfile
import unittest
from datetime import date
from pathlib import Path

from exceptions import AppError
from models.claim import (
    Claim, ClaimCategory, ClaimStatus, can_move_to,
)
from models.employee import Employee, EmployeeStatus, Role
from repositories.claim_repository import InMemoryClaimRepository
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.json_claim_repository import JsonClaimRepository
from repositories.project_repository import InMemoryProjectRepository
from services.approver_service import ApproverService
from services.reimbursement_service import ReimbursementService

TODAY = date(2026, 12, 25)
PURCHASE = date(2026, 12, 5)


def make_employee(employee_id, manager_id=None) -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}",
        department="IT", role=Role.EMPLOYEE, password_hash="unused",
        manager_id=manager_id,
    )


class ClaimModelTest(unittest.TestCase):
    def test_new_claim_follows_the_documented_path(self):
        self.assertTrue(can_move_to(ClaimStatus.SUBMITTED,
                        ClaimStatus.MANAGER_APPROVED))
        self.assertTrue(can_move_to(
            ClaimStatus.MANAGER_APPROVED, ClaimStatus.VERIFIED))
        self.assertTrue(can_move_to(ClaimStatus.VERIFIED, ClaimStatus.PAID))

    def test_steps_cannot_be_skipped(self):
        self.assertFalse(can_move_to(
            ClaimStatus.SUBMITTED, ClaimStatus.VERIFIED))
        self.assertFalse(can_move_to(ClaimStatus.SUBMITTED, ClaimStatus.PAID))
        self.assertFalse(can_move_to(
            ClaimStatus.MANAGER_APPROVED, ClaimStatus.PAID))

    def test_final_statuses_allow_no_moves(self):
        for final in (ClaimStatus.PAID, ClaimStatus.REJECTED, ClaimStatus.CANCELLED):
            for target in ClaimStatus:
                with self.subTest(final=final, target=target):
                    self.assertFalse(can_move_to(final, target))


class ClaimServiceTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        for employee in (
            make_employee("E010"),
            make_employee("E050", "E010"),
            make_employee("E101", "E050"),
            make_employee("E102", "E050"),
        ):
            self.employees.add(employee)
        approvers = ApproverService(
            self.employees, InMemoryProjectRepository(),
            InMemoryDelegationRepository(),
        )
        self.claims = InMemoryClaimRepository()
        self.service = ReimbursementService(
            self.claims, self.employees, approvers)

    def submit(self, **changes):
        values = dict(
            employee_id="E101", title="Headset", category=ClaimCategory.PERIPHERALS,
            amount=1000, purchase_date=PURCHASE, vendor="ShopCo",
            receipt_number="INV-1", today=TODAY,
        )
        values.update(changes)
        return self.service.submit_claim(**values)

    def test_submit_creates_a_submitted_claim_for_the_manager(self):
        result = self.submit()
        self.assertEqual(result.claim.claim_id, "C2001")
        self.assertEqual(result.claim.status, ClaimStatus.SUBMITTED)
        self.assertEqual(result.claim.approver_id, "E050")
        self.assertEqual(result.warnings, [])

    def test_ids_continue_in_sequence(self):
        self.submit()
        second = self.submit(receipt_number="INV-2", amount=900)
        self.assertEqual(second.claim.claim_id, "C2002")

    def test_unknown_employee_is_refused(self):
        with self.assertRaises(AppError):
            self.submit(employee_id="E999")

    def test_exited_employee_is_refused_but_offboarding_is_allowed(self):
        self.employees.get("E102").status = EmployeeStatus.OFFBOARDING
        self.submit(employee_id="E102", receipt_number="INV-9")
        self.employees.get("E101").status = EmployeeStatus.EXITED
        with self.assertRaises(AppError):
            self.submit()

    def test_blank_fields_and_bad_amounts_are_refused(self):
        for changes in (
            {"title": "  "}, {"vendor": ""}, {"receipt_number": " "},
            {"amount": 0}, {"amount": -5},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(AppError):
                    self.submit(**changes)

    def test_claim_window_is_thirty_days(self):
        self.submit(purchase_date=date(2026, 11, 25))  # exactly 30 days
        with self.assertRaises(AppError):
            self.submit(purchase_date=date(2026, 11, 24),
                        receipt_number="INV-2")

    def test_future_purchase_is_refused(self):
        with self.assertRaises(AppError):
            self.submit(purchase_date=date(2026, 12, 30))

    def test_duplicate_receipt_is_refused_ignoring_case(self):
        self.submit(receipt_number="INV-88231")
        with self.assertRaises(AppError) as error:
            self.submit(receipt_number="inv-88231", amount=500, vendor="Other")
        self.assertIn("C2001", str(error.exception))

    def test_same_vendor_amount_and_date_is_refused(self):
        self.submit()
        with self.assertRaises(AppError):
            self.submit(receipt_number="INV-2")

    def test_receipt_of_a_rejected_or_cancelled_claim_can_be_reused(self):
        first = self.submit().claim
        first.change_status(ClaimStatus.REJECTED)
        self.claims.update(first)
        self.submit()  # same receipt, vendor, amount, date
        self.assertEqual(len(self.claims.list_all()), 2)

    def test_claim_over_the_remaining_limit_is_allowed_with_a_warning(self):
        result = self.submit(
            category=ClaimCategory.AI_SUBSCRIPTION, amount=1800,
            vendor="AssistantCo", receipt_number="INV-88231",
        )
        self.assertEqual(result.claim.status, ClaimStatus.SUBMITTED)
        self.assertEqual(len(result.warnings), 1)
        self.assertIn("1500", result.warnings[0])

    def test_claim_is_refused_once_the_monthly_limit_is_used_up(self):
        self.submit(category=ClaimCategory.AI_SUBSCRIPTION, amount=1500)
        with self.assertRaises(AppError):
            self.submit(
                category=ClaimCategory.AI_SUBSCRIPTION, amount=100,
                receipt_number="INV-2", vendor="Other",
            )

    def test_limit_is_per_category_per_employee_and_per_month(self):
        self.submit(category=ClaimCategory.AI_SUBSCRIPTION, amount=1500)
        self.submit(  # other category
            category=ClaimCategory.SOFTWARE, amount=1500,
            receipt_number="INV-2", vendor="A",
        )
        self.submit(  # other employee
            employee_id="E102", category=ClaimCategory.AI_SUBSCRIPTION,
            amount=1500, receipt_number="INV-3", vendor="B",
        )
        self.submit(  # other month, still inside the window
            category=ClaimCategory.AI_SUBSCRIPTION, amount=1500,
            purchase_date=date(2026, 11, 28), receipt_number="INV-4", vendor="C",
        )
        self.assertEqual(len(self.claims.list_all()), 4)

    def test_refused_claim_stores_nothing(self):
        with self.assertRaises(AppError):
            self.submit(purchase_date=date(2026, 1, 1))
        self.assertEqual(self.claims.list_all(), [])

    def test_owner_can_cancel_a_submitted_claim(self):
        claim = self.submit().claim
        result = self.service.cancel_claim("C2001", "E101", TODAY)
        self.assertEqual(result.status, ClaimStatus.CANCELLED)

    def test_other_person_cannot_cancel(self):
        self.submit()
        with self.assertRaises(AppError):
            self.service.cancel_claim("C2001", "E102", TODAY)

    def test_cannot_cancel_after_manager_approval(self):
        claim = self.submit().claim
        claim.change_status(ClaimStatus.MANAGER_APPROVED)
        self.claims.update(claim)
        with self.assertRaises(AppError):
            self.service.cancel_claim("C2001", "E101", TODAY)

    def test_claims_for_employee_lists_only_their_own(self):
        self.submit()
        self.assertEqual(len(self.service.claims_for_employee("E101")), 1)
        self.assertEqual(self.service.claims_for_employee("E102"), [])


class JsonClaimRepositoryTest(unittest.TestCase):
    def test_claim_survives_a_restart_with_every_field(self):
        claim = Claim(
            claim_id="C2001", employee_id="E101", title="Headset",
            category=ClaimCategory.PERIPHERALS, amount=1000,
            purchase_date=PURCHASE, vendor="ShopCo", receipt_number="INV-1",
            submitted_on=TODAY, approver_id="E050", approved_amount=900,
            decided_on=TODAY, verified_on=TODAY, resubmission_of="C1999",
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "claims.json"
            JsonClaimRepository(path).add(claim)
            self.assertEqual(JsonClaimRepository(path).get("C2001"), claim)

    def test_next_id_continues_after_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "claims.json"
            first = Claim(
                "C2001", "E101", "A", ClaimCategory.OTHERS, 10, PURCHASE,
                "V", "R1", TODAY,
            )
            JsonClaimRepository(path).add(first)
            self.assertEqual(JsonClaimRepository(path).next_id(), "C2002")


if __name__ == "__main__":
    unittest.main()
