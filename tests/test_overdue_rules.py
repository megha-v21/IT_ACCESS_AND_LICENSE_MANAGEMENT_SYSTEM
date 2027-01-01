import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

from exceptions import AppError
from models.alert import AlertType
from models.asset import Asset, AssetStatus, AssetType
from models.assignment import Assignment, ReturnCondition
from models.claim import ClaimStatus
from models.employee import Employee, EmployeeStatus, Role
from repositories.asset_repository import InMemoryAssetRepository
from repositories.assignment_repository import InMemoryAssignmentRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.json_asset_repository import JsonAssetRepository
from repositories.json_assignment_repository import JsonAssignmentRepository
from services.alert_service import AlertService
from services.asset_service import AssetService
from services.assignment_service import AssignmentService

TODAY = date(2026, 12, 26)


class RecordingNotifier:
    def __init__(self):
        self.sent = []

    def send(self, alert):
        self.sent.append(alert)


def person(employee_id, status=EmployeeStatus.ACTIVE):
    employee = Employee(
        employee_id=employee_id, name=f"Person {employee_id}", department="IT",
        role=Role.EMPLOYEE, password_hash="unused", manager_id=None)
    employee.status = status
    return employee


def make_asset(serial="SN1", status=AssetStatus.AVAILABLE, started=None):
    asset = Asset(serial, AssetType.LAPTOP, "Model X", date(2025, 1, 1),
                  date(2030, 1, 1), status)
    asset.repair_started_on = started
    return asset


def claim(claim_id, employee_id, status):
    return SimpleNamespace(claim_id=claim_id, employee_id=employee_id, status=status)


def alert_service(assets=(), assignments=(), employees=(), claims=(), notifier=None):
    held = list(assignments)
    return AlertService(
        SimpleNamespace(list_assets=lambda: list(assets)),
        SimpleNamespace(list_licenses=lambda: []),
        notifier or RecordingNotifier(),
        assignments=SimpleNamespace(
            active_assignments=lambda: held,
            active_for_employee=lambda eid: [
                a for a in held if a.employee_id == eid],
        ),
        employees=SimpleNamespace(list_all=lambda: list(employees)),
        claims=SimpleNamespace(list_all=lambda: list(claims)),
    )


def pairs(alerts):
    return [(a.alert_type, a.entity) for a in alerts]


class RepairOverdueTest(unittest.TestCase):
    def repair(self, days, status=AssetStatus.IN_REPAIR):
        return make_asset(status=status, started=TODAY - timedelta(days=days))

    def alerts(self, asset):
        return alert_service(assets=[asset]).repair_overdue_alerts(TODAY)

    def test_more_than_14_days_in_repair_is_flagged(self):
        alerts = self.alerts(self.repair(15))
        self.assertEqual(pairs(alerts), [(AlertType.REPAIR_OVERDUE, "SN1")])
        self.assertIn("15 days", alerts[0].message)

    def test_exactly_14_days_is_still_fine(self):
        self.assertEqual(self.alerts(self.repair(14)), [])

    def test_asset_not_in_repair_is_ignored(self):
        self.assertEqual(self.alerts(
            self.repair(30, AssetStatus.AVAILABLE)), [])

    def test_asset_without_a_start_date_is_ignored(self):
        self.assertEqual(self.alerts(
            make_asset(status=AssetStatus.IN_REPAIR)), [])


class ReturnOverdueTest(unittest.TestCase):
    def test_only_assignments_past_their_return_date_are_flagged(self):
        assignments = [
            Assignment("SN1", "E1", date(2026, 11, 1),
                       due_back_on=TODAY - timedelta(days=3)),
            Assignment("SN2", "E1", date(2026, 11, 1), due_back_on=TODAY),
            Assignment("SN3", "E2", date(2026, 11, 1)),
        ]
        alerts = alert_service(
            assignments=assignments).return_overdue_alerts(TODAY)
        self.assertEqual(pairs(alerts), [(AlertType.RETURN_OVERDUE, "SN1")])
        self.assertEqual(alerts[0].days_left, -3)


class OffboardingAlertTest(unittest.TestCase):
    def setUp(self):
        self.employees = [
            person("E1", EmployeeStatus.OFFBOARDING),
            person("E2"),
            person("E3", EmployeeStatus.EXITED),
        ]
        self.assignments = [
            Assignment("SN1", "E1", date(2026, 11, 1)),
            Assignment("SN2", "E2", date(2026, 11, 1)),
        ]
        self.claims = [
            claim("C1", "E1", ClaimStatus.SUBMITTED),
            claim("C2", "E1", ClaimStatus.PAID),
            claim("C3", "E3", ClaimStatus.VERIFIED),
            claim("C4", "E2", ClaimStatus.SUBMITTED),
        ]
        self.service = alert_service(
            assignments=self.assignments, employees=self.employees, claims=self.claims)

    def test_leaving_employee_holding_assets_is_flagged(self):
        alerts = self.service.offboarding_alerts()
        held = [a for a in alerts if a.alert_type ==
                AlertType.OFFBOARDING_ASSETS_HELD]
        self.assertEqual([a.entity for a in held], ["E1"])
        self.assertIn("SN1", held[0].message)

    def test_unpaid_claims_are_flagged_for_finance(self):
        alerts = self.service.offboarding_alerts()
        unpaid = [a for a in alerts if a.alert_type == AlertType.UNPAID_CLAIMS]
        self.assertEqual(sorted(a.entity for a in unpaid), ["E1", "E3"])
        first = next(a for a in unpaid if a.entity == "E1")
        self.assertIn("C1", first.message)
        self.assertNotIn("C2", first.message)

    def test_employees_who_are_staying_are_ignored(self):
        entities = [a.entity for a in self.service.offboarding_alerts()]
        self.assertNotIn("E2", entities)

    def test_active_alerts_and_run_checks_include_the_new_rules(self):
        notifier = RecordingNotifier()
        service = alert_service(
            assets=[make_asset(status=AssetStatus.IN_REPAIR,
                               started=TODAY - timedelta(days=20))],
            assignments=self.assignments, employees=self.employees,
            claims=self.claims, notifier=notifier)
        types = {a.alert_type for a in service.active_alerts(TODAY)}
        self.assertIn(AlertType.REPAIR_OVERDUE, types)
        self.assertIn(AlertType.UNPAID_CLAIMS, types)
        self.assertEqual(notifier.sent, [])
        sent = service.run_checks(TODAY)
        self.assertEqual(notifier.sent, sent)

    def test_a_service_built_without_the_extras_still_works(self):
        service = AlertService(
            SimpleNamespace(list_assets=lambda: []),
            SimpleNamespace(list_licenses=lambda: []),
            RecordingNotifier(),
        )
        self.assertEqual(service.active_alerts(TODAY), [])


class RepairDatesTest(unittest.TestCase):
    def test_repair_start_is_recorded_and_cleared(self):
        service = AssetService(InMemoryAssetRepository())
        service.add_asset("SN1", AssetType.LAPTOP, "Model X",
                          date(2025, 1, 1), date(2030, 1, 1))
        service.send_for_repair("SN1", on=date(2026, 12, 1))
        asset = service.get_asset("SN1")
        self.assertEqual(asset.repair_started_on, date(2026, 12, 1))
        self.assertEqual(asset.repair_count, 1)
        service.mark_repair_complete("SN1")
        self.assertIsNone(service.get_asset("SN1").repair_started_on)


class AssignmentDatesTest(unittest.TestCase):
    def setUp(self):
        self.assets = AssetService(InMemoryAssetRepository())
        self.employees = InMemoryEmployeeRepository()
        self.employees.add(person("E1"))
        self.service = AssignmentService(
            InMemoryAssignmentRepository(), self.assets, self.employees)
        self.assets.add_asset("SN1", AssetType.LAPTOP, "Model X",
                              date(2025, 1, 1), date(2030, 1, 1))

    def test_return_by_date_is_stored(self):
        self.service.assign_asset(
            "SN1", "E1", date(2026, 11, 1), due_back_on=date(2026, 12, 1))
        self.assertEqual(
            self.service.active_assignments()[0].due_back_on, date(2026, 12, 1))

    def test_return_by_date_before_the_assigned_date_is_refused(self):
        with self.assertRaises(AppError):
            self.service.assign_asset(
                "SN1", "E1", date(2026, 11, 1), due_back_on=date(2026, 10, 1))

    def test_damaged_return_records_the_repair_start(self):
        self.service.assign_asset("SN1", "E1", date(2026, 11, 1))
        self.service.return_asset(
            "SN1", ReturnCondition.DAMAGED, date(2026, 12, 5))
        asset = self.assets.get_asset("SN1")
        self.assertEqual(asset.status, AssetStatus.IN_REPAIR)
        self.assertEqual(asset.repair_started_on, date(2026, 12, 5))


class PersistenceTest(unittest.TestCase):
    def test_asset_repair_fields_survive_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "assets.json"
            asset = make_asset(status=AssetStatus.IN_REPAIR,
                               started=date(2026, 12, 1))
            asset.repair_count = 2
            JsonAssetRepository(path).add(asset)
            loaded = JsonAssetRepository(path).get("SN1")
            self.assertEqual(loaded.repair_count, 2)
            self.assertEqual(loaded.repair_started_on, date(2026, 12, 1))

    def test_assignment_return_by_date_survives_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "assignments.json"
            JsonAssignmentRepository(path).add(
                Assignment("SN1", "E1", date(2026, 11, 1), due_back_on=date(2026, 12, 1)))
            loaded = JsonAssignmentRepository(path).list_all()[0]
            self.assertEqual(loaded.due_back_on, date(2026, 12, 1))


if __name__ == "__main__":
    unittest.main()
