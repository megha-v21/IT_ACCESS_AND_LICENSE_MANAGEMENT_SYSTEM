import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from exceptions import AppError
from services.usage_import import (
    JsonFileUsageSource, ManualUsageSource, UsageEntry, UsageImportService,
)

DAY = date(2026, 12, 10)


class FakeUsageService:
    """Records calls; refuses anything for employee E999."""

    def __init__(self) -> None:
        self.calls = []

    def record_usage(self, plan_id, employee_id, model, tokens_in, tokens_out, used_on):
        if employee_id == "E999":
            raise AppError("Employee E999 not found.")
        self.calls.append(
            (plan_id, employee_id, tokens_in + tokens_out, used_on))


def record(**changes) -> dict:
    base = {
        "plan_id": "AI1", "employee_id": "E101", "model": "large",
        "tokens_in": 100, "tokens_out": 50, "used_on": "2026-12-10",
    }
    base.update(changes)
    return base


class JsonFileUsageSourceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "usage.json"

    def write(self, content) -> JsonFileUsageSource:
        text = content if isinstance(content, str) else json.dumps(content)
        self.path.write_text(text, encoding="utf-8")
        return JsonFileUsageSource(self.path)

    def test_valid_file_is_read(self):
        entries = self.write([record(), record(employee_id="E102")]).read()
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0].used_on, DAY)
        self.assertEqual(entries[1].employee_id, "E102")

    def test_missing_file_is_refused(self):
        with self.assertRaises(AppError):
            JsonFileUsageSource(self.path).read()

    def test_invalid_json_is_refused(self):
        with self.assertRaises(AppError):
            self.write("{not json").read()

    def test_a_non_list_is_refused(self):
        with self.assertRaises(AppError):
            self.write({"plan_id": "AI1"}).read()

    def test_missing_field_names_the_record(self):
        bad = record()
        del bad["model"]
        with self.assertRaises(AppError) as error:
            self.write([record(), bad]).read()
        self.assertIn("Record 2", str(error.exception))

    def test_bad_date_names_the_record(self):
        with self.assertRaises(AppError) as error:
            self.write([record(used_on="10/12/2026")]).read()
        self.assertIn("Record 1", str(error.exception))

    def test_token_counts_must_be_whole_numbers(self):
        for bad in ("100", 1.5, True):
            with self.subTest(value=bad):
                with self.assertRaises(AppError):
                    self.write([record(tokens_in=bad)]).read()


class UsageImportServiceTest(unittest.TestCase):
    def test_every_valid_entry_is_recorded(self):
        fake = FakeUsageService()
        entries = [
            UsageEntry("AI1", "E101", "large", 10, 5, DAY),
            UsageEntry("AI1", "E102", "large", 20, 5, DAY),
        ]
        report = UsageImportService(fake).import_from(
            ManualUsageSource(entries))
        self.assertEqual(report.imported, 2)
        self.assertEqual(report.failures, [])
        self.assertEqual(fake.calls[1], ("AI1", "E102", 25, DAY))

    def test_a_refused_entry_is_reported_and_the_rest_still_import(self):
        fake = FakeUsageService()
        entries = [
            UsageEntry("AI1", "E101", "large", 10, 5, DAY),
            UsageEntry("AI1", "E999", "large", 10, 5, DAY),
            UsageEntry("AI1", "E102", "large", 10, 5, DAY),
        ]
        report = UsageImportService(fake).import_from(
            ManualUsageSource(entries))
        self.assertEqual(report.imported, 2)
        self.assertEqual(len(report.failures), 1)
        self.assertIn("Record 2", report.failures[0])

    def test_an_empty_source_imports_nothing(self):
        report = UsageImportService(FakeUsageService()).import_from(
            ManualUsageSource([])
        )
        self.assertEqual(report.imported, 0)


if __name__ == "__main__":
    unittest.main()
