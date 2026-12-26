import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

from exceptions import AppError
from models.alert import Alert, AlertType
from models.asset import Asset, AssetStatus, AssetType
from models.employee import Employee, EmployeeStatus, Role
from models.license import License
from services.alert_service import AlertService
from services.audit_log import FileAuditLog, InMemoryAuditLog
from services.audited import Audited
from services.dashboard_service import DashboardService

NOW = datetime(2026, 12, 26, 10, 30, 45, 123)
TODAY = date(2026, 12, 26)


def fixed_clock():
    return NOW


class AuditLogTest(unittest.TestCase):
    def test_entries_use_the_system_actor_by_default(self):
        log = InMemoryAuditLog(fixed_clock)
        entry = log.record("Alert checks run", "2026-12-26")
        self.assertEqual(entry.actor, "SYSTEM")
        self.assertEqual(entry.timestamp, NOW.replace(microsecond=0))

    def test_entries_are_attributed_to_the_current_actor(self):
        log = InMemoryAuditLog(fixed_clock)
        log.set_actor("A001")
        self.assertEqual(log.record("Asset added", "SN1").actor, "A001")

    def test_acting_as_restores_the_system_actor(self):
        log = InMemoryAuditLog(fixed_clock)
        with log.acting_as("E1"):
            self.assertEqual(log.record("x").actor, "E1")
        self.assertEqual(log.record("y").actor, "SYSTEM")

    def test_recent_is_newest_first_and_limited(self):
        log = InMemoryAuditLog(fixed_clock)
        for name in ("a", "b", "c"):
            log.record(name)
        self.assertEqual([e.action for e in log.recent(2)], ["c", "b"])
        self.assertEqual(log.recent(0), [])
        self.assertEqual(len(log.all_entries()), 3)

    def test_file_log_survives_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.log"
            first = FileAuditLog(path, fixed_clock)
            first.set_actor("A001")
            first.record("Asset added", "SN1")
            first.record("Asset assigned", "SN1, E1")
            second = FileAuditLog(path, fixed_clock)
            self.assertEqual(second.all_entries(), first.all_entries())
            second.record("Later")
            self.assertEqual(len(FileAuditLog(path).all_entries()), 3)

    def test_damaged_lines_are_skipped(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.log"
            FileAuditLog(path, fixed_clock).record("Good")
            with path.open("a", encoding="utf-8") as file:
                file.write("not json\n\n")
            self.assertEqual(len(FileAuditLog(path).all_entries()), 1)


class FakeService:
    def add(self, employee_id, name, password):
        return SimpleNamespace(employee_id=employee_id)

    def make(self, name):
        return SimpleNamespace(claim_id="C1")

    def submit(self, employee_id):
        return SimpleNamespace(claim=SimpleNamespace(claim_id="C2"))

    def boom(self, value):
        raise AppError("refused")

    def run(self, today):
        return [1, 2]

    def pair(self, first, second, third):
        return None

    def plain(self, value):
        return value


class AuditedTest(unittest.TestCase):
    def setUp(self):
        self.log = InMemoryAuditLog(fixed_clock)
        self.service = Audited(FakeService(), self.log, {
            "add": "Added", "make": "Made", "submit": "Submitted", "boom": "Boom",
            "run": "Ran", "pair": ("Paired", 2),
        })

    def details(self):
        return [e.details for e in self.log.all_entries()]

    def test_only_the_first_argument_is_logged_so_passwords_stay_out(self):
        self.service.add("E1", "Alice", "secret")
        self.assertEqual(self.details(), ["E1"])
        self.assertNotIn("secret", str(self.log.all_entries()))

    def test_the_result_id_is_added(self):
        self.service.make("Bob")
        self.assertEqual(self.details(), ["Bob -> C1"])

    def test_a_wrapped_result_id_is_found(self):
        self.service.submit("E1")
        self.assertEqual(self.details(), ["E1 -> C2"])

    def test_list_results_are_counted(self):
        self.service.run(TODAY)
        self.assertEqual(self.details(), ["2026-12-26 -> 2 item(s)"])

    def test_argument_count_can_be_raised(self):
        self.service.pair("SN1", "E1", "ignored")
        self.assertEqual(self.details(), ["SN1, E1"])

    def test_failed_calls_are_not_logged(self):
        with self.assertRaises(AppError):
            self.service.boom(1)
        self.assertEqual(self.log.all_entries(), [])

    def test_unlisted_methods_pass_through_unlogged(self):
        self.assertEqual(self.service.plain(5), 5)
        self.assertEqual(self.log.all_entries(), [])

    def test_missing_methods_still_raise_attribute_error(self):
        with self.assertRaises(AttributeError):
            self.service.missing()


class FakeNotifier:
    def __init__(self):
        self.sent = []

    def send(self, alert):
        self.sent.append(alert)


class AlertServiceActiveAlertsTest(unittest.TestCase):
    def setUp(self):
        asset = Asset("SN1", AssetType.LAPTOP, "Model X", date(2025, 1, 1),
                      TODAY.replace(day=30))
        lic = License("LIC1", "Office", 2, date(
            2030, 1, 1), 1000, ["E1", "E2", "E3"])
        self.notifier = FakeNotifier()
        self.service = AlertService(
            SimpleNamespace(list_assets=lambda: [asset]),
            SimpleNamespace(list_licenses=lambda: [lic]),
            self.notifier,
        )

    def test_active_alerts_does_not_send_anything(self):
        types = {a.alert_type for a in self.service.active_alerts(TODAY)}
        self.assertIn(AlertType.WARRANTY_EXPIRING, types)
        self.assertIn(AlertType.OVER_ALLOCATED, types)
        self.assertEqual(self.notifier.sent, [])

    def test_run_checks_sends_the_same_alerts(self):
        alerts = self.service.run_checks(TODAY)
        self.assertEqual(self.notifier.sent, alerts)
        self.assertTrue(alerts)


def person(employee_id, status=EmployeeStatus.ACTIVE):
    employee = Employee(
        employee_id=employee_id, name=f"Person {employee_id}", department="IT",
        role=Role.EMPLOYEE, password_hash="unused", manager_id=None)
    employee.status = status
    return employee


class DashboardTest(unittest.TestCase):
    def test_dashboard_collects_the_five_sections(self):
        assets = [
            Asset("A1", AssetType.LAPTOP, "M", date(
                2025, 1, 1), date(2030, 1, 1)),
            Asset("A2", AssetType.MOUSE, "M", date(2025, 1, 1), date(2030, 1, 1),
                  AssetStatus.IN_REPAIR),
            Asset("A3", AssetType.MOUSE, "M", date(2025, 1, 1), date(2030, 1, 1),
                  AssetStatus.IN_REPAIR),
        ]
        lic = License("LIC1", "Office", 10, date(
            2030, 1, 1), 1000, ["E1", "E2"])
        alert = Alert(AlertType.OVER_ALLOCATED, "Office",
                      "Office is over-allocated")
        audit = InMemoryAuditLog(fixed_clock)
        for name in ("one", "two", "three"):
            audit.record(name)
        service = DashboardService(
            SimpleNamespace(list_assets=lambda: assets),
            SimpleNamespace(list_licenses=lambda: [lic]),
            SimpleNamespace(active_alerts=lambda today: [alert]),
            SimpleNamespace(list_all=lambda: [
                person("E2"), person("E1", EmployeeStatus.OFFBOARDING)]),
            audit,
        )
        dashboard = service.build(TODAY, recent=2)

        self.assertEqual(dashboard.assets_by_status[AssetStatus.AVAILABLE], 1)
        self.assertEqual(dashboard.assets_by_status[AssetStatus.IN_REPAIR], 2)
        self.assertEqual(dashboard.assets_by_status[AssetStatus.RETIRED], 0)
        self.assertEqual(dashboard.license_lines, ["Office: 2/10 seats (20%)"])
        self.assertEqual(dashboard.alerts, [alert])
        self.assertEqual(
            [e.employee_id for e in dashboard.pending_offboardings], ["E1"])
        self.assertEqual(
            [e.action for e in dashboard.recent_activities], ["three", "two"])


if __name__ == "__main__":
    unittest.main()
