from exceptions import AppError
from models.employee import Employee, EmployeeStatus
from repositories.employee_repository import IEmployeeRepository
from utils.security import verify_password


class AuthService:
    def __init__(self, repository: IEmployeeRepository) -> None:
        self._repository = repository

    def login(self, employee_id: str, password: str) -> Employee:
        employee = self._repository.get(employee_id.strip())
        if employee is None or not verify_password(password, employee.password_hash):
            raise AppError("Invalid employee ID or password.")
        if employee.status != EmployeeStatus.ACTIVE:
            raise AppError("Employee is not active. Contact an administrator.")
        return employee
