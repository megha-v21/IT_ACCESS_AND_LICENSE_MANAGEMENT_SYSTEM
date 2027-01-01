import tempfile
import unittest
from datetime import date
from pathlib import Path

from main import build_context, seed_admin
from models.employee import Role
from models.request import RequestStatus, RequestType

TODAY = date(2026, 12, 24)


def prepare(data_dir: Path):
    context = build_context(data_dir)
    seed_admin(context.employee_service)
    service = context.employee_service
    service.add_employee("M001", "Manager", "IT", Role.MANAGER, "pw-manager")
    service.add_employee("E101", "Alice", "IT", Role.EMPLOYEE, "pw-alice")
    service.set_reporting_line("E101", "M001", None)
    context.license_service.add_license(
        "L-1", "IDE Pro", 5, date(2027, 12, 31), 500
    )
    return context


class WiringTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data_dir = Path(folder.name)

    def test_license_request_flow_survives_a_restart(self):
        context = prepare(self.data_dir)
        request = context.request_service.submit_request(
            "E101", RequestType.LICENSE, "IDE Pro", "Needed for work", TODAY
        )
        self.assertEqual(request.approver_id, "M001")
        context.request_service.approve_request(
            request.request_id, "M001", TODAY)
        context.fulfilment_service.fulfil_license_request(
            request.request_id, "A001", "L-1", TODAY
        )

        restarted = build_context(self.data_dir)
        stored = restarted.request_service.get_request(request.request_id)
        self.assertEqual(stored.status, RequestStatus.FULFILLED)
        self.assertIn(
            "E101", restarted.license_service.get_license("L-1").holders
        )

    def test_pending_request_reaches_the_approver_after_a_restart(self):
        context = prepare(self.data_dir)
        request = context.request_service.submit_request(
            "E101", RequestType.LICENSE, "IDE Pro", "Needed for work", TODAY
        )
        restarted = build_context(self.data_dir)
        pending = restarted.request_service.pending_for_approver("M001", TODAY)
        self.assertEqual([r.request_id for r in pending], [request.request_id])


if __name__ == "__main__":
    unittest.main()
