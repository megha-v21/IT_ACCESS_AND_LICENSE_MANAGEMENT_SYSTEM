import unittest
from datetime import date

from exceptions import AppError
from models.asset import Asset, AssetStatus, AssetType
from models.assignment import ReturnCondition
from models.employee import Employee, Role
from models.request import RequestStatus, RequestType
from repositories.assignment_repository import InMemoryAssignmentRepository
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.project_repository import InMemoryProjectRepository
from repositories.request_repository import InMemoryRequestRepository
from services.approver_service import ApproverService
from repositories.asset_repository import InMemoryAssetRepository
from services.asset_service import AssetService
from services.assignment_service import AssignmentService
from services.fulfilment_service import FulfilmentService
from services.request_service import RequestService

TODAY = date(2026, 12, 23)
TYPE = next(iter(AssetType))


def make_employee(employee_id, manager_id=None, role=Role.EMPLOYEE) -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}",
        department="IT", role=role, password_hash="unused",
        manager_id=manager_id,
    )


def make_asset(serial: str, asset_type=TYPE) -> Asset:
    return Asset(
        serial_number=serial, asset_type=asset_type, brand_model="Model X",
        purchase_date=date(2026, 1, 1), warranty_end=date(2028, 1, 1),
        status=AssetStatus.AVAILABLE,
    )


class FulfilmentServiceTest(unittest.TestCase):
    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        for employee in (
            make_employee("E001", role=Role.ADMIN),
            make_employee("E050"),
            make_employee("E101", manager_id="E050"),
        ):
            self.employees.add(employee)
        self.asset_repository = InMemoryAssetRepository()
        self.asset_service = AssetService(self.asset_repository)

        self.assignments = AssignmentService(
            InMemoryAssignmentRepository(), self.asset_service, self.employees
        )
        self.requests = InMemoryRequestRepository()
        approvers = ApproverService(
            self.employees, InMemoryProjectRepository(),
            InMemoryDelegationRepository(),
        )
        self.request_service = RequestService(
            self.requests, self.employees, approvers, self.assignments
        )
        self.fulfilment = FulfilmentService(
            self.requests, self.employees, self.assignments, self.asset_service
        )
        self.asset_repository.add(make_asset("SN-1"))
        self.asset_repository.add(make_asset("SN-2"))

    def approved_request(self):
        request = self.request_service.submit_request(
            "E101", RequestType.ASSET, TYPE.value, "Need one", TODAY
        )
        self.request_service.approve_request(request.request_id, "E050", TODAY)
        return request

    def test_admin_fulfils_an_approved_request(self):
        request = self.approved_request()
        result = self.fulfilment.fulfil_asset_request(
            request.request_id, "E001", "SN-1", TODAY
        )
        self.assertEqual(result.status, RequestStatus.FULFILLED)
        self.assertEqual(result.fulfilled_on, TODAY)
        self.assertEqual(self.asset_service.get_asset(
            "SN-1").status, AssetStatus.ASSIGNED)

    def test_non_admin_cannot_fulfil(self):
        request = self.approved_request()
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_asset_request(
                request.request_id, "E050", "SN-1", TODAY)

    def test_pending_request_cannot_be_fulfilled(self):
        request = self.request_service.submit_request(
            "E101", RequestType.ASSET, TYPE.value, "Need one", TODAY
        )
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_asset_request(
                request.request_id, "E001", "SN-1", TODAY)

    def test_wrong_asset_type_is_refused_and_nothing_changes(self):
        others = [t for t in AssetType if t != TYPE]
        if not others:
            self.skipTest("only one asset type exists")
        self.asset_repository.add(make_asset("SN-9", others[0]))
        request = self.approved_request()
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_asset_request(
                request.request_id, "E001", "SN-9", TODAY)
        self.assertEqual(self.requests.get(
            request.request_id).status, RequestStatus.APPROVED)

    def test_unavailable_asset_leaves_request_approved(self):
        first = self.approved_request()
        self.fulfilment.fulfil_asset_request(
            first.request_id, "E001", "SN-1", TODAY)
        self.employees.add(make_employee("E102", manager_id="E050"))
        second = self.request_service.submit_request(
            "E102", RequestType.ASSET, TYPE.value, "Need one", TODAY
        )
        self.request_service.approve_request(second.request_id, "E050", TODAY)
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_asset_request(
                second.request_id, "E001", "SN-1", TODAY)
        self.assertEqual(self.requests.get(
            second.request_id).status, RequestStatus.APPROVED)

    def test_replacement_needs_the_old_asset_condition(self):
        self.assignments.assign_asset("SN-1", "E101", TODAY)
        request = self.approved_request()
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_asset_request(
                request.request_id, "E001", "SN-2", TODAY)
        self.assertEqual(self.requests.get(
            request.request_id).status, RequestStatus.APPROVED)

    def test_replacement_swaps_the_assets(self):
        self.assignments.assign_asset("SN-1", "E101", TODAY)
        request = self.approved_request()
        self.fulfilment.fulfil_asset_request(
            request.request_id, "E001", "SN-2", TODAY, ReturnCondition.GOOD
        )
        self.assertEqual(self.asset_service.get_asset(
            "SN-1").status, AssetStatus.AVAILABLE)
        self.assertEqual(self.asset_service.get_asset(
            "SN-2").status, AssetStatus.ASSIGNED)

    def test_approved_list_shows_only_approved_requests(self):
        request = self.approved_request()
        self.request_service.submit_request(
            "E101", RequestType.LICENSE, "IDE Pro", "Work", TODAY
        )
        listed = self.fulfilment.approved_requests()
        self.assertEqual([r.request_id for r in listed], [request.request_id])


if __name__ == "__main__":
    unittest.main()
