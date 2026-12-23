import tempfile
import unittest
from datetime import date
from pathlib import Path

from exceptions import AppError
from models.request import Request, RequestStatus, RequestType
from repositories.json_request_repository import JsonRequestRepository
from repositories.json_store import JsonFileStore


def make_request(request_id: str = "R1001") -> Request:
    return Request(
        request_id=request_id,
        employee_id="E101",
        request_type=RequestType.ASSET,
        item="LAPTOP",
        reason="Current one is damaged",
        created_on=date(2026, 12, 23),
        project_id="P-ALPHA",
        needed_by=date(2026, 12, 30),
        approver_id="E050",
        is_replacement=True,
    )


class JsonRequestRepositoryTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "requests.json"

    def new_repository(self) -> JsonRequestRepository:
        # a new object on the same file, like restarting the program
        return JsonRequestRepository(JsonFileStore(self.path))

    def test_request_survives_reload_with_all_fields(self):
        original = make_request()
        self.new_repository().add(original)
        loaded = self.new_repository().get("R1001")
        self.assertEqual(loaded, original)

    def test_optional_fields_stay_empty_after_reload(self):
        request = make_request()
        request.project_id = None
        request.needed_by = None
        self.new_repository().add(request)
        loaded = self.new_repository().get("R1001")
        self.assertIsNone(loaded.project_id)
        self.assertIsNone(loaded.needed_by)

    def test_update_is_saved(self):
        repository = self.new_repository()
        request = make_request()
        repository.add(request)
        request.change_status(RequestStatus.APPROVED)
        repository.update(request)
        self.assertEqual(
            self.new_repository().get("R1001").status, RequestStatus.APPROVED
        )

    def test_next_id_continues_after_reload(self):
        self.new_repository().add(make_request("R1001"))
        self.new_repository().add(make_request("R1002"))
        self.assertEqual(self.new_repository().next_id(), "R1003")

    def test_duplicate_id_is_refused(self):
        repository = self.new_repository()
        repository.add(make_request())
        with self.assertRaises(AppError):
            repository.add(make_request())


if __name__ == "__main__":
    unittest.main()
