import unittest
from datetime import date, timedelta

import config
from models.delegation import Delegation
from models.employee import Employee, Role
from models.request import RequestStatus, RequestType
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.project_repository import InMemoryProjectRepository
from repositories.request_repository import InMemoryRequestRepository
from services.approver_service import ApproverService
from services.request_maintenance_service import (
    RequestEventKind,
    RequestMaintenanceService,
)
from services.request_service import RequestService

START = date(2026, 12, 1)


def make_employee(employee_id: str, manager_id: str | None = None) -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}",
        department="IT", role=Role.EMPLOYEE, password_hash="unused",
        manager_id=manager_id,
    )


class NoAssignments:
    def holds_asset_type(self, employee_id, asset_type) -> bool:
        return False


class RequestMaintenanceTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        self.delegations = InMemoryDelegationRepository()
        self.requests = InMemoryRequestRepository()
        approvers = ApproverService(
            self.employees, InMemoryProjectRepository(), self.delegations
        )
        self.service = RequestService(
            self.requests, self.employees, approvers, NoAssignments()
        )
        self.maintenance = RequestMaintenanceService(
            self.requests, self.employees, approvers
        )
        # E101 reports to E050, who reports to E010. E060 is a possible delegate.
        for employee in (
            make_employee("E010"),
            make_employee("E050", manager_id="E010"),
            make_employee("E101", manager_id="E050"),
            make_employee("E060"),
        ):
            self.employees.add(employee)
        self.request = self.service.submit_request(
            "E101", RequestType.LICENSE, "IDE Pro", "Needed for work", START
        )

    def run_on(self, days: int):
        return self.maintenance.run_checks(START + timedelta(days=days))

    def test_nothing_happens_before_the_reminder_day(self):
        self.assertEqual(self.run_on(config.REMINDER_DAYS - 1), [])

    def test_reminder_goes_to_the_approver(self):
        events = self.run_on(config.REMINDER_DAYS)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].kind, RequestEventKind.REMINDER)
        self.assertEqual(events[0].recipient_id, "E050")

    def test_reminder_is_sent_only_once(self):
        self.run_on(config.REMINDER_DAYS)
        self.assertEqual(self.run_on(config.REMINDER_DAYS + 1), [])

    def test_reminder_goes_to_the_active_delegate(self):
        self.delegations.add(Delegation(
            "E050", "E060", START, START + timedelta(days=30)
        ))
        events = self.run_on(config.REMINDER_DAYS)
        self.assertEqual(events[0].recipient_id, "E060")

    def test_escalation_moves_the_request_to_the_approvers_manager(self):
        events = self.run_on(config.ESCALATION_DAYS)
        self.assertEqual([e.kind for e in events], [
                         RequestEventKind.ESCALATED])
        self.assertEqual(events[0].recipient_id, "E010")
        stored = self.requests.get("R1001")
        self.assertEqual(stored.approver_id, "E010")
        self.assertEqual(stored.status, RequestStatus.PENDING_APPROVAL)

    def test_escalation_happens_only_once(self):
        self.run_on(config.ESCALATION_DAYS)
        self.assertEqual(self.run_on(config.ESCALATION_DAYS + 3), [])
        self.assertEqual(self.requests.get("R1001").approver_id, "E010")

    def test_reminder_then_escalation_across_two_runs(self):
        first = self.run_on(config.REMINDER_DAYS)
        second = self.run_on(config.ESCALATION_DAYS)
        self.assertEqual(first[0].kind, RequestEventKind.REMINDER)
        self.assertEqual(second[0].kind, RequestEventKind.ESCALATED)

    def test_new_approver_can_decide_after_escalation(self):
        self.run_on(config.ESCALATION_DAYS)
        result = self.service.approve_request(
            "R1001", "E010", START + timedelta(days=config.ESCALATION_DAYS)
        )
        self.assertEqual(result.status, RequestStatus.APPROVED)

    def test_no_escalation_when_the_approver_has_no_manager(self):
        self.employees.get("E050").manager_id = None
        events = self.run_on(config.ESCALATION_DAYS)
        self.assertEqual([e.kind for e in events], [RequestEventKind.REMINDER])
        self.assertEqual(self.requests.get("R1001").approver_id, "E050")

    def test_approved_request_expires_after_the_limit(self):
        approved_on = START + timedelta(days=1)
        self.service.approve_request("R1001", "E050", approved_on)
        before = approved_on + timedelta(days=config.REQUEST_EXPIRY_DAYS - 1)
        self.assertEqual(self.maintenance.run_checks(before), [])
        self.assertEqual(
            self.requests.get("R1001").status, RequestStatus.APPROVED
        )
        due = approved_on + timedelta(days=config.REQUEST_EXPIRY_DAYS)
        events = self.maintenance.run_checks(due)
        self.assertEqual([e.kind for e in events], [RequestEventKind.EXPIRED])
        self.assertEqual(events[0].recipient_id, "E101")
        self.assertEqual(
            self.requests.get("R1001").status, RequestStatus.EXPIRED
        )

    def test_expired_request_can_be_submitted_again(self):
        approved_on = START + timedelta(days=1)
        self.service.approve_request("R1001", "E050", approved_on)
        due = approved_on + timedelta(days=config.REQUEST_EXPIRY_DAYS)
        self.maintenance.run_checks(due)
        again = self.service.submit_request(
            "E101", RequestType.LICENSE, "IDE Pro", "Still needed", due
        )
        self.assertEqual(again.request_id, "R1002")

    def test_finished_requests_are_left_alone(self):
        self.service.reject_request("R1001", "E050", START, "No budget")
        self.assertEqual(self.run_on(60), [])


if __name__ == "__main__":
    unittest.main()
