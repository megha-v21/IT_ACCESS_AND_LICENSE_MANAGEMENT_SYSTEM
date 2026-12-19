from exceptions import AppError
from models.employee import Employee, Role
from repositories.employee_repository import IEmployeeRepository
from utils.security import hash_password


class EmployeeService:
    def __init__(self, repository: IEmployeeRepository):
        self._repository = repository

    def add_employee(
            self,
            employee_id: str,
            name: str,
            department: str,
            role: Role,
            password: str,
            manager_id: str | None = None
    ) -> Employee:
        employee_id = employee_id.strip()
        name = name.strip()
        department = department.strip()

        if not employee_id or not name or not department or not password:
            raise AppError(
                "Employee ID, name, department, and password are required.")
        if self._repository.get(employee_id):
            raise AppError(f"Employee with ID {employee_id} already exists.")

        employee = Employee(
            employee_id=employee_id,
            name=name,
            department=department,
            role=role,
            password_hash=hash_password(password),
            manager_id=manager_id,
        )

        self._repository.add(employee)
        return employee

    def list_employees(self) -> list[Employee]:
        return self._repository.list_all()
