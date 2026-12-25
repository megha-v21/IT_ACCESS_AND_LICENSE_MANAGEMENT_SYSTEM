import tempfile
import unittest
from datetime import date
from pathlib import Path

from exceptions import AppError
from models.assignment import Assignment, ReturnCondition
from models.asset import Asset, AssetStatus, AssetType
from models.employee import Employee, Role
from models.license import License
from repositories.json_asset_repository import JsonAssetRepository
from repositories.json_assignment_repository import JsonAssignmentRepository
from repositories.json_employee_repository import JsonEmployeeRepository
from repositories.json_license_repository import JsonLicenseRepository


class JsonRepositoryTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_employee_survives_reload(self):
        path = self.dir / "employees.json"
        JsonEmployeeRepository(path).add(
            Employee("E1", "Asha", "IT", Role.ADMIN, "hash"))
        loaded = JsonEmployeeRepository(path).get("E1")
        self.assertEqual(loaded.name, "Asha")
        self.assertEqual(loaded.role, Role.ADMIN)

    def test_asset_update_is_saved(self):
        path = self.dir / "assets.json"
        repo = JsonAssetRepository(path)
        asset = Asset("SN1", AssetType.LAPTOP, "Dell",
                      date(2025, 3, 1), date(2027, 3, 1))
        repo.add(asset)
        asset.status = AssetStatus.IN_REPAIR
        repo.update(asset)
        self.assertEqual(JsonAssetRepository(path).get(
            "SN1").status, AssetStatus.IN_REPAIR)

    def test_assignment_return_is_saved(self):
        path = self.dir / "assignments.json"
        repo = JsonAssignmentRepository(path)
        assignment = Assignment("SN1", "E1", date(2026, 12, 1))
        repo.add(assignment)
        assignment.returned_date = date(2026, 12, 5)
        assignment.return_condition = ReturnCondition.DAMAGED
        repo.update(assignment)
        loaded = JsonAssignmentRepository(path).list_all()[0]
        self.assertFalse(loaded.is_active)
        self.assertEqual(loaded.return_condition, ReturnCondition.DAMAGED)

    def test_license_holders_are_saved(self):
        path = self.dir / "licenses.json"
        repo = JsonLicenseRepository(path)
        lic = License("L1", "IDE Pro", 2, date(2027, 1, 1), 20000)
        repo.add(lic)
        lic.holders.append("E1")
        repo.update(lic)
        self.assertEqual(JsonLicenseRepository(path).get("L1").holders, ["E1"])

    def test_corrupted_file_raises_app_error(self):
        path = self.dir / "employees.json"
        path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(AppError):
            JsonEmployeeRepository(path)


if __name__ == "__main__":
    unittest.main()
