import unittest
from datetime import date
from types import SimpleNamespace

from models.ai_seat import AISeat
from models.claim import ClaimStatus
from models.employee import Employee, Role
from models.insights import InsightCategory, InsightData, InsightQuestion
from models.request import RequestStatus
from models.token_usage import TokenUsage
from services.insight_service import InsightService
from services.rule_based_insights import RuleBasedInsightProvider

TODAY = date(2026, 12, 26)


def employee(employee_id, name, department):
    return Employee(
        employee_id=employee_id, name=name, department=department,
        role=Role.EMPLOYEE, password_hash="unused", manager_id=None,
    )


def plan(plan_id="AI1", budget=100000, per_1k=2.0, seat_cost=100.0, provider="Acme"):
    return SimpleNamespace(
        plan_id=plan_id, provider=provider, monthly_token_budget=budget,
        cost_per_1k_tokens=per_1k, seat_cost=seat_cost, billing_day=1)


def usage(employee_id, tokens, day=date(2026, 12, 5), plan_id="AI1"):
    return TokenUsage(plan_id, employee_id, "model", tokens, 0, day)


def seat(employee_id, granted=date(2026, 11, 1), plan_id="AI1"):
    return AISeat(plan_id, employee_id, granted)


def request(approver, status=RequestStatus.PENDING_APPROVAL,
            created=date(2026, 12, 1), decided=None):
    return SimpleNamespace(
        approver_id=approver, status=status, created_on=created, decided_on=decided)


def claim(vendor="ShopCo", employee_id="E1", status=ClaimStatus.SUBMITTED,
          submitted=date(2026, 12, 10), amount=1000, approver_id="E50",
          decided=None, paid=None, approved=None):
    return SimpleNamespace(
        vendor=vendor, employee_id=employee_id, status=status, submitted_on=submitted,
        amount=amount, approver_id=approver_id, decided_on=decided, paid_on=paid,
        approved_amount=approved)


def snapshot(employees=(), **kwargs):
    return InsightData(
        TODAY, [], [], [], {e.employee_id: e for e in employees}, **kwargs)


class OperationsBase(unittest.TestCase):
    def setUp(self):
        self.provider = RuleBasedInsightProvider()
        self.people = [
            employee("E1", "Alice", "Sales"),
            employee("E2", "Bob", "IT"),
            employee("E3", "Cara", "IT"),
            employee("E50", "Manager", "Ops"),
            employee("E60", "Other", "Ops"),
        ]

    def messages(self, category, **kwargs):
        data = snapshot(self.people, **kwargs)
        return [i.message for i in self.provider.insights(data) if i.category == category]

    def answer(self, question, **kwargs):
        return self.provider.answer(question, snapshot(self.people, **kwargs))


class AISpendTest(OperationsBase):
    def test_spend_by_department_and_user(self):
        found = self.messages(
            InsightCategory.AI, plans=[plan()],
            usages=[usage("E1", 10000), usage("E2", 5000)],
            seats=[seat("E1"), seat("E2")])
        department = next(m for m in found if m.startswith(
            "AI spend by department"))
        self.assertIn("Sales 120.00, IT 110.00", department)
        users = next(m for m in found if m.startswith("Top AI spenders"))
        self.assertIn("Alice (E1) 120.00", users)

    def test_top_users_share_of_the_budget(self):
        found = self.messages(
            InsightCategory.AI, plans=[plan()],
            usages=[usage("E1", 10000), usage("E2", 5000)])
        share = next(m for m in found if "of the monthly token budget" in m)
        self.assertIn("used 15%", share)
        self.assertIn("Alice (E1) 10%", share)

    def test_plans_are_ranked_by_cost_per_active_user(self):
        found = self.messages(
            InsightCategory.AI,
            plans=[plan("AI1"), plan("AI2", per_1k=1.0, seat_cost=10.0)],
            usages=[usage("E1", 10000), usage("E2", 5000),
                    usage("E1", 1000, plan_id="AI2")],
            seats=[seat("E1"), seat("E2"), seat("E1", plan_id="AI2")])
        first = next(m for m in found if m.startswith("#1"))
        second = next(m for m in found if m.startswith("#2"))
        self.assertIn("AI1", first)
        self.assertIn("115.00", first)
        self.assertIn("AI2", second)
        self.assertIn("11.00", second)

    def test_plan_with_seats_but_no_active_users_is_flagged(self):
        found = self.messages(InsightCategory.AI, plans=[
                              plan()], seats=[seat("E1")])
        self.assertTrue(any("no active users" in m for m in found))

    def test_forecast_over_budget_is_flagged(self):
        found = self.messages(
            InsightCategory.AI, plans=[plan()], usages=[usage("E1", 90000)])
        message = next(m for m in found if "is forecast to use" in m)
        self.assertIn("107308 of 100000", message)

    def test_forecast_within_budget_is_not_flagged(self):
        found = self.messages(
            InsightCategory.AI, plans=[plan()], usages=[usage("E1", 10000)])
        self.assertFalse(any("is forecast" in m for m in found))

    def test_usage_from_an_earlier_cycle_is_ignored(self):
        found = self.messages(
            InsightCategory.AI, plans=[plan()],
            usages=[usage("E1", 500000, day=date(2026, 11, 20))])
        self.assertEqual(found, [])


class ApprovalInsightTest(OperationsBase):
    def requests(self):
        return [
            request("E50"), request("E50"), request("E50"), request("E60"),
            request("E50", RequestStatus.APPROVED, date(
                2026, 12, 1), date(2026, 12, 11)),
            request("E50", RequestStatus.REJECTED, date(
                2026, 12, 2), date(2026, 12, 8)),
            request("E60", RequestStatus.APPROVED, date(
                2026, 12, 1), date(2026, 12, 3)),
        ]

    def test_most_pending_and_slowest_approver(self):
        found = self.messages(InsightCategory.APPROVAL,
                              requests=self.requests())
        pending = next(m for m in found if m.startswith("Most pending"))
        self.assertIn("(3)", pending)
        self.assertIn("Manager (E50)", pending)
        slowest = next(m for m in found if m.startswith("Slowest"))
        self.assertIn("Manager (E50)", slowest)
        self.assertIn("8.0 days", slowest)

    def test_pending_claims_count_too(self):
        found = self.messages(
            InsightCategory.APPROVAL, claims=[claim(), claim(receipt := "x")])
        self.assertTrue(any("Most pending approvals (2)" in m for m in found))

    def test_nothing_pending_gives_no_pending_insight(self):
        found = self.messages(InsightCategory.APPROVAL, requests=[])
        self.assertEqual(found, [])


class RepeatedVendorTest(OperationsBase):
    def test_vendor_claimed_repeatedly_is_flagged(self):
        claims = [
            claim("ShopCo", "E1"), claim(
                "shopco", "E2"), claim("ShopCo", "E1"),
            claim("OtherCo"), claim("OtherCo"),
        ]
        found = self.messages(InsightCategory.CLAIM, claims=claims)
        self.assertEqual(len(found), 1)
        self.assertIn(
            "ShopCo appears in 3 claims from 2 employee(s)", found[0])
        self.assertIn("total 3000", found[0])

    def test_rejected_and_old_claims_do_not_count(self):
        claims = [
            claim("ShopCo"), claim("ShopCo"),
            claim("ShopCo", status=ClaimStatus.REJECTED),
            claim("ShopCo", submitted=date(2026, 6, 1)),
        ]
        self.assertEqual(self.messages(
            InsightCategory.CLAIM, claims=claims), [])


class OperationsQuestionTest(OperationsBase):
    def test_team_with_most_ai_tokens_this_month(self):
        answer = self.answer(
            InsightQuestion.MOST_AI_TOKENS_TEAM, plans=[plan()],
            usages=[usage("E1", 10000), usage("E2", 5000),
                    usage("E2", 999999, day=date(2026, 11, 3))])
        self.assertEqual(answer, "Most AI tokens this month (10000): Sales.")

    def test_no_ai_usage_this_month(self):
        self.assertIn("No AI tokens", self.answer(
            InsightQuestion.MOST_AI_TOKENS_TEAM))

    def test_most_pending_approvals(self):
        requests = [request("E50"), request(
            "E50"), request("E50"), request("E60")]
        self.assertEqual(
            self.answer(InsightQuestion.MOST_PENDING_APPROVALS,
                        requests=requests),
            "Most pending approvals (3): Manager (E50).")

    def test_nothing_pending(self):
        self.assertIn("Nothing", self.answer(
            InsightQuestion.MOST_PENDING_APPROVALS))

    def test_idle_ai_seats(self):
        seats = [
            seat("E1", date(2026, 10, 1)),
            seat("E2", date(2026, 10, 1)),
            seat("E3", date(2026, 12, 20)),
        ]
        answer = self.answer(
            InsightQuestion.IDLE_AI_SEATS, seats=seats,
            usages=[usage("E2", 100, day=date(2026, 12, 20))])
        self.assertIn("Alice (E1)", answer)
        self.assertIn("86 days", answer)
        self.assertNotIn("Bob", answer)
        self.assertNotIn("Cara", answer)

    def test_no_idle_seats(self):
        answer = self.answer(
            InsightQuestion.IDLE_AI_SEATS, seats=[seat("E1", date(2026, 12, 20))])
        self.assertIn("Every AI seat", answer)

    def test_reimbursed_this_quarter(self):
        claims = [
            claim(status=ClaimStatus.PAID, paid=date(
                2026, 11, 5), approved=800),
            claim(status=ClaimStatus.PAID, paid=date(2026, 9, 30), amount=500),
            claim(status=ClaimStatus.SUBMITTED),
        ]
        self.assertEqual(
            self.answer(InsightQuestion.REIMBURSED_THIS_QUARTER,
                        claims=claims),
            "Reimbursed in Q4 2026: 800 across 1 paid claim(s).")


class InsightServiceExtrasTest(unittest.TestCase):
    def test_service_collects_the_ai_and_claim_data(self):
        people = [employee("E1", "Alice", "Sales")]
        paid = claim(status=ClaimStatus.PAID,
                     paid=date(2026, 12, 1), amount=300)
        service = InsightService(
            RuleBasedInsightProvider(),
            SimpleNamespace(list_assets=lambda: []),
            SimpleNamespace(list_licenses=lambda: []),
            SimpleNamespace(active_assignments=lambda: []),
            SimpleNamespace(list_all=lambda: people),
            plans=SimpleNamespace(list_plans=lambda: [plan()]),
            usages=SimpleNamespace(list_for_plan=lambda plan_id: [
                                   usage("E1", 10000)]),
            seats=SimpleNamespace(list_all=lambda: []),
            requests=SimpleNamespace(list_all=lambda: []),
            claims=SimpleNamespace(list_all=lambda: [paid]),
        )
        self.assertIn("Sales", service.ask(
            InsightQuestion.MOST_AI_TOKENS_TEAM, TODAY))
        self.assertIn("300", service.ask(
            InsightQuestion.REIMBURSED_THIS_QUARTER, TODAY))
        self.assertTrue(service.get_insights(TODAY))


if __name__ == "__main__":
    unittest.main()
