from console.asset_menus import assets_menu, assignments_menu
from console.license_menus import alerts_menu, licenses_menu
from console.context import AppContext
from console.input_helpers import ask, ask_int
from exceptions import AppError
from models.employee import Employee, Role


def login_menu(context: AppContext) -> None:
    while True:
        print("\n=== IT ACCESS AND LICENCE MANAGEMENT ===")
        print("1. Login")
        print("2. Exit")
        choice = ask_int("Enter your choice: ")

        if choice == 1:
            try:
                employee = context.auth_service.login(
                    ask("Employee ID: "), ask("Password: ")
                )
            except AppError as error:
                print(error)
                continue
            role_menu(employee, context)
        elif choice == 2:
            print("Goodbye.")
            return
        else:
            print("Please choose 1 or 2.")


def role_menu(employee: Employee, context: AppContext) -> None:
    if employee.role == Role.ADMIN:
        admin_menu(employee, context)
    else:
        print(
            f"Welcome, {employee.name}. No actions are available for your role yet.")


def admin_menu(admin: Employee, context: AppContext) -> None:
    while True:
        print(f"\n--- Admin menu ({admin.name}) ---")
        print("1. Add employee")
        print("2. List employees")
        print("3. Asset management")
        print("4. Assignments")
        print("5. License management")
        print("6. Alerts")
        print("7. Logout")
        choice = ask_int("Choose: ")

        if choice == 1:
            add_employee_screen(context)
        elif choice == 2:
            list_employees_screen(context)
        elif choice == 3:
            assets_menu(context)
        elif choice == 4:
            assignments_menu(context)
        elif choice == 5:
            licenses_menu(context)
        elif choice == 6:
            alerts_menu(context)
        elif choice == 7:
            return
        else:
            print("Please choose 1 to 7.")


def add_employee_screen(context: AppContext) -> None:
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
        context.employee_service.add_employee(
            employee_id, name, department, role, password, manager_id
        )
    except AppError as error:
        print(error)
    else:
        print("Employee registered successfully.")


def list_employees_screen(context: AppContext) -> None:
    for employee in context.employee_service.list_employees():
        print(
            f"{employee.employee_id:<8}{employee.name:<15}{employee.department:<12}"
            f"{employee.role.value:<10}{employee.status.value}"
        )
