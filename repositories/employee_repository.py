from abc import ABC, abstractmethod
from models.employee import Employee


class IEmployeeRepository(ABC):
    @abstractmethod
    def add(self, employee: Employee) -> None:
        """Add a new employee to the repository."""

    @abstractmethod
    def get(self, employee_id: str) -> Employee | None:
        """Retrieve an employee by ID, or none if not found."""

    @abstractmethod
    def list_all(self) -> list[Employee]:
        """Return all employees."""


class InMemoryEmployeeRepository(IEmployeeRepository):
    def __init__(self) -> None:
        self._employees: dict[str, Employee] = {}

    def add(self, employee: Employee) -> None:
        self._employees[employee.employee_id] = employee

    def get(self, employee_id: str) -> Employee | None:
        return self._employees.get(employee_id)

    def list_all(self) -> list[Employee]:
        return list(self._employees.values())
