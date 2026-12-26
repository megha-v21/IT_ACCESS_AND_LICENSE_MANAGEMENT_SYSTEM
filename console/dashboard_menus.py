from datetime import date

from console.context import AppContext
from console.input_helpers import ask_int
from models.audit import AuditEntry


def show_dashboard(context: AppContext) -> None:
    dashboard = context.dashboard_service.build(date.today())
    print("\n=== Dashboard ===")
    print("Assets by status:")
    for status, count in dashboard.assets_by_status.items():
        print(f"  {status.value}: {count}")
    print("License utilization:")
    for line in dashboard.license_lines or ["No licenses yet."]:
        print(f"  {line}")
    print("Active alerts:")
    if not dashboard.alerts:
        print("  None.")
    for alert in dashboard.alerts:
        print(f"  [{alert.alert_type.value}] {alert.message}")
    print("Pending offboardings:")
    if not dashboard.pending_offboardings:
        print("  None.")
    for employee in dashboard.pending_offboardings:
        print(f"  {employee.employee_id} {employee.name} ({employee.department})")
    print("Recent activities:")
    if not dashboard.recent_activities:
        print("  None yet.")
    for entry in dashboard.recent_activities:
        print(f"  {_format(entry)}")


def dashboard_menu(context: AppContext) -> None:
    while True:
        print("\n--- Dashboard and audit log ---")
        print("1. Show dashboard")
        print("2. Audit log (latest 20)")
        print("3. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            show_dashboard(context)
        elif choice == 2:
            entries = context.audit_log.recent(20)
            if not entries:
                print("The audit log is empty.")
            for entry in entries:
                print(_format(entry))
        elif choice == 3:
            return
        else:
            print("Please choose 1 to 3.")


def _format(entry: AuditEntry) -> str:
    details = f" | {entry.details}" if entry.details else ""
    return f"{entry.timestamp:%Y-%m-%d %H:%M} | {entry.actor} | {entry.action}{details}"
