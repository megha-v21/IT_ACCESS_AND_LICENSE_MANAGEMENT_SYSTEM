from console.asset_menus import assets_menu, assignments_menu
from console.context import AppContext
from console.dashboard_menus import dashboard_menu, show_dashboard
from console.employee_menus import employees_menu, offboarding_menu
from console.input_helpers import ask, ask_int
from console.insight_menus import insights_menu
from console.license_menus import alerts_menu, licenses_menu
from console.report_menus import reports_menu
from console.request_menus import request_admin_menu, requests_menu
from exceptions import AppError
from models.employee import Employee, Role
from console.ai_menus import ai_admin_menu
from console.claim_menus import claims_menu, finance_menu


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
        staff_menu(employee, context)


def staff_menu(employee: Employee, context: AppContext) -> None:
    options = [
        ("Requests and approvals", lambda: requests_menu(employee, context)),
        ("Reimbursement claims", lambda: claims_menu(employee, context)),
    ]
    if employee.role == Role.FINANCE:
        options.append(("Finance", lambda: finance_menu(employee, context)))
    logout = len(options) + 1
    while True:
        print(f"\n--- Menu ({employee.name}) ---")
        for number, (label, _) in enumerate(options, 1):
            print(f"{number}. {label}")
        print(f"{logout}. Logout")
        choice = ask_int("Choose: ")

        if 1 <= choice <= len(options):
            options[choice - 1][1]()
        elif choice == logout:
            return
        else:
            print(f"Please choose 1 to {logout}.")


def _admin_menu_loop(admin: Employee, context: AppContext) -> None:
    with context.audit_log.acting_as(admin.employee_id):
        # the spec sends the admin to the dashboard after login
        show_dashboard(context)
        _admin_menu_loop(admin, context)


def _staff_menu_loop(employee: Employee, context: AppContext) -> None:
    with context.audit_log.acting_as(employee.employee_id):
        _staff_menu_loop(employee, context)


def admin_menu(admin: Employee, context: AppContext) -> None:
    while True:
        print(f"\n--- Admin menu ({admin.name}) ---")
        print("1. Employees")
        print("2. Asset management")
        print("3. Assignments")
        print("4. License management")
        print("5. Alerts")
        print("6. Offboarding")
        print("7. Reports")
        print("8. Requests and approvals")
        print("9. Request administration")
        print("10. AI plans and budgets")
        print("11. Reimbursement claims")
        print("12. Insights and recommendations")
        print("13. Dashboard and audit log")
        print("14. Logout")
        choice = ask_int("Choose: ")

        if choice == 1:
            employees_menu(context)
        elif choice == 2:
            assets_menu(context)
        elif choice == 3:
            assignments_menu(context)
        elif choice == 4:
            licenses_menu(context)
        elif choice == 5:
            alerts_menu(context)
        elif choice == 6:
            offboarding_menu(context)
        elif choice == 7:
            reports_menu(context)
        elif choice == 8:
            requests_menu(admin, context)
        elif choice == 9:
            request_admin_menu(admin, context)
        elif choice == 10:
            ai_admin_menu(context)
        elif choice == 11:
            claims_menu(admin, context)
        elif choice == 12:
            insights_menu(context)
        elif choice == 13:
            dashboard_menu(context)
        elif choice == 14:
            return
        else:
            print("Please choose 1 to 14.")
