import tempfile
import unittest
from pathlib import Path

from exceptions import AppError
from models.ai_plan import OveragePolicy, PlanType
from repositories.ai_plan_repository import InMemoryAIPlanRepository
from repositories.json_ai_plan_repository import JsonAIPlanRepository
from services.ai_plan_service import AIPlanService


def valid_args(**changes):
    args = dict(
        plan_id="ai1", provider="AssistantCo Team",
        plan_type=PlanType.HYBRID, monthly_token_budget=5_000_000,
        cost_per_1k_tokens=0.02, seat_cost=1500,
        overage_policy=OveragePolicy.TOP_UP_REQUIRED, billing_day=1,
    )
    args.update(changes)
    return args


class AIPlanServiceTest(unittest.TestCase):
    def setUp(self):
        self.service = AIPlanService(InMemoryAIPlanRepository())

    def test_plan_is_added_with_a_capitalised_id(self):
        plan = self.service.add_plan(**valid_args())
        self.assertEqual(plan.plan_id, "AI1")
        self.assertEqual(self.service.get_plan(
            "ai1").provider, "AssistantCo Team")

    def test_duplicate_plan_is_refused(self):
        self.service.add_plan(**valid_args())
        with self.assertRaises(AppError):
            self.service.add_plan(**valid_args(plan_id="AI1"))

    def test_blank_provider_is_refused(self):
        with self.assertRaises(AppError):
            self.service.add_plan(**valid_args(provider="  "))

    def test_budget_must_be_positive(self):
        with self.assertRaises(AppError):
            self.service.add_plan(**valid_args(monthly_token_budget=0))

    def test_negative_costs_are_refused(self):
        with self.assertRaises(AppError):
            self.service.add_plan(**valid_args(seat_cost=-1))
        with self.assertRaises(AppError):
            self.service.add_plan(**valid_args(cost_per_1k_tokens=-0.5))

    def test_billing_day_must_be_between_1_and_28(self):
        for day in (0, 29):
            with self.subTest(day=day):
                with self.assertRaises(AppError):
                    self.service.add_plan(**valid_args(billing_day=day))

    def test_seat_based_plan_needs_a_seat_cost(self):
        with self.assertRaises(AppError):
            self.service.add_plan(
                **valid_args(plan_type=PlanType.SEAT_BASED, seat_cost=0)
            )

    def test_usage_based_plan_needs_a_token_price(self):
        with self.assertRaises(AppError):
            self.service.add_plan(
                **valid_args(plan_type=PlanType.USAGE_BASED, cost_per_1k_tokens=0)
            )

    def test_hybrid_plan_needs_both_prices(self):
        with self.assertRaises(AppError):
            self.service.add_plan(**valid_args(seat_cost=0))

    def test_unknown_plan_is_refused(self):
        with self.assertRaises(AppError):
            self.service.get_plan("AI9")

    def test_refused_plan_is_not_stored(self):
        with self.assertRaises(AppError):
            self.service.add_plan(**valid_args(billing_day=40))
        self.assertEqual(self.service.list_plans(), [])


class JsonAIPlanRepositoryTest(unittest.TestCase):
    def test_plan_survives_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ai_plans.json"
            first = AIPlanService(JsonAIPlanRepository(path))
            added = first.add_plan(**valid_args())
            second = AIPlanService(JsonAIPlanRepository(path))
            self.assertEqual(second.get_plan("AI1"), added)


if __name__ == "__main__":
    unittest.main()
