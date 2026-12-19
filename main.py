from console.menus import login_menu
from models.employee import Role
from repositories.employee_repository import InMemoryEmployeeRepository
from services.auth_service import AuthService
from services.employee_service import EmployeeService


def seed_admin(employee_service: EmployeeService) -> None:
    if not employee_service.list_employees():
        employee_service.add_employee(
            "A001", "Admin", "IT", Role.ADMIN, "admin123")


def main() -> None:
    repository = InMemoryEmployeeRepository()
    employee_service = EmployeeService(repository)
    auth_service = AuthService(repository)
    seed_admin(employee_service)
    login_menu(auth_service, employee_service)


if __name__ == "__main__":
    main()
