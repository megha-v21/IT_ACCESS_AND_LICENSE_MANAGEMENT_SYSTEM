from datetime import date
from pathlib import Path

from models.assignment import Assignment, ReturnCondition
from repositories.assignment_repository import InMemoryAssignmentRepository
from repositories.json_store import JsonFileStore


def assignment_to_dict(assignment: Assignment) -> dict:
    return {
        "serial_number": assignment.serial_number,
        "employee_id": assignment.employee_id,
        "assigned_date": assignment.assigned_date.isoformat(),
        "returned_date": (
            assignment.returned_date.isoformat() if assignment.returned_date else None
        ),
        "return_condition": (
            assignment.return_condition.value if assignment.return_condition else None
        ),
        "due_back_on": (
            assignment.due_back_on.isoformat() if assignment.due_back_on else None),
    }


def assignment_from_dict(data: dict) -> Assignment:
    returned = data.get("returned_date")
    condition = data.get("return_condition")
    return Assignment(
        serial_number=data["serial_number"],
        employee_id=data["employee_id"],
        assigned_date=date.fromisoformat(data["assigned_date"]),
        returned_date=date.fromisoformat(returned) if returned else None,
        return_condition=ReturnCondition(condition) if condition else None,
        due_back_on=(
            date.fromisoformat(data["due_back_on"])
            if data.get("due_back_on") else None),
    )


class JsonAssignmentRepository(InMemoryAssignmentRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        for record in self._store.load():
            self._assignments.append(assignment_from_dict(record))

    def add(self, assignment: Assignment) -> None:
        super().add(assignment)
        self._save()

    def update(self, assignment: Assignment) -> None:
        super().update(assignment)
        self._save()

    def _save(self) -> None:
        self._store.save([assignment_to_dict(a) for a in self._assignments])
