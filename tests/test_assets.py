import unittest
from datetime import date

from exceptions import AppError
from models.assets import AssetStatus, AssetType
from models.assignment import ReturnCondition
from models.employee import Role
from repositories.asset_repository import InMemoryAssetRepository
from repositories.assignment_repository import InMemoryAssignmentRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from services.asset_service import AssetService
from services.assignment_service import AssignmentService
from services.employee_service import EmployeeService

DAY = date(2026, 12, 10)


class AssetRulesTest(unittest.TestCase):
    def setUp(self):
        employees = InMemoryEmployeeRepository()
        EmployeeService(employees).add_employee(
            "E1", "Ravi", "IT", Role.EMPLOYEE, "pw")
        self.assets = AssetService(InMemoryAssetRepository())
        self.assignments = AssignmentService(
            InMemoryAssignmentRepository(), self.assets, employees
        )
        for serial in ("SN1", "SN2"):
            self.assets.add_asset(
                serial, AssetType.LAPTOP, "Dell", date(
                    2025, 3, 1), date(2027, 3, 1)
            )

    def test_duplicate_serial_is_rejected(self):
        with self.assertRaises(AppError):
            self.assets.add_asset(
                "SN1", AssetType.LAPTOP, "Dell", date(
                    2025, 3, 1), date(2027, 3, 1)
            )

    def test_assign_marks_asset_assigned(self):
        self.assignments.assign_asset("SN1", "E1", DAY)
        self.assertEqual(self.assets.get_asset(
            "SN1").status, AssetStatus.ASSIGNED)

    def test_second_asset_of_same_type_is_refused(self):
        self.assignments.assign_asset("SN1", "E1", DAY)
        with self.assertRaises(AppError):
            self.assignments.assign_asset("SN2", "E1", DAY)

    def test_good_return_makes_asset_available(self):
        self.assignments.assign_asset("SN1", "E1", DAY)
        self.assignments.return_asset("SN1", ReturnCondition.GOOD, DAY)
        self.assertEqual(self.assets.get_asset(
            "SN1").status, AssetStatus.AVAILABLE)

    def test_damaged_return_goes_to_repair(self):
        self.assignments.assign_asset("SN1", "E1", DAY)
        self.assignments.return_asset("SN1", ReturnCondition.DAMAGED, DAY)
        self.assertEqual(self.assets.get_asset(
            "SN1").status, AssetStatus.IN_REPAIR)

    def test_assigned_asset_cannot_be_sent_to_repair_directly(self):
        self.assignments.assign_asset("SN1", "E1", DAY)
        with self.assertRaises(AppError):
            self.assets.send_for_repair("SN1")

    def test_retired_asset_is_final(self):
        self.assets.retire("SN1")
        with self.assertRaises(AppError):
            self.assets.mark_repair_complete("SN1")
        with self.assertRaises(AppError):
            self.assignments.assign_asset("SN1", "E1", DAY)

    def test_replace_swaps_assets(self):
        self.assignments.assign_asset("SN1", "E1", DAY)
        self.assignments.replace_asset("SN1", "SN2", ReturnCondition.GOOD, DAY)
        self.assertEqual(self.assets.get_asset(
            "SN2").status, AssetStatus.ASSIGNED)
        self.assertEqual(len(self.assignments.get_history("SN1")), 1)


if __name__ == "__main__":
    unittest.main()
