from pathlib import Path

from models.employee import Employee, EmployeeStatus, Role
from repositories.employee_repository import InMemoryEmployeeRepository
from repositories.json_store import JsonFileStore


def employee_to_dict(employee: Employee) -> dict:
    return {
        "employee_id": employee.employee_id,
        "name": employee.name,
        "department": employee.department,
        "role": employee.role.value,
        "password_hash": employee.password_hash,
        "manager_id": employee.manager_id,
        "status": employee.status.value,
        "project_id": employee.project_id,
    }


def employee_from_dict(data: dict) -> Employee:
    return Employee(
        employee_id=data["employee_id"],
        name=data["name"],
        department=data["department"],
        role=Role(data["role"]),
        password_hash=data["password_hash"],
        manager_id=data.get("manager_id"),
        status=EmployeeStatus(data["status"]),
        project_id=data.get("project_id"),
    )


class JsonEmployeeRepository(InMemoryEmployeeRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        for record in self._store.load():
            employee = employee_from_dict(record)
            self._employees[employee.employee_id] = employee

    def add(self, employee: Employee) -> None:
        super().add(employee)
        self._save()

    def update(self, employee: Employee) -> None:
        super().update(employee)
        self._save()

    def _save(self) -> None:
        self._store.save([employee_to_dict(e)
                         for e in self._employees.values()])
