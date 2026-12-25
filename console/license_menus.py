from collections.abc import Callable

from console.context import AppContext
from console.input_helpers import ask, ask_date, ask_int
from exceptions import AppError


def _run(action: Callable[[], None]) -> None:
    try:
        action()
    except AppError as error:
        print(error)


def licenses_menu(context: AppContext) -> None:
    while True:
        print("\n--- License management ---")
        print("1. Add license")
        print("2. Allocate seat")
        print("3. Release seat")
        print("4. View license utilization")
        print("5. Renew license")
        print("6. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            _run(lambda: _add_license(context))
        elif choice == 2:
            _run(lambda: _allocate(context))
        elif choice == 3:
            _run(lambda: _release(context))
        elif choice == 4:
            _utilization(context)
        elif choice == 5:
            _run(lambda: _renew(context))
        elif choice == 6:
            return
        else:
            print("Please choose 1 to 6.")


def alerts_menu(context: AppContext) -> None:
    while True:
        print("\n--- Alerts ---")
        print("1. Run alert check")
        print("2. View expiring warranties")
        print("3. View expiring licenses")
        print("4. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            today = ask_date("Check date (YYYY-MM-DD): ")
            alerts = context.alert_service.run_checks(today)
            print(f"{len(alerts)} alert(s) generated.")
        elif choice == 2:
            today = ask_date("Today (YYYY-MM-DD): ")
            days = ask_int("Within how many days: ")
            _print_alerts(context.alert_service.warranty_alerts(today, days))
        elif choice == 3:
            today = ask_date("Today (YYYY-MM-DD): ")
            days = ask_int("Within how many days: ")
            _print_alerts(context.alert_service.license_alerts(today, days))
        elif choice == 4:
            return
        else:
            print("Please choose 1 to 4.")


def _print_alerts(alerts) -> None:
    if not alerts:
        print("Nothing found.")
    for alert in alerts:
        print(alert.message)


def _add_license(context: AppContext) -> None:
    license_id = ask("License ID: ")
    software = ask("Software: ")
    seats = ask_int("Total seats: ")
    expiry = ask_date("Expiry date (YYYY-MM-DD): ")
    cost = ask_int("Cost: ")
    context.license_service.add_license(
        license_id, software, seats, expiry, cost)
    print("License added successfully.")


def _allocate(context: AppContext) -> None:
    license_id = ask("License ID: ")
    employee_id = ask("Employee ID: ")
    today = ask_date("Today (YYYY-MM-DD): ")
    result = context.seat_allocator.allocate(license_id, employee_id, today)
    flag = "  FLAG: OVER_ALLOCATED" if result.over_allocated else ""
    print(
        f"Seat allocated. Seats used: {result.seats_used}/{result.total_seats}{flag}")


def _release(context: AppContext) -> None:
    result = context.seat_allocator.release(
        ask("License ID: "), ask("Employee ID: "))
    print(
        f"Seat released. Seats used: {result.seats_used}/{result.total_seats}")


def _utilization(context: AppContext) -> None:
    for lic in context.license_service.list_licenses():
        print(
            f"{lic.software_name}: {lic.seats_used}/{lic.total_seats} seats used "
            f"({lic.utilization_percent}%)  expires {lic.expiry_date}"
        )


def _renew(context: AppContext) -> None:
    license_id = ask("License ID: ")
    new_expiry = ask_date("New expiry date (YYYY-MM-DD): ")
    lic = context.license_service.renew_license(license_id, new_expiry)
    print(f"{lic.software_name} renewed until {lic.expiry_date}.")
