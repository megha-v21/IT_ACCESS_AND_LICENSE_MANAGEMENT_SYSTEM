from datetime import date
from console.common import choose_enum, run_action
from console.context import AppContext
from console.input_helpers import ask, ask_date, ask_int
from models.assignment import ReturnCondition
from models.employee import Role
from services.offboarding_service import Checklist


def employees_menu(context: AppContext) -> None:
    while True:
        print("\n--- Employee management ---")
        print("1. Add employee")
        print("2. Update employee")
        print("3. List employees")
        print("4. View employee holdings")
        print("5. Set reporting line")
        print("6. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            run_action(lambda: _add_employee(context))
        elif choice == 2:
            run_action(lambda: _update_employee(context))
        elif choice == 3:
            _list_employees(context)
        elif choice == 4:
            run_action(lambda: _holdings(context))
        elif choice == 5:
            run_action(lambda: _reporting_line(context))
        elif choice == 6:
            return
        else:
            print("Please choose 1 to 6.")


def offboarding_menu(context: AppContext) -> None:
    while True:
        print("\n--- Offboarding ---")
        print("1. Start offboarding")
        print("2. Show checklist")
        print("3. Record asset return")
        print("4. Finish offboarding")
        print("5. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            run_action(lambda: _start(context))
        elif choice == 2:
            run_action(lambda: _show_checklist(context))
        elif choice == 3:
            run_action(lambda: _record_return(context))
        elif choice == 4:
            run_action(lambda: _finish(context))
        elif choice == 5:
            return
        else:
            print("Please choose 1 to 5.")


def _add_employee(context: AppContext) -> None:
    employee_id = ask("Employee ID: ")
    name = ask("Name: ")
    department = ask("Department: ")
    role = choose_enum(Role, "Role")
    password = ask("Password: ")
    manager_id = input("Manager ID (leave blank for none): ").strip() or None
    context.employee_service.add_employee(
        employee_id, name, department, role, password, manager_id
    )
    print("Employee registered successfully.")


def _update_employee(context: AppContext) -> None:
    employee_id = ask("Employee ID: ")
    name = input("New name (leave blank to keep): ").strip() or None
    department = input(
        "New department (leave blank to keep): ").strip() or None
    context.employee_service.update_employee(employee_id, name, department)
    print("Employee updated.")


def _list_employees(context: AppContext) -> None:
    for employee in context.employee_service.list_employees():
        print(
            f"{employee.employee_id:<8}{employee.name:<15}{employee.department:<12}"
            f"{employee.role.value:<10}{employee.status.value}"
        )


def _holdings(context: AppContext) -> None:
    holdings = context.holdings_service.get_holdings(ask("Employee ID: "))
    print("Assets: " + (", ".join(holdings.assets) or "none"))
    print("Licenses: " + (", ".join(holdings.licenses) or "none"))


def _reporting_line(context: AppContext) -> None:
    employee_id = ask("Employee ID: ")
    manager_id = input("Manager ID (leave blank for none): ").strip() or None
    project_id = input("Project ID (leave blank for none): ").strip() or None
    context.employee_service.set_reporting_line(
        employee_id, manager_id, project_id)
    print("Reporting line updated.")


def _print_checklist(checklist: Checklist) -> None:
    print(
        f"Offboarding checklist for {checklist.employee_name} ({checklist.employee_id})")
    if not checklist.items:
        print("Nothing left to return. You can finish offboarding.")
    for item in checklist.items:
        print(f"[ ] {item}")


def _start(context: AppContext) -> None:
    _print_checklist(
        context.offboarding_service.start_offboarding(ask("Employee ID: ")))


def _show_checklist(context: AppContext) -> None:
    _print_checklist(
        context.offboarding_service.get_checklist(ask("Employee ID: ")))


def _record_return(context: AppContext) -> None:
    employee_id = ask("Employee ID: ")
    serial = ask("Serial number: ")
    condition = choose_enum(ReturnCondition, "Condition")
    returned_date = ask_date("Return date (YYYY-MM-DD): ")
    asset = context.offboarding_service.record_return(
        employee_id, serial, condition, returned_date
    )
    print(f"Asset returned. Status: {asset.status.value}")


def _finish(context: AppContext) -> None:
    summary = context.offboarding_service.finish_offboarding(
        ask("Employee ID: "), date.today())
    print(f"Offboarding complete for {summary.employee_name}. Status: EXITED")
    for software in summary.released_licenses:
        print(f"Released license: {software}")
    for plan_id in summary.revoked_ai_plans:
        print(f"Revoked AI access: {plan_id}")
    for request_id in summary.closed_requests:
        print(f"Closed open request: {request_id}")
