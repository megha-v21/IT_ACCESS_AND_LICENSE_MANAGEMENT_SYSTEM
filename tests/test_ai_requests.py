import unittest
from datetime import date

from exceptions import AppError
from models.ai_plan import OveragePolicy, PlanType
from models.employee import Employee, Role
from models.request import RequestStatus, RequestType
from models.token_allocation import TargetType
from models.top_up import BudgetLevel
from repositories.ai_plan_repository import InMemoryAIPlanRepository
from repositories.ai_seat_repository import InMemoryAISeatRepository
from repositories.allocation_repository import InMemoryAllocationRepository
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.project_repository import InMemoryProjectRepository
from repositories.request_repository import InMemoryRequestRepository
from repositories.top_up_repository import InMemoryTopUpRepository
from repositories.usage_repository import InMemoryUsageRepository
from services.ai_plan_service import AIPlanService
from services.ai_request_validator import AIRequestValidator
from services.ai_seat_service import AISeatService
from services.approver_service import ApproverService
from services.fulfilment_service import FulfilmentService
from services.request_service import RequestService
from services.token_budget_service import TokenBudgetService
from services.token_usage_service import TokenUsageService
from services.top_up_service import TopUpService

TODAY = date(2026, 12, 14)


def make_employee(employee_id, manager_id=None, role=Role.EMPLOYEE) -> Employee:
    return Employee(
        employee_id=employee_id, name=f"Person {employee_id}",
        department="Engineering", role=role, password_hash="unused",
        manager_id=manager_id,
    )


class NoAssignments:
    def holds_asset_type(self, employee_id, asset_type) -> bool:
        return False


class SilentNotifier:
    def send(self, alert) -> None:
        pass


class AIRequestBase(unittest.TestCase):
    policy = OveragePolicy.TOP_UP_REQUIRED

    def setUp(self):
        self.employees = InMemoryEmployeeRepository()
        for employee in (
            make_employee("A001", role=Role.ADMIN),
            make_employee("E050"),
            make_employee("E101", manager_id="E050"),
        ):
            self.employees.add(employee)

        self.plans = AIPlanService(InMemoryAIPlanRepository())
        self.plans.add_plan(
            "AI1", "AssistantCo", PlanType.HYBRID, 1_000_000, 0.02, 1500,
            self.policy, 1,
        )
        allocations = InMemoryAllocationRepository()
        self.budgets = TokenBudgetService(
            self.plans, allocations, self.employees)
        self.budgets.allocate("AI1", TargetType.USER, "E101", 300_000)

        seat_repository = InMemoryAISeatRepository()
        self.seat_service = AISeatService(
            self.plans, seat_repository, self.employees
        )
        top_up_repository = InMemoryTopUpRepository()
        self.top_up_service = TopUpService(
            self.plans, self.budgets, top_up_repository
        )
        self.usage = TokenUsageService(
            self.plans, allocations, InMemoryUsageRepository(),
            top_up_repository, self.employees, SilentNotifier(),
        )

        self.requests = InMemoryRequestRepository()
        approvers = ApproverService(
            self.employees, InMemoryProjectRepository(),
            InMemoryDelegationRepository(),
        )
        validator = AIRequestValidator(
            self.plans, seat_repository, allocations)
        self.service = RequestService(
            self.requests, self.employees, approvers, NoAssignments(), validator
        )
        self.fulfilment = FulfilmentService(
            self.requests, self.employees, None, None,
            ai_seats=self.seat_service, top_ups=self.top_up_service,
        )

    def access_request(self, item="ai1"):
        return self.service.submit_request(
            "E101", RequestType.AI_ACCESS, item, "Need the assistant", TODAY
        )

    def increase_request(self, tokens=100_000, item="AI1"):
        return self.service.submit_request(
            "E101", RequestType.AI_TOKEN_INCREASE, item, "Big migration", TODAY,
            tokens=tokens,
        )

    def approve(self, request):
        self.service.approve_request(request.request_id, "E050", TODAY)


class AIAccessRequestTest(AIRequestBase):
    def test_item_is_stored_as_the_plan_id(self):
        self.assertEqual(self.access_request("ai1").item, "AI1")

    def test_unknown_plan_is_refused(self):
        with self.assertRaises(AppError):
            self.access_request("AI9")

    def test_person_who_already_has_access_is_refused(self):
        self.seat_service.grant("AI1", "E101", TODAY)
        with self.assertRaises(AppError):
            self.access_request()

    def test_duplicate_pending_request_is_refused(self):
        self.access_request()
        with self.assertRaises(AppError):
            self.access_request()

    def test_fulfilment_grants_the_seat(self):
        request = self.access_request()
        self.approve(request)
        result = self.fulfilment.fulfil_ai_access_request(
            request.request_id, "A001", TODAY
        )
        self.assertEqual(result.status, RequestStatus.FULFILLED)
        self.assertEqual(self.seat_service.plans_held_by("E101"), ["AI1"])

    def test_pending_request_cannot_be_fulfilled(self):
        request = self.access_request()
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_ai_access_request(
                request.request_id, "A001", TODAY
            )

    def test_non_admin_cannot_fulfil(self):
        request = self.access_request()
        self.approve(request)
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_ai_access_request(
                request.request_id, "E050", TODAY
            )
        self.assertEqual(self.seat_service.plans_held_by("E101"), [])

    def test_a_request_cannot_be_fulfilled_twice(self):
        request = self.access_request()
        self.approve(request)
        self.fulfilment.fulfil_ai_access_request(
            request.request_id, "A001", TODAY)
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_ai_access_request(
                request.request_id, "A001", TODAY
            )


class TokenIncreaseRequestTest(AIRequestBase):
    def setUp(self):
        super().setUp()
        self.seat_service.grant("AI1", "E101", TODAY)

    def test_request_stores_the_token_amount_and_plan(self):
        request = self.increase_request(150_000)
        self.assertEqual(request.tokens, 150_000)
        self.assertEqual(request.item, "AI1")
        self.assertEqual(request.approver_id, "E050")

    def test_missing_or_zero_tokens_are_refused(self):
        for tokens in (None, 0):
            with self.subTest(tokens=tokens):
                with self.assertRaises(AppError):
                    self.increase_request(tokens)

    def test_person_without_a_seat_is_refused(self):
        self.seat_service.revoke("AI1", "E101")
        with self.assertRaises(AppError):
            self.increase_request()

    def test_person_without_a_personal_budget_is_refused(self):
        self.employees.add(make_employee("E102", manager_id="E050"))
        self.seat_service.grant("AI1", "E102", TODAY)
        with self.assertRaises(AppError):
            self.service.submit_request(
                "E102", RequestType.AI_TOKEN_INCREASE, "AI1", "More", TODAY,
                tokens=1_000,
            )

    def test_unknown_plan_is_refused(self):
        with self.assertRaises(AppError):
            self.increase_request(item="AI9")

    def test_approved_increase_unblocks_usage(self):
        self.usage.record_usage("AI1", "E101", "large",
                                150_000, 150_000, TODAY)
        with self.assertRaises(AppError):
            self.usage.record_usage("AI1", "E101", "large", 1, 0, TODAY)
        request = self.increase_request(100_000)
        self.approve(request)
        self.fulfilment.fulfil_token_increase_request(
            request.request_id, "A001", TODAY
        )
        result = self.usage.record_usage(
            "AI1", "E101", "large", 50_000, 0, TODAY)
        self.assertEqual(result.user_used, 350_000)

    def test_the_increase_is_not_more_than_approved(self):
        self.usage.record_usage("AI1", "E101", "large",
                                150_000, 150_000, TODAY)
        request = self.increase_request(10_000)
        self.approve(request)
        self.fulfilment.fulfil_token_increase_request(
            request.request_id, "A001", TODAY
        )
        with self.assertRaises(AppError):
            self.usage.record_usage("AI1", "E101", "large", 10_001, 0, TODAY)

    def test_the_increase_does_not_carry_into_the_next_cycle(self):
        request = self.increase_request(100_000)
        self.approve(request)
        self.fulfilment.fulfil_token_increase_request(
            request.request_id, "A001", TODAY
        )
        with self.assertRaises(AppError):
            self.usage.record_usage(
                "AI1", "E101", "large", 300_001, 0, date(2027, 1, 5)
            )

    def test_pending_increase_cannot_be_fulfilled(self):
        request = self.increase_request()
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_token_increase_request(
                request.request_id, "A001", TODAY
            )

    def test_non_admin_cannot_fulfil(self):
        request = self.increase_request()
        self.approve(request)
        with self.assertRaises(AppError):
            self.fulfilment.fulfil_token_increase_request(
                request.request_id, "E101", TODAY
            )


class HardCapPlanTest(AIRequestBase):
    policy = OveragePolicy.HARD_CAP

    def test_increase_requests_are_refused_for_a_hard_cap_plan(self):
        self.seat_service.grant("AI1", "E101", TODAY)
        with self.assertRaises(AppError):
            self.increase_request()


class TopUpServiceTest(AIRequestBase):
    def test_plan_level_top_up_is_granted(self):
        top_up = self.top_up_service.grant_top_up(
            "AI1", BudgetLevel.PLAN, "anything", 5_000, TODAY
        )
        self.assertEqual(top_up.target_id, "AI1")
        self.assertEqual(top_up.cycle_start, date(2026, 12, 1))

    def test_department_name_is_stored_as_employees_spell_it(self):
        top_up = self.top_up_service.grant_top_up(
            "AI1", BudgetLevel.DEPARTMENT, "engineering", 5_000, TODAY
        )
        self.assertEqual(top_up.target_id, "Engineering")

    def test_unknown_user_is_refused(self):
        with self.assertRaises(AppError):
            self.top_up_service.grant_top_up(
                "AI1", BudgetLevel.USER, "E999", 5_000, TODAY
            )

    def test_unknown_department_is_refused(self):
        with self.assertRaises(AppError):
            self.top_up_service.grant_top_up(
                "AI1", BudgetLevel.DEPARTMENT, "Marketing", 5_000, TODAY
            )

    def test_zero_tokens_are_refused(self):
        with self.assertRaises(AppError):
            self.top_up_service.grant_top_up(
                "AI1", BudgetLevel.PLAN, "AI1", 0, TODAY
            )


class WithoutAIValidatorTest(unittest.TestCase):
    def test_token_increase_stays_unsupported_without_the_validator(self):
        employees = InMemoryEmployeeRepository()
        employees.add(make_employee("E050"))
        employees.add(make_employee("E101", manager_id="E050"))
        service = RequestService(
            InMemoryRequestRepository(), employees,
            ApproverService(
                employees, InMemoryProjectRepository(),
                InMemoryDelegationRepository(),
            ),
            NoAssignments(),
        )
        with self.assertRaises(AppError):
            service.submit_request(
                "E101", RequestType.AI_TOKEN_INCREASE, "AI1", "More", TODAY,
                tokens=1_000,
            )


if __name__ == "__main__":
    unittest.main()
