from collections.abc import Callable
from enum import Enum

from console.common import ask_optional_date
from console.context import AppContext
from console.input_helpers import ask, ask_date, ask_int
from exceptions import AppError
from models.asset import AssetType
from models.assignment import ReturnCondition


def _run(action: Callable[[], None]) -> None:
    try:
        action()
    except AppError as error:
        print(error)


def _choose(enum_class: type[Enum], label: str):
    options = ", ".join(item.value for item in enum_class)
    try:
        return enum_class(ask(f"{label} ({options}): ").upper())
    except ValueError:
        raise AppError(f"{label} must be one of: {options}") from None


def assets_menu(context: AppContext) -> None:
    while True:
        print("\n--- Asset management ---")
        print("1. Add asset")
        print("2. Send asset for repair")
        print("3. Mark repair complete")
        print("4. Retire asset")
        print("5. View asset history")
        print("6. List assets")
        print("7. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            _run(lambda: _add_asset(context))
        elif choice == 2:
            _run(lambda: _send_for_repair(context))
        elif choice == 3:
            _run(lambda: _repair_complete(context))
        elif choice == 4:
            _run(lambda: _retire(context))
        elif choice == 5:
            _run(lambda: _history(context))
        elif choice == 6:
            _list_assets(context)
        elif choice == 7:
            return
        else:
            print("Please choose 1 to 7.")


def assignments_menu(context: AppContext) -> None:
    while True:
        print("\n--- Assignments ---")
        print("1. Assign asset")
        print("2. Return asset")
        print("3. Replace asset")
        print("4. View active assignments")
        print("5. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            _run(lambda: _assign(context))
        elif choice == 2:
            _run(lambda: _return(context))
        elif choice == 3:
            _run(lambda: _replace(context))
        elif choice == 4:
            _list_active(context)
        elif choice == 5:
            return
        else:
            print("Please choose 1 to 5.")


def _add_asset(context: AppContext) -> None:
    serial = ask("Serial number: ")
    asset_type = _choose(AssetType, "Type")
    brand_model = ask("Brand / model: ")
    purchase_date = ask_date("Purchase date (YYYY-MM-DD): ")
    warranty_end = ask_date("Warranty until (YYYY-MM-DD): ")
    asset = context.asset_service.add_asset(
        serial, asset_type, brand_model, purchase_date, warranty_end
    )
    print(f"Asset added successfully. Status: {asset.status.value}")


def _send_for_repair(context: AppContext) -> None:
    asset = context.asset_service.send_for_repair(ask("Serial number: "))
    print(
        f"Asset {asset.serial_number} sent for repair. Status: {asset.status.value}")


def _repair_complete(context: AppContext) -> None:
    asset = context.asset_service.mark_repair_complete(ask("Serial number: "))
    print(
        f"Repair complete. Asset {asset.serial_number} is {asset.status.value}.")


def _retire(context: AppContext) -> None:
    asset = context.asset_service.retire(ask("Serial number: "))
    print(f"Asset {asset.serial_number} retired.")


def _history(context: AppContext) -> None:
    history = context.assignment_service.get_history(ask("Serial number: "))
    if not history:
        print("No assignments yet.")
        return
    for item in history:
        returned = item.returned_date or "still assigned"
        condition = item.return_condition.value if item.return_condition else "-"
        print(f"{item.employee_id:<8}{item.assigned_date} -> {returned}  {condition}")


def _list_assets(context: AppContext) -> None:
    for asset in context.asset_service.list_assets():
        print(
            f"{asset.serial_number:<10}{asset.asset_type.value:<10}"
            f"{asset.brand_model:<24}{asset.warranty_end}  {asset.status.value}"
        )


def _assign(context: AppContext) -> None:
    serial = ask("Serial number: ")
    employee_id = ask("Employee ID: ")
    assigned_date = ask_date("Assigned date (YYYY-MM-DD): ")
    due_back = ask_optional_date("Return by date (Enter if permanent): ")
    assignment = context.assignment_service.assign_asset(
        serial, employee_id, assigned_date, due_back_on=due_back)
    print(
        f"Asset {assignment.serial_number} assigned to {assignment.employee_id}.")


def _return(context: AppContext) -> None:
    serial = ask("Serial number: ")
    condition = _choose(ReturnCondition, "Condition")
    returned_date = ask_date("Return date (YYYY-MM-DD): ")
    asset = context.assignment_service.return_asset(
        serial, condition, returned_date)
    print(f"Asset returned. Status: {asset.status.value}")


def _replace(context: AppContext) -> None:
    old_serial = ask("Serial number to return: ")
    condition = _choose(ReturnCondition, "Condition of returned asset")
    new_serial = ask("Serial number of replacement: ")
    on_date = ask_date("Date (YYYY-MM-DD): ")
    assignment = context.assignment_service.replace_asset(
        old_serial, new_serial, condition, on_date
    )
    print(f"{old_serial.strip()} replaced by {assignment.serial_number} for {assignment.employee_id}.")


def _list_active(context: AppContext) -> None:
    active = context.assignment_service.active_assignments()
    if not active:
        print("No active assignments.")
    for item in active:
        print(f"{item.serial_number:<10}{item.employee_id:<8}{item.assigned_date}")
