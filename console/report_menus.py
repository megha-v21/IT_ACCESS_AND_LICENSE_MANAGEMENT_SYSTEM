from console.context import AppContext
from console.input_helpers import ask_int


def reports_menu(context: AppContext) -> None:
    while True:
        print("\n--- Reports ---")
        print("1. Inventory by status and type")
        print("2. License utilization")
        print("3. Assets per department")
        print("4. Assignment history")
        print("5. Cost report")
        print("6. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            _inventory(context)
        elif choice == 2:
            _utilization(context)
        elif choice == 3:
            _per_department(context)
        elif choice == 4:
            _history(context)
        elif choice == 5:
            _cost(context)
        elif choice == 6:
            return
        else:
            print("Please choose 1 to 6.")


def _inventory(context: AppContext) -> None:
    report = context.report_service.inventory_report()
    if not report:
        print("No assets.")
    for status, by_type in sorted(report.items()):
        details = ", ".join(
            f"{asset_type} x{count}" for asset_type, count in by_type.items())
        print(f"{status}: {details}")


def _utilization(context: AppContext) -> None:
    lines = context.report_service.license_utilization()
    print("\n".join(lines) if lines else "No licenses.")


def _per_department(context: AppContext) -> None:
    counts = context.report_service.assets_per_department()
    if not counts:
        print("No assets are assigned.")
    for department, count in sorted(counts.items()):
        print(f"{department}: {count}")


def _history(context: AppContext) -> None:
    history = context.report_service.assignment_history()
    if not history:
        print("No assignments yet.")
    for item in history:
        returned = item.returned_date or "active"
        print(
            f"{item.serial_number:<10}{item.employee_id:<8}{item.assigned_date} -> {returned}")


def _cost(context: AppContext) -> None:
    report = context.report_service.cost_report()
    print(f"Total license spend: {report.total_spend:.2f}")
    print(f"Cost of unused seats: {report.unused_seat_cost:.2f}")
    for line in report.lines:
        print(line)
