from abc import ABC, abstractmethod

from models.assignment import Assignment


class IAssignmentRepository(ABC):
    @abstractmethod
    def add(self, assignment: Assignment) -> None:
        """Store a new assignment."""

    @abstractmethod
    def update(self, assignment: Assignment) -> None:
        """Save changes to an existing assignment."""

    @abstractmethod
    def list_all(self) -> list[Assignment]:
        """Return all assignments, oldest first."""


class InMemoryAssignmentRepository(IAssignmentRepository):
    def __init__(self) -> None:
        self._assignments: list[Assignment] = []

    def add(self, assignment: Assignment) -> None:
        self._assignments.append(assignment)

    def update(self, assignment: Assignment) -> None:
        for index, existing in enumerate(self._assignments):
            if (
                existing.serial_number == assignment.serial_number
                and existing.employee_id == assignment.employee_id
                and existing.assigned_date == assignment.assigned_date
            ):
                self._assignments[index] = assignment
                return

    def list_all(self) -> list[Assignment]:
        return list(self._assignments)
