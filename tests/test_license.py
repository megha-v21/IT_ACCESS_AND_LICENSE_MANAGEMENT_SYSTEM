import unittest
from datetime import date

from exceptions import AppError
from models.alert import Alert, AlertType
from models.assets import AssetType
from models.employee import Role
from repositories.asset_repository import InMemoryAssetRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.license_repository import InMemoryLicenseRepository
from services.alert_service import AlertService
from services.asset_service import AssetService
from services.employee_service import EmployeeService
from services.license_service import LicenseService
from services.notification_service import INotificationService
from services.seat_allocator import SeatAllocator
from services.seat_policy import StrictSeatPolicy, WarnOnlySeatPolicy

TODAY = date(2026, 12, 10)


class RecordingNotifier(INotificationService):
    def __init__(self) -> None:
        self.alerts: list[Alert] = []

    def send(self, alert: Alert) -> None:
        self.alerts.append(alert)


class SeatRulesTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        service = EmployeeService(self.employees)
        for number in (1, 2, 3):
            service.add_employee(
                f"E{number}", f"Emp{number}", "IT", Role.EMPLOYEE, "pw")
        self.licenses = LicenseService(InMemoryLicenseRepository())
        self.licenses.add_license(
            "L1", "IDE Pro", 2, date(2026, 12, 20), 20000)
        self.notifier = RecordingNotifier()

    def allocator(self, policy):
        return SeatAllocator(self.licenses, self.employees, policy, self.notifier)

    def test_strict_policy_refuses_extra_seat(self):
        allocator = self.allocator(StrictSeatPolicy())
        allocator.allocate("L1", "E1", TODAY)
        allocator.allocate("L1", "E2", TODAY)
        with self.assertRaises(AppError):
            allocator.allocate("L1", "E3", TODAY)

    def test_warn_only_policy_flags_over_allocation(self):
        allocator = self.allocator(WarnOnlySeatPolicy())
        allocator.allocate("L1", "E1", TODAY)
        allocator.allocate("L1", "E2", TODAY)
        result = allocator.allocate("L1", "E3", TODAY)
        self.assertTrue(result.over_allocated)
        self.assertEqual(result.seats_used, 3)
        self.assertEqual(
            self.notifier.alerts[-1].alert_type, AlertType.OVER_ALLOCATED)

    def test_employee_cannot_hold_two_seats(self):
        allocator = self.allocator(StrictSeatPolicy())
        allocator.allocate("L1", "E1", TODAY)
        with self.assertRaises(AppError):
            allocator.allocate("L1", "E1", TODAY)

    def test_expired_license_accepts_no_seats(self):
        allocator = self.allocator(StrictSeatPolicy())
        with self.assertRaises(AppError):
            allocator.allocate("L1", "E1", date(2026, 12, 21))

    def test_release_frees_a_seat(self):
        allocator = self.allocator(StrictSeatPolicy())
        allocator.allocate("L1", "E1", TODAY)
        result = allocator.release("L1", "E1")
        self.assertEqual(result.seats_used, 0)

    def test_renew_must_extend_expiry(self):
        with self.assertRaises(AppError):
            self.licenses.renew_license("L1", date(2026, 12, 1))


class AlertCheckTest(unittest.TestCase):
    def test_expiring_license_and_expired_warranty_are_reported(self):
        assets = AssetService(InMemoryAssetRepository())
        licenses = LicenseService(InMemoryLicenseRepository())
        assets.add_asset("SN098", AssetType.LAPTOP, "Dell",
                         date(2024, 1, 1), date(2026, 11, 28))
        licenses.add_license("L1", "IDE Pro", 2, date(2026, 12, 20), 20000)
        notifier = RecordingNotifier()

        alerts = AlertService(assets, licenses, notifier).run_checks(TODAY)

        types = {alert.alert_type for alert in alerts}
        self.assertIn(AlertType.LICENSE_EXPIRING, types)
        self.assertIn(AlertType.WARRANTY_EXPIRED, types)
        self.assertEqual(len(notifier.alerts), len(alerts))
        expiring = next(a for a in alerts if a.alert_type ==
                        AlertType.LICENSE_EXPIRING)
        self.assertEqual(expiring.days_left, 10)


if __name__ == "__main__":
    unittest.main()
