import unittest
from datetime import date

from exceptions import AppError
from models.request import (
    Request,
    RequestStatus,
    RequestType,
    can_move_to,
)

FINAL_STATUSES = (
    RequestStatus.REJECTED,
    RequestStatus.CANCELLED,
    RequestStatus.FULFILLED,
    RequestStatus.EXPIRED,
)


def make_request() -> Request:
    return Request(
        request_id="R1001",
        employee_id="E101",
        request_type=RequestType.LICENSE,
        item="IDE Pro",
        reason="Needed for the new backend project",
        created_on=date(2026, 12, 22),
    )


class RequestTransitionTest(unittest.TestCase):
    def test_new_request_starts_pending(self):
        self.assertEqual(make_request().status, RequestStatus.PENDING_APPROVAL)

    def test_pending_can_be_approved_rejected_or_cancelled(self):
        for target in (
            RequestStatus.APPROVED,
            RequestStatus.REJECTED,
            RequestStatus.CANCELLED,
        ):
            with self.subTest(target=target):
                self.assertTrue(
                    can_move_to(RequestStatus.PENDING_APPROVAL, target)
                )

    def test_pending_cannot_jump_to_fulfilled(self):
        self.assertFalse(
            can_move_to(RequestStatus.PENDING_APPROVAL,
                        RequestStatus.FULFILLED)
        )

    def test_approved_can_be_fulfilled_or_expire(self):
        self.assertTrue(can_move_to(
            RequestStatus.APPROVED, RequestStatus.FULFILLED))
        self.assertTrue(can_move_to(
            RequestStatus.APPROVED, RequestStatus.EXPIRED))

    def test_approved_cannot_be_rejected(self):
        self.assertFalse(can_move_to(
            RequestStatus.APPROVED, RequestStatus.REJECTED))

    def test_final_statuses_allow_no_moves(self):
        for final in FINAL_STATUSES:
            for target in RequestStatus:
                with self.subTest(final=final, target=target):
                    self.assertFalse(can_move_to(final, target))

    def test_change_status_updates_the_request(self):
        request = make_request()
        request.change_status(RequestStatus.APPROVED)
        self.assertEqual(request.status, RequestStatus.APPROVED)

    def test_invalid_change_is_refused_and_status_is_kept(self):
        request = make_request()
        with self.assertRaises(AppError):
            request.change_status(RequestStatus.FULFILLED)
        self.assertEqual(request.status, RequestStatus.PENDING_APPROVAL)


if __name__ == "__main__":
    unittest.main()
