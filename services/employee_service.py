from exceptions import AppError
from models.employee import Employee, EmployeeStatus, Role
from repositories.employee_repository import IEmployeeRepository
from utils.security import hash_password


class EmployeeService:
    def __init__(self, repository: IEmployeeRepository) -> None:
        self._repository = repository

    def add_employee(
        self,
        employee_id: str,
        name: str,
        department: str,
        role: Role,
        password: str,
        manager_id: str | None = None,
    ) -> Employee:
        employee_id = employee_id.strip()
        name = name.strip()
        department = department.strip()

        if not employee_id or not name or not department or not password:
            raise AppError("Employee ID, name, department, and password are required.")
        if self._repository.get(employee_id) is not None:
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

    def get_employee(self, employee_id: str) -> Employee:
        employee = self._repository.get(employee_id.strip())
        if employee is None:
            raise AppError(f"Employee {employee_id.strip()} not found.")
        return employee

    def list_employees(self) -> list[Employee]:
        return self._repository.list_all()

    def update_employee(
        self,
        employee_id: str,
        name: str | None = None,
        department: str | None = None,
    ) -> Employee:
        employee = self.get_employee(employee_id)
        if name is not None:
            name = name.strip()
            if not name:
                raise AppError("Name cannot be blank.")
            employee.name = name
        if department is not None:
            department = department.strip()
            if not department:
                raise AppError("Department cannot be blank.")
            employee.department = department
        self._repository.update(employee)
        return employee

    def set_reporting_line(
        self, employee_id: str, manager_id: str | None, project_id: str | None
    ) -> Employee:
        employee = self.get_employee(employee_id)
        if manager_id:
            manager = self.get_employee(manager_id)
            if manager.employee_id == employee.employee_id:
                raise AppError("An employee cannot be their own manager.")
            if manager.status != EmployeeStatus.ACTIVE:
                raise AppError(f"{manager.name} is not active.")
            employee.manager_id = manager.employee_id
        else:
            employee.manager_id = None
        employee.project_id = project_id.strip() if project_id else None
        self._repository.update(employee)
        return employee