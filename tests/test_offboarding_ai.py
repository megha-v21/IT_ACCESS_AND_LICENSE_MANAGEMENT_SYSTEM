import unittest
from datetime import date
from types import SimpleNamespace

from exceptions import AppError
from models.ai_plan import OveragePolicy, PlanType
from models.employee import Employee, EmployeeStatus, Role
from models.request import Request, RequestStatus, RequestType
from repositories.ai_plan_repository import InMemoryAIPlanRepository
from repositories.ai_seat_repository import InMemoryAISeatRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.request_repository import InMemoryRequestRepository
from services.ai_plan_service import AIPlanService
from services.ai_seat_service import AISeatService
from services.offboarding_service import OffboardingService

TODAY = date(2026, 12, 25)


class FakeAssignments:
    def __init__(self, held=()):
        self.held = list(held)

    def active_for_employee(self, employee_id):
        return [SimpleNamespace(serial_number=s) for s in self.held]


class FakeLicenses:
    def licenses_held_by(self, employee_id):
        return []


def make_employee(employee_id: str) -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}",
        department="IT", role=Role.EMPLOYEE, password_hash="unused",
    )


def make_request(request_id, employee_id="E101", status=RequestStatus.PENDING_APPROVAL):
    return Request(
        request_id=request_id, employee_id=employee_id,
        request_type=RequestType.LICENSE, item="IDE Pro", reason="Work",
        created_on=date(2026, 12, 1), approver_id="E050", status=status,
    )


class OffboardingAITest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        for employee_id in ("E101", "E102"):
            self.employees.add(make_employee(employee_id))
        plans = AIPlanService(InMemoryAIPlanRepository())
        for plan_id in ("AI1", "AI2"):
            plans.add_plan(
                plan_id, "AssistantCo", PlanType.HYBRID, 1_000_000, 0.02, 1500,
                OveragePolicy.HARD_CAP, 1,
            )
        self.ai_seats = AISeatService(
            plans, InMemoryAISeatRepository(), self.employees)
        self.requests = InMemoryRequestRepository()

    def build(self, assignments=None, with_ai=True) -> OffboardingService:
        return OffboardingService(
            self.employees, None, assignments or FakeAssignments(),
            FakeLicenses(), None,
            ai_seats=self.ai_seats if with_ai else None,
            requests=self.requests if with_ai else None,
        )

    def test_checklist_lists_ai_access_and_open_requests_only(self):
        self.ai_seats.grant("AI1", "E101", TODAY)
        self.requests.add(make_request("R1001"))
        self.requests.add(make_request("R1002", status=RequestStatus.APPROVED))
        self.requests.add(make_request("R1003", status=RequestStatus.REJECTED))
        checklist = self.build().start_offboarding("E101")
        self.assertIn("Revoke AI access AI1", checklist.items)
        self.assertEqual(
            [i for i in checklist.items if i.startswith("Close open request")],
            ["Close open request R1001 (IDE Pro)",
             "Close open request R1002 (IDE Pro)"],
        )

    def test_finish_revokes_every_seat_of_that_person_only(self):
        self.ai_seats.grant("AI1", "E101", TODAY)
        self.ai_seats.grant("AI2", "E101", TODAY)
        self.ai_seats.grant("AI1", "E102", TODAY)
        service = self.build()
        service.start_offboarding("E101")
        summary = service.finish_offboarding("E101", TODAY)
        self.assertEqual(summary.revoked_ai_plans, ["AI1", "AI2"])
        self.assertEqual(self.ai_seats.plans_held_by("E101"), [])
        self.assertEqual(self.ai_seats.plans_held_by("E102"), ["AI1"])

    def test_finish_closes_open_requests_with_the_right_status(self):
        self.requests.add(make_request("R1001"))
        self.requests.add(make_request("R1002", status=RequestStatus.APPROVED))
        self.requests.add(make_request(
            "R1003", status=RequestStatus.FULFILLED))
        self.requests.add(make_request("R1004", employee_id="E102"))
        service = self.build()
        service.start_offboarding("E101")
        summary = service.finish_offboarding("E101", TODAY)
        self.assertEqual(summary.closed_requests, ["R1001", "R1002"])
        self.assertEqual(self.requests.get(
            "R1001").status, RequestStatus.CANCELLED)
        self.assertEqual(self.requests.get(
            "R1002").status, RequestStatus.EXPIRED)
        self.assertEqual(self.requests.get(
            "R1003").status, RequestStatus.FULFILLED)
        self.assertEqual(self.requests.get("R1004").status,
                         RequestStatus.PENDING_APPROVAL)
        self.assertEqual(self.requests.get("R1001").decided_on, TODAY)

    def test_employee_is_exited_after_finishing(self):
        service = self.build()
        service.start_offboarding("E101")
        service.finish_offboarding("E101", TODAY)
        self.assertEqual(self.employees.get(
            "E101").status, EmployeeStatus.EXITED)

    def test_blocked_finish_leaves_seats_and_requests_untouched(self):
        self.ai_seats.grant("AI1", "E101", TODAY)
        self.requests.add(make_request("R1001"))
        self.employees.get("E101").status = EmployeeStatus.OFFBOARDING
        service = self.build(assignments=FakeAssignments(["SN-1"]))
        with self.assertRaises(AppError):
            service.finish_offboarding("E101", TODAY)
        self.assertEqual(self.ai_seats.plans_held_by("E101"), ["AI1"])
        self.assertEqual(self.requests.get("R1001").status,
                         RequestStatus.PENDING_APPROVAL)
        self.assertEqual(self.employees.get("E101").status,
                         EmployeeStatus.OFFBOARDING)

    def test_works_without_the_ai_services(self):
        service = self.build(with_ai=False)
        service.start_offboarding("E101")
        summary = service.finish_offboarding("E101")
        self.assertEqual(summary.revoked_ai_plans, [])
        self.assertEqual(summary.closed_requests, [])


if __name__ == "__main__":
    unittest.main()
