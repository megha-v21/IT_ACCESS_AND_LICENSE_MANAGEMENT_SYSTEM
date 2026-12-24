import tempfile
import unittest
from datetime import date
from pathlib import Path

from exceptions import AppError
from models.ai_plan import OveragePolicy, PlanType
from models.employee import Employee, EmployeeStatus, Role
from repositories.ai_plan_repository import InMemoryAIPlanRepository
from repositories.ai_seat_repository import InMemoryAISeatRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.json_ai_seat_repository import JsonAISeatRepository
from services.ai_plan_service import AIPlanService
from services.ai_seat_service import AISeatService

TODAY = date(2026, 12, 14)


def make_employee(employee_id: str) -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}",
        department="Engineering", role=Role.EMPLOYEE, password_hash="unused",
    )


def make_plans() -> AIPlanService:
    plans = AIPlanService(InMemoryAIPlanRepository())
    for plan_id in ("AI1", "AI2"):
        plans.add_plan(
            plan_id, "AssistantCo", PlanType.HYBRID, 1_000_000, 0.02, 1500,
            OveragePolicy.HARD_CAP, 1,
        )
    return plans


class AISeatServiceTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        self.employees.add(make_employee("E101"))
        self.employees.add(make_employee("E102"))
        self.service = AISeatService(
            make_plans(), InMemoryAISeatRepository(), self.employees
        )

    def test_seat_is_granted(self):
        seat = self.service.grant("AI1", "E101", TODAY)
        self.assertEqual(seat.granted_on, TODAY)
        self.assertEqual(len(self.service.holders("AI1")), 1)

    def test_duplicate_seat_is_refused(self):
        self.service.grant("AI1", "E101", TODAY)
        with self.assertRaises(AppError):
            self.service.grant("AI1", "E101", TODAY)

    def test_same_person_can_hold_seats_on_different_plans(self):
        self.service.grant("AI1", "E101", TODAY)
        self.service.grant("AI2", "E101", TODAY)
        self.assertEqual(self.service.plans_held_by("E101"), ["AI1", "AI2"])

    def test_unknown_employee_is_refused(self):
        with self.assertRaises(AppError):
            self.service.grant("AI1", "E999", TODAY)

    def test_inactive_employee_is_refused(self):
        self.employees.get("E101").status = EmployeeStatus.EXITED
        with self.assertRaises(AppError):
            self.service.grant("AI1", "E101", TODAY)

    def test_unknown_plan_is_refused(self):
        with self.assertRaises(AppError):
            self.service.grant("AI9", "E101", TODAY)

    def test_seat_is_revoked(self):
        self.service.grant("AI1", "E101", TODAY)
        self.service.revoke("AI1", "E101")
        self.assertEqual(self.service.holders("AI1"), [])

    def test_revoking_a_seat_not_held_is_refused(self):
        with self.assertRaises(AppError):
            self.service.revoke("AI1", "E101")

    def test_revoke_all_removes_every_seat_of_one_person_only(self):
        self.service.grant("AI1", "E101", TODAY)
        self.service.grant("AI2", "E101", TODAY)
        self.service.grant("AI1", "E102", TODAY)
        self.assertEqual(self.service.revoke_all_for("E101"), ["AI1", "AI2"])
        self.assertEqual(self.service.plans_held_by("E101"), [])
        self.assertEqual(self.service.plans_held_by("E102"), ["AI1"])

    def test_revoke_all_for_someone_without_seats_does_nothing(self):
        self.assertEqual(self.service.revoke_all_for("E101"), [])


class JsonAISeatRepositoryTest(unittest.TestCase):
    def test_seats_survive_a_restart(self):
        employees = InMemoryEmployeeRepository()
        employees.add(make_employee("E101"))
        plans = make_plans()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ai_seats.json"
            AISeatService(plans, JsonAISeatRepository(path), employees).grant(
                "AI1", "E101", TODAY
            )
            second = AISeatService(
                plans, JsonAISeatRepository(path), employees)
            self.assertEqual(second.plans_held_by("E101"), ["AI1"])

    def test_revoked_seat_stays_revoked_after_a_restart(self):
        employees = InMemoryEmployeeRepository()
        employees.add(make_employee("E101"))
        plans = make_plans()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ai_seats.json"
            first = AISeatService(plans, JsonAISeatRepository(path), employees)
            first.grant("AI1", "E101", TODAY)
            first.revoke("AI1", "E101")
            second = AISeatService(
                plans, JsonAISeatRepository(path), employees)
            self.assertEqual(second.plans_held_by("E101"), [])


if __name__ == "__main__":
    unittest.main()
