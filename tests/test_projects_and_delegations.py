import tempfile
import unittest
from datetime import date
from pathlib import Path

from exceptions import AppError
from models.delegation import Delegation
from models.project import Project
from repositories.delegation_repository import InMemoryDelegationRepository
from repositories.json_delegation_repository import JsonDelegationRepository
from repositories.json_project_repository import JsonProjectRepository
from repositories.project_repository import InMemoryProjectRepository


def make_delegation(start=date(2026, 12, 20), end=date(2026, 12, 31)) -> Delegation:
    return Delegation("E050", "E060", start, end)


class DelegationRuleTest(unittest.TestCase):
    def test_active_on_both_boundary_days(self):
        delegation = make_delegation()
        self.assertTrue(delegation.is_active_on(date(2026, 12, 20)))
        self.assertTrue(delegation.is_active_on(date(2026, 12, 31)))

    def test_not_active_outside_the_dates(self):
        delegation = make_delegation()
        self.assertFalse(delegation.is_active_on(date(2026, 12, 19)))
        self.assertFalse(delegation.is_active_on(date(2027, 1, 1)))


class InMemoryRepositoriesTest(unittest.TestCase):
    def test_project_can_be_added_and_fetched(self):
        repository = InMemoryProjectRepository()
        repository.add(Project("P-ALPHA", "Alpha", "E050"))
        self.assertEqual(repository.get("P-ALPHA").manager_id, "E050")

    def test_duplicate_project_is_refused(self):
        repository = InMemoryProjectRepository()
        repository.add(Project("P-ALPHA", "Alpha", "E050"))
        with self.assertRaises(AppError):
            repository.add(Project("P-ALPHA", "Other", "E051"))

    def test_active_delegation_is_found(self):
        repository = InMemoryDelegationRepository()
        repository.add(make_delegation())
        found = repository.active_for("E050", date(2026, 12, 23))
        self.assertEqual(found.delegate_id, "E060")

    def test_no_delegation_outside_its_dates(self):
        repository = InMemoryDelegationRepository()
        repository.add(make_delegation())
        self.assertIsNone(repository.active_for("E050", date(2027, 2, 1)))

    def test_no_delegation_for_another_approver(self):
        repository = InMemoryDelegationRepository()
        repository.add(make_delegation())
        self.assertIsNone(repository.active_for("E077", date(2026, 12, 23)))

    def test_latest_delegation_wins_when_two_overlap(self):
        repository = InMemoryDelegationRepository()
        repository.add(make_delegation())
        repository.add(Delegation("E050", "E070", date(
            2026, 12, 22), date(2026, 12, 25)))
        found = repository.active_for("E050", date(2026, 12, 23))
        self.assertEqual(found.delegate_id, "E070")


class JsonRepositoriesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_project_survives_reload(self):
        path = self.folder / "projects.json"
        JsonProjectRepository(path).add(Project("P-ALPHA", "Alpha", "E050"))
        self.assertEqual(
            JsonProjectRepository(path).get("P-ALPHA"),
            Project("P-ALPHA", "Alpha", "E050"),
        )

    def test_delegation_survives_reload(self):
        path = self.folder / "delegations.json"
        JsonDelegationRepository(path).add(make_delegation())
        found = JsonDelegationRepository(
            path).active_for("E050", date(2026, 12, 23))
        self.assertEqual(found, make_delegation())


if __name__ == "__main__":
    unittest.main()
