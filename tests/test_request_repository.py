import unittest
from datetime import date

from exceptions import AppError
from models.request import Request, RequestStatus, RequestType
from repositories.request_repository import InMemoryRequestRepository


def make_request(request_id: str = "R1001") -> Request:
    return Request(
        request_id=request_id,
        employee_id="E101",
        request_type=RequestType.LICENSE,
        item="IDE Pro",
        reason="Needed for the new backend project",
        created_on=date(2026, 12, 23),
    )


class InMemoryRequestRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.repository = InMemoryRequestRepository()

    def test_added_request_can_be_fetched(self):
        self.repository.add(make_request())
        self.assertEqual(self.repository.get("R1001").item, "IDE Pro")

    def test_unknown_request_returns_none(self):
        self.assertIsNone(self.repository.get("R9999"))

    def test_first_id_is_r1001(self):
        self.assertEqual(self.repository.next_id(), "R1001")

    def test_next_id_follows_the_highest_existing(self):
        self.repository.add(make_request("R1001"))
        self.repository.add(make_request("R1005"))
        self.assertEqual(self.repository.next_id(), "R1006")

    def test_update_saves_the_change(self):
        request = make_request()
        self.repository.add(request)
        request.change_status(RequestStatus.APPROVED)
        self.repository.update(request)
        self.assertEqual(
            self.repository.get("R1001").status, RequestStatus.APPROVED
        )

    def test_update_of_unknown_request_is_refused(self):
        with self.assertRaises(AppError):
            self.repository.update(make_request("R4040"))

    def test_list_all_returns_every_request(self):
        self.repository.add(make_request("R1001"))
        self.repository.add(make_request("R1002"))
        self.assertEqual(len(self.repository.list_all()), 2)

    def test_duplicate_id_is_refused(self):
        self.repository.add(make_request("R1001"))
        with self.assertRaises(AppError):
            self.repository.add(make_request("R1001"))


if __name__ == "__main__":
    unittest.main()
