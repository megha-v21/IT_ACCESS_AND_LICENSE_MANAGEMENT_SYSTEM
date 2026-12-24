import unittest
from datetime import date

from exceptions import AppError
from models.employee import Employee, Role
from models.request import RequestStatus, RequestType
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.license_repository import InMemoryLicenseRepository
from repositories.project_repository import InMemoryProjectRepository
from repositories.request_repository import InMemoryRequestRepository
from services.approver_service import ApproverService
from services.fulfilment_service import FulfilmentService
from services.license_service import LicenseService
from services.request_service import RequestService
from services.seat_allocator import SeatAllocator

TODAY = date(2026, 12, 23)


def make_employee(employee_id, manager_id=None, role=Role.EMPLOYEE) -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}",
        department="IT", role=role, password_hash="unused",
        manager_id=manager_id,
    )


class NoAssignments:
    def holds_asset_type(self, employee_id, asset_type) -> bool:
        return False


class RefuseWhenFull:
    """Behaves like a strict seat policy."""

    def check_allocation(self, lic) -> bool:
        if lic.seats_used >= lic.total_seats:
            raise AppError("No free seats.")
        return False


class SilentNotifier:
    def send(self, alert) -> None:
        pass


class LicenseFulfilmentTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        for employee in (
            make_employee("E001", role=Role.ADMIN),
            make_employee("E050"),
            make_employee("E101", manager_id="E050"),
            make_employee("E102", manager_id="E050"),
        ):
            self.employees.add(employee)

        self.license_service = LicenseService(InMemoryLicenseRepository())
        self.license_service.add_license(
            "L-1", "IDE Pro", 1, date(2027, 12, 31), 500
        )
        self.license_service.add_license(
            "L-2", "Design Suite", 5, date(2027, 12, 31), 900
        )
        seats = SeatAllocator(
            self.license_service, self.employees, RefuseWhenFull(),
            SilentNotifier(),
        )
        self.seats = seats

        self.requests = InMemoryRequestRepository()
        approvers = ApproverService(
            self.employees, InMemoryProjectRepository(),
            InMemoryDelegationRepository(),
        )
        self.request_service = RequestService(
            self.requests, self.employees, approvers, NoAssignments()
        )
        # Asset collaborators are not used by the license path.
        self.fulfilment = FulfilmentService(
            self.requests, self.employees, None, None,
            self.license_service, seats,
        )

    def approved_request(self, employee_id="E101", item="IDE Pro"):
        request = self.request_service.submit_request(
            employee_id, RequestType.LICENSE, item, "Needed for work", TODAY
        )
        self.request_service.approve_request(request.request_id, "E050", TODAY)
        return request

    def test_admin_fulfils_and_the_seat_is_allocated(self):
        request = self.approved_request()
        result = self.fulfilment.fulfil_license_request(
            request.request_id, "E001", "L-1", TODAY
        )
        self.assertEqual(result.status, RequestStatus.FULFILLED)
        self.assertEqual(result.fulfilled_on, TODAY)
        self.assertIn("E101", self.license_service.get_license("L-1").holders)

    def test_software_name_match_ignores_capitals(self):
        request = self.approved_request(item="ide pro")
        result = self.fulfilment.fulfil_license_request(
            request.request_id, "E001", "L-1", TODAY
        )
        self.assertEqual(result.status, RequestStatus.FULFILLED)

    def test_non_admin_cannot_fulfil(self):
        request = self.approved_request()
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_license_request(
                request.request_id, "E050", "L-1", TODAY
            )

    def test_pending_request_cannot_be_fulfilled(self):
        request = self.request_service.submit_request(
            "E101", RequestType.LICENSE, "IDE Pro", "Work", TODAY
        )
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_license_request(
                request.request_id, "E001", "L-1", TODAY
            )

    def test_wrong_software_is_refused_and_nothing_changes(self):
        request = self.approved_request()
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_license_request(
                request.request_id, "E001", "L-2", TODAY
            )
        self.assertEqual(
            self.requests.get(
                request.request_id).status, RequestStatus.APPROVED
        )
        self.assertEqual(self.license_service.get_license("L-2").holders, [])

    def test_no_free_seat_leaves_the_request_approved(self):
        self.seats.allocate("L-1", "E102", TODAY)  # takes the only seat
        request = self.approved_request()
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_license_request(
                request.request_id, "E001", "L-1", TODAY
            )
        self.assertEqual(
            self.requests.get(
                request.request_id).status, RequestStatus.APPROVED
        )

    def test_unknown_license_is_refused(self):
        request = self.approved_request()
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_license_request(
                request.request_id, "E001", "L-404", TODAY
            )

    def test_asset_request_cannot_go_through_the_license_method(self):
        asset_request = self.request_service.submit_request(
            "E101", RequestType.AI_ACCESS, "Assistant", "Work", TODAY
        )
        self.request_service.approve_request(
            asset_request.request_id, "E050", TODAY
        )
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_license_request(
                asset_request.request_id, "E001", "L-1", TODAY
            )


if __name__ == "__main__":
    unittest.main()
