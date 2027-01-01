import unittest
from datetime import date, timedelta

import config
from models.alert import AlertType
from models.employee import Employee, Role
from models.request import RequestType
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.project_repository import InMemoryProjectRepository
from repositories.request_repository import InMemoryRequestRepository
from services.approver_service import ApproverService
from services.request_alert_publisher import RequestAlertPublisher
from services.request_maintenance_service import RequestMaintenanceService
from services.request_service import RequestService

START = date(2026, 12, 1)


def make_employee(employee_id, manager_id=None) -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}",
        department="IT", role=Role.EMPLOYEE, password_hash="unused",
        manager_id=manager_id,
    )


class NoAssignments:
    def holds_asset_type(self, employee_id, asset_type) -> bool:
        return False


class RecordingNotifier:
    def __init__(self) -> None:
        self.received = []

    def send(self, alert) -> None:
        self.received.append(alert)


class RequestAlertPublisherTest(unittest.TestCase):
    def setUp(self):
        employees = InMemoryEmployeeRepository()
        for employee in (
            make_employee("E010"),
            make_employee("E050", manager_id="E010"),
            make_employee("E101", manager_id="E050"),
        ):
            employees.add(employee)
        requests = InMemoryRequestRepository()
        approvers = ApproverService(
            employees, InMemoryProjectRepository(),
            InMemoryDelegationRepository(),
        )
        self.service = RequestService(
            requests, employees, approvers, NoAssignments()
        )
        self.notifier = RecordingNotifier()
        self.publisher = RequestAlertPublisher(
            RequestMaintenanceService(requests, employees, approvers),
            self.notifier,
        )
        self.service.submit_request(
            "E101", RequestType.LICENSE, "IDE Pro", "Needed for work", START
        )

    def test_nothing_due_sends_nothing(self):
        self.assertEqual(self.publisher.run(START), [])
        self.assertEqual(self.notifier.received, [])

    def test_reminder_is_sent_as_an_alert_to_the_approver(self):
        alerts = self.publisher.run(
            START + timedelta(days=config.REMINDER_DAYS))
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0].alert_type, AlertType.APPROVAL_REMINDER)
        self.assertEqual(alerts[0].entity, "R1001")
        self.assertTrue(alerts[0].message.startswith("To E050:"))
        self.assertEqual(self.notifier.received, alerts)

    def test_escalation_is_sent_to_the_approvers_manager(self):
        alerts = self.publisher.run(
            START + timedelta(days=config.ESCALATION_DAYS))
        self.assertEqual(alerts[0].alert_type, AlertType.REQUEST_ESCALATED)
        self.assertTrue(alerts[0].message.startswith("To E010:"))

    def test_expiry_is_sent_to_the_requester(self):
        self.service.approve_request("R1001", "E050", START)
        alerts = self.publisher.run(
            START + timedelta(days=config.REQUEST_EXPIRY_DAYS)
        )
        self.assertEqual(alerts[0].alert_type, AlertType.REQUEST_EXPIRED)
        self.assertTrue(alerts[0].message.startswith("To E101:"))


if __name__ == "__main__":
    unittest.main()
