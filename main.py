from console.context import AppContext
from console.menus import login_menu
from models.employee import Role
from repositories.asset_repository import InMemoryAssetRepository
from repositories.assignment_repository import InMemoryAssignmentRepository
from repositories.employee_repository import InMemoryEmployeeRepository
from services.asset_service import AssetService
from services.assignemnt_service import AssignmentService
from services.auth_service import AuthService
from services.employee_service import EmployeeService


def seed_admin(employee_service: EmployeeService) -> None:
    if not employee_service.list_employees():
        employee_service.add_employee(
            "A001", "Admin", "IT", Role.ADMIN, "admin123")


def main() -> None:
    employee_repository = InMemoryEmployeeRepository()
    employee_service = EmployeeService(employee_repository)
    asset_service = AssetService(InMemoryAssetRepository())
    context = AppContext(
        auth_service=AuthService(employee_repository),
        employee_service=employee_service,
        asset_service=asset_service,
        assignment_service=AssignmentService(
            InMemoryAssignmentRepository(), asset_service, employee_repository
        ),
    )
    seed_admin(employee_service)
    login_menu(context)


if __name__ == "__main__":
    main()
