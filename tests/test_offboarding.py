import unittest
from datetime import date

from exceptions import AppError
from models.alert import Alert
from models.asset import AssetStatus, AssetType
from models.assignment import ReturnCondition
from models.employee import EmployeeStatus, Role
from repositories.asset_repository import InMemoryAssetRepository
from repositories.assignment_repository import InMemoryAssignmentRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.license_repository import InMemoryLicenseRepository
from services.asset_service import AssetService
from services.assignment_service import AssignmentService
from services.employee_service import EmployeeService
from services.holdings_service import HoldingsService
from services.license_service import LicenseService
from services.notification_service import INotificationService
from services.offboarding_service import OffboardingService
from services.report_service import ReportService
from services.seat_allocator import SeatAllocator
from services.seat_policy import StrictSeatPolicy

DAY = date(2026, 12, 10)


class SilentNotifier(INotificationService):
    def send(self, alert: Alert) -> None:
        pass


class OffboardingAndReportsTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        self.employee_service = EmployeeService(self.employees)
        self.employee_service.add_employee(
            "E1", "Ravi", "IT", Role.EMPLOYEE, "pw")
        self.employee_service.add_employee(
            "E2", "Meena", "IT", Role.MANAGER, "pw")
        self.assets = AssetService(InMemoryAssetRepository())
        self.assignments = AssignmentService(
            InMemoryAssignmentRepository(), self.assets, self.employees
        )
        self.licenses = LicenseService(InMemoryLicenseRepository())
        allocator = SeatAllocator(
            self.licenses, self.employees, StrictSeatPolicy(), SilentNotifier()
        )
        self.offboarding = OffboardingService(
            self.employees, self.assets, self.assignments, self.licenses, allocator
        )
        self.holdings = HoldingsService(
            self.employees, self.assignments, self.licenses)
        self.reports = ReportService(
            self.assets, self.licenses, self.assignments, self.employees
        )

        self.assets.add_asset("SN1", AssetType.LAPTOP,
                              "Dell", date(2025, 3, 1), date(2027, 3, 1))
        self.assets.add_asset("SN2", AssetType.MONITOR,
                              "LG", date(2025, 3, 1), date(2027, 3, 1))
        self.licenses.add_license("L1", "IDE Pro", 2, date(2027, 1, 1), 20000)
        self.assignments.assign_asset("SN1", "E1", DAY)
        allocator.allocate("L1", "E1", DAY)

    def status_of(self, employee_id):
        return self.employees.get(employee_id).status

    def test_holdings_lists_assets_and_licenses(self):
        holdings = self.holdings.get_holdings("E1")
        self.assertEqual(holdings.assets, ["SN1"])
        self.assertEqual(holdings.licenses, ["IDE Pro"])

    def test_start_builds_checklist_and_marks_offboarding(self):
        checklist = self.offboarding.start_offboarding("E1")
        self.assertEqual(len(checklist.items), 2)
        self.assertEqual(self.status_of("E1"), EmployeeStatus.OFFBOARDING)

    def test_cannot_finish_while_assets_are_held(self):
        self.offboarding.start_offboarding("E1")
        with self.assertRaises(AppError):
            self.offboarding.finish_offboarding("E1")

    def test_cannot_finish_without_starting(self):
        with self.assertRaises(AppError):
            self.offboarding.finish_offboarding("E1")

    def test_finish_releases_seats_and_marks_exited(self):
        self.offboarding.start_offboarding("E1")
        self.offboarding.record_return("E1", "SN1", ReturnCondition.GOOD, DAY)
        summary = self.offboarding.finish_offboarding("E1")
        self.assertEqual(summary.released_licenses, ["IDE Pro"])
        self.assertEqual(self.status_of("E1"), EmployeeStatus.EXITED)
        self.assertEqual(self.licenses.get_license("L1").seats_used, 0)

    def test_damaged_return_sends_asset_to_repair(self):
        self.offboarding.start_offboarding("E1")
        self.offboarding.record_return(
            "E1", "SN1", ReturnCondition.DAMAGED, DAY)
        self.assertEqual(self.assets.get_asset(
            "SN1").status, AssetStatus.IN_REPAIR)

    def test_employee_in_offboarding_cannot_receive_assets(self):
        self.offboarding.start_offboarding("E1")
        with self.assertRaises(AppError):
            self.assignments.assign_asset("SN2", "E1", DAY)

    def test_employee_cannot_be_their_own_manager(self):
        with self.assertRaises(AppError):
            self.employee_service.set_reporting_line("E1", "E1", None)

    def test_reporting_line_is_saved(self):
        self.employee_service.set_reporting_line("E1", "E2", "P-ALPHA")
        employee = self.employees.get("E1")
        self.assertEqual(employee.manager_id, "E2")
        self.assertEqual(employee.project_id, "P-ALPHA")

    def test_assets_per_department_counts_assigned_assets(self):
        self.assertEqual(self.reports.assets_per_department(), {"IT": 1})

    def test_inventory_report_groups_by_status_and_type(self):
        self.assertEqual(
            self.reports.inventory_report(),
            {"ASSIGNED": {"LAPTOP": 1}, "AVAILABLE": {"MONITOR": 1}},
        )

    def test_cost_report_counts_unused_seats(self):
        report = self.reports.cost_report()
        self.assertEqual(report.total_spend, 20000)
        self.assertEqual(report.unused_seat_cost, 10000)


if __name__ == "__main__":
    unittest.main()
