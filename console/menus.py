from console.input_helpers import ask, ask_int
from exceptions import AppError
from models.employee import Employee, Role
from services.auth_service import AuthService
from services.employee_service import EmployeeService


def role_menu(employee: Employee, employee_service: EmployeeService) -> None:
    if employee.role == Role.ADMIN:
        admin_menu(employee, employee_service)
    else:
        print(
            f"Welcome, {employee.name}. No actions are available for your role yet.")


def admin_menu(admin: Employee, employee_service: EmployeeService) -> None:
    while True:
        print(f"\n--- Admin menu ({admin.name}) ---")
        print("1. Add employee")
        print("2. List employees")
        print("3. Logout")
        choice = ask_int("Choose: ")

        if choice == 1:
            add_employee_screen(employee_service)
        elif choice == 2:
            list_employees_screen(employee_service)
        elif choice == 3:
            return
        else:
            print("Please choose 1, 2 or 3.")


def add_employee_screen(employee_service: EmployeeService) -> None:
    employee_id = ask("Employee ID: ")
    name = ask("Name: ")
    department = ask("Department: ")
    roles = ", ".join(role.value for role in Role)
    try:
        role = Role(ask(f"Role ({roles}): ").upper())
    except ValueError:
        print("Unknown role.")
        return
    password = ask("Password: ")
    manager_id = input("Manager ID (leave blank for none): ").strip() or None

    try:
        employee_service.add_employee(
            employee_id, name, department, role, password, manager_id)
    except AppError as error:
        print(error)
    else:
        print("Employee added.")


def list_employees_screen(employee_service: EmployeeService) -> None:
    for employee in employee_service.list_employees():
        print(f"{employee.employee_id:<8}{employee.name:<15}{employee.department:<12}"
              f"{employee.role.value:<10}{employee.status.value}")


def login_menu(auth_service: AuthService, employee_service: EmployeeService) -> None:
    while True:
        print("\n=== IT ACCESS AND LICENCE MANAGEMENT ===")
        print("1. Login")
        print("2. Exit")
        choice = ask_int("Enter your choice: ")

        if choice == 1:
            try:
                employee = auth_service.login(
                    ask("Employee ID:"), ask("Password: "))
            except AppError as e:
                print(f"Error: {e}")
                continue
            role_menu(employee, employee_service)
        elif choice == 2:
            print("Goodbye.")
            return
        else:
            print("Please choose 1 or 2.")
