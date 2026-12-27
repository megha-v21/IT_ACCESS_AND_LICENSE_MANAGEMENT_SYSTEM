import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from models.asset import Asset, AssetStatus, AssetType
from models.employee import Employee, Role
from models.insights import InsightCategory, InsightData, InsightQuestion
from models.license import License
from repositories.asset_repository import InMemoryAssetRepository
from services.asset_service import AssetService
from services.insight_service import InsightService
from services.rule_based_insights import RuleBasedInsightProvider

TODAY = date(2026, 12, 26)


def make_asset(serial="L1", asset_type=AssetType.LAPTOP, purchase=date(2025, 1, 1),
               warranty=date(2030, 1, 1), status=AssetStatus.AVAILABLE, repairs=0):
    asset = Asset(serial, asset_type, "Model X", purchase, warranty, status)
    asset.repair_count = repairs
    return asset


def make_license(license_id="LIC1", name="Office", total=10, used=4,
                 expiry=date(2027, 12, 31), cost=12000):
    return License(license_id, name, total, expiry, cost,
                   [f"E{i}" for i in range(used)])


def make_employee(employee_id, name, department):
    return Employee(
        employee_id=employee_id, name=name, department=department,
        role=Role.EMPLOYEE, password_hash="unused", manager_id=None,
    )


def assignment(employee_id, serial):
    return SimpleNamespace(employee_id=employee_id, serial_number=serial)


def snapshot(assets=(), licenses=(), assignments=(), employees=()):
    return InsightData(
        TODAY, list(assets), list(licenses), list(assignments),
        {e.employee_id: e for e in employees},
    )


class UnusedLicenseTest(unittest.TestCase):
    def setUp(self):
        self.provider = RuleBasedInsightProvider()

    def insights(self, *licenses, category=InsightCategory.LICENSE):
        found = self.provider.insights(snapshot(licenses=licenses))
        return [i for i in found if i.category == category]

    def test_underused_license_is_flagged_with_monthly_cost(self):
        found = self.insights(make_license(total=10, used=4))
        self.assertEqual(len(found), 1)
        self.assertIn("4 of 10", found[0].message)
        self.assertIn("600.00", found[0].message)  # 6 seats x 100 a month

    def test_exactly_half_used_is_not_flagged(self):
        self.assertEqual(self.insights(make_license(total=10, used=5)), [])

    def test_fully_used_license_is_not_flagged(self):
        self.assertEqual(self.insights(make_license(total=10, used=10)), [])

    def test_expired_license_is_not_flagged(self):
        expired = make_license(expiry=TODAY - timedelta(days=1))
        self.assertEqual(self.insights(expired), [])


class AssetReplacementTest(unittest.TestCase):
    def setUp(self):
        self.provider = RuleBasedInsightProvider()

    def flagged(self, *assets):
        found = self.provider.insights(snapshot(assets=assets))
        return [i.subject for i in found if i.category == InsightCategory.ASSET]

    def test_old_asset_is_flagged(self):
        old = make_asset("OLD", purchase=date(2021, 12, 26))
        self.assertEqual(self.flagged(old), ["OLD"])

    def test_new_asset_is_not_flagged(self):
        self.assertEqual(self.flagged(make_asset(
            "NEW", purchase=date(2023, 12, 26))), [])

    def test_asset_repaired_too_often_is_flagged(self):
        self.assertEqual(self.flagged(make_asset("R3", repairs=3)), ["R3"])

    def test_two_repairs_is_still_acceptable(self):
        self.assertEqual(self.flagged(make_asset("R2", repairs=2)), [])

    def test_retired_assets_are_ignored(self):
        retired = make_asset("OLD", purchase=date(
            2015, 1, 1), status=AssetStatus.RETIRED)
        self.assertEqual(self.flagged(retired), [])

    def test_message_gives_the_reason(self):
        old = make_asset("OLD", purchase=date(2021, 12, 26))
        found = self.provider.insights(snapshot(assets=[old]))
        self.assertIn("5 years old", found[0].message)


class CostSuggestionTest(unittest.TestCase):
    def setUp(self):
        self.provider = RuleBasedInsightProvider()

    def costs(self, *licenses):
        found = self.provider.insights(snapshot(licenses=licenses))
        return [i for i in found if i.category == InsightCategory.COST]

    def test_seat_reduction_is_suggested(self):
        found = self.costs(make_license(total=10, used=4))
        self.assertEqual(len(found), 1)
        self.assertIn("from 10 to 4 seats", found[0].message)
        self.assertIn("600.00", found[0].message)

    def test_duplicate_licenses_are_flagged(self):
        found = self.costs(
            make_license("LIC1", "Office", used=10), make_license("LIC2", "office", used=10))
        self.assertEqual(len(found), 1)
        self.assertIn("same software", found[0].message)

    def test_overlapping_tools_are_flagged(self):
        found = self.costs(
            make_license("LIC1", "Slack", used=10), make_license("LIC2", "Zoom", used=10))
        self.assertEqual(len(found), 1)
        self.assertIn("overlap", found[0].message)

    def test_one_tool_in_a_group_is_fine(self):
        self.assertEqual(self.costs(
            make_license("LIC1", "Slack", used=10)), [])


class RiskSummaryTest(unittest.TestCase):
    def setUp(self):
        self.provider = RuleBasedInsightProvider()

    def summary(self, assets=(), licenses=()):
        return self.provider.risk_summary(snapshot(assets=assets, licenses=licenses))

    def test_document_example(self):
        assets = [
            make_asset("L1", warranty=TODAY + timedelta(days=5)),
            make_asset("L2", warranty=TODAY + timedelta(days=10)),
            make_asset("L3", warranty=TODAY + timedelta(days=15)),
            make_asset("L4", warranty=TODAY + timedelta(days=16)),
            make_asset("M1", AssetType.MONITOR,
                       warranty=TODAY - timedelta(days=1)),
        ]
        licenses = [
            make_license("LIC1", "A", total=2, used=3),
            make_license("LIC2", "B", total=1, used=2),
        ]
        self.assertEqual(
            self.summary(assets, licenses),
            "Three laptop warranties expire within 15 days, "
            "and two licenses are over-allocated.",
        )

    def test_single_item_wording(self):
        asset = make_asset("L1", warranty=TODAY + timedelta(days=3))
        self.assertEqual(
            self.summary([asset]), "One laptop warranty expires within 15 days.")

    def test_two_asset_types(self):
        assets = [
            make_asset("L1", warranty=TODAY + timedelta(days=3)),
            make_asset("M1", AssetType.MONITOR,
                       warranty=TODAY + timedelta(days=4)),
            make_asset("M2", AssetType.MONITOR,
                       warranty=TODAY + timedelta(days=5)),
        ]
        self.assertEqual(
            self.summary(assets),
            "One laptop warranty expires within 15 days, "
            "and two monitor warranties expire within 15 days.",
        )

    def test_expired_license(self):
        expired = make_license(expiry=TODAY - timedelta(days=1))
        self.assertEqual(self.summary(
            licenses=[expired]), "One license has expired.")

    def test_no_risks(self):
        text = self.summary([make_asset()], [make_license(used=10)])
        self.assertTrue(text.startswith("No risks found"))


class QuestionTest(unittest.TestCase):
    def setUp(self):
        self.provider = RuleBasedInsightProvider()
        self.employees = [
            make_employee("E1", "Alice", "Sales"),
            make_employee("E2", "Bob", "Sales"),
            make_employee("E3", "Cara", "IT"),
        ]

    def ask(self, question, **kwargs):
        return self.provider.answer(question, snapshot(employees=self.employees, **kwargs))

    def test_most_assets(self):
        assets = [make_asset("L1"), make_asset(
            "M1", AssetType.MONITOR), make_asset("L2")]
        assignments = [assignment("E1", "L1"), assignment(
            "E1", "M1"), assignment("E2", "L2")]
        answer = self.ask(InsightQuestion.MOST_ASSETS,
                          assets=assets, assignments=assignments)
        self.assertIn("Alice", answer)
        self.assertIn("(2)", answer)

    def test_most_assets_with_nothing_assigned(self):
        self.assertIn("No assets", self.ask(InsightQuestion.MOST_ASSETS))

    def test_lowest_utilization(self):
        licenses = [make_license("LIC1", "A", used=4),
                    make_license("LIC2", "B", used=2)]
        answer = self.ask(InsightQuestion.LOWEST_UTILIZATION,
                          licenses=licenses)
        self.assertIn("LIC2", answer)
        self.assertNotIn("LIC1", answer)

    def test_department_with_most_laptops(self):
        assets = [make_asset("L1"), make_asset("L2"), make_asset("L3"),
                  make_asset("M1", AssetType.MONITOR)]
        assignments = [assignment("E1", "L1"), assignment("E2", "L2"),
                       assignment("E3", "L3"), assignment("E3", "M1")]
        answer = self.ask(
            InsightQuestion.MOST_LAPTOPS_DEPARTMENT, assets=assets, assignments=assignments)
        self.assertEqual(answer, "Most laptops (2): Sales.")

    def test_expiring_this_month(self):
        assets = [
            make_asset("A-DEC", warranty=date(2026, 12, 30)),
            make_asset("A-JAN", warranty=date(2027, 1, 5)),
        ]
        licenses = [
            make_license("LIC-DEC", expiry=date(2026, 12, 31)),
            make_license("LIC-PAST", expiry=date(2026, 12, 10)),
        ]
        answer = self.ask(
            InsightQuestion.EXPIRING_THIS_MONTH, assets=assets, licenses=licenses)
        self.assertIn("A-DEC", answer)
        self.assertIn("LIC-DEC", answer)
        self.assertNotIn("A-JAN", answer)
        self.assertNotIn("LIC-PAST", answer)

    def test_nothing_expiring(self):
        self.assertIn("Nothing", self.ask(InsightQuestion.EXPIRING_THIS_MONTH))


class InsightServiceTest(unittest.TestCase):
    def test_service_builds_the_snapshot_and_asks_the_provider(self):
        employees = {"E1": make_employee("E1", "Alice", "Sales")}
        service = InsightService(
            RuleBasedInsightProvider(),
            SimpleNamespace(list_assets=lambda: [make_asset("L1")]),
            SimpleNamespace(list_licenses=lambda: [make_license(used=2)]),
            SimpleNamespace(active_assignments=lambda: [
                            assignment("E1", "L1")]),
            SimpleNamespace(list_all=lambda: list(employees.values())),
        )
        self.assertIn("Alice", service.ask(InsightQuestion.MOST_ASSETS, TODAY))
        self.assertTrue(service.get_insights(TODAY))
        self.assertIn(InsightQuestion.MOST_ASSETS, service.questions())


class RepairCountTest(unittest.TestCase):
    def test_each_trip_to_repair_is_counted(self):
        repository = InMemoryAssetRepository()
        service = AssetService(repository)
        service.add_asset("L1", AssetType.LAPTOP, "Model X",
                          date(2025, 1, 1), date(2030, 1, 1))
        service.send_for_repair("L1")
        service.mark_repair_complete("L1")
        service.send_for_repair("L1")
        self.assertEqual(service.get_asset("L1").repair_count, 2)


if __name__ == "__main__":
    unittest.main()
