from datetime import date
from pathlib import Path

from console.common import choose_enum, run_action
from console.context import AppContext
from console.input_helpers import ask, ask_date, ask_int
from models.ai_plan import OveragePolicy, PlanType
from models.token_allocation import TargetType
from models.top_up import BudgetLevel
from services.usage_import import JsonFileUsageSource


def ai_admin_menu(context: AppContext) -> None:
    while True:
        print("\n--- AI plans and budgets ---")
        print("1. Add AI plan")
        print("2. List AI plans")
        print("3. Allocate tokens")
        print("4. List allocations")
        print("5. Record token usage")
        print("6. Import usage from a JSON file")
        print("7. Budget status and forecast")
        print("8. Grant AI seat")
        print("9. Revoke AI seat")
        print("10. Grant token top-up")
        print("11. Run AI budget checks")
        print("12. Back")
        choice = ask_int("Choose: ")

        actions = {
            1: _add_plan, 2: _list_plans, 3: _allocate, 4: _list_allocations,
            5: _record_usage, 6: _import_usage, 7: _status, 8: _grant_seat,
            9: _revoke_seat, 10: _grant_top_up, 11: _run_checks,
        }
        if choice in actions:
            action = actions[choice]
            run_action(lambda: action(context))
        elif choice == 12:
            return
        else:
            print("Please choose 1 to 12.")


def _ask_float(prompt: str) -> float:
    while True:
        raw = input(prompt).strip()
        try:
            return float(raw)
        except ValueError:
            print("Please enter a number.")


def _add_plan(context: AppContext) -> None:
    plan = context.ai_plan_service.add_plan(
        ask("Plan ID: "),
        ask("Provider: "),
        choose_enum(PlanType, "Plan type"),
        ask_int("Monthly token budget: "),
        _ask_float("Cost per 1,000 tokens: "),
        ask_int("Seat cost: "),
        choose_enum(OveragePolicy, "Overage policy"),
        ask_int("Billing day of month (1-28): "),
    )
    print(f"AI plan {plan.plan_id} added.")


def _list_plans(context: AppContext) -> None:
    plans = context.ai_plan_service.list_plans()
    if not plans:
        print("No AI plans yet.")
    for plan in plans:
        print(
            f"{plan.plan_id:<8}{plan.provider:<14}{plan.plan_type.value:<10}"
            f"{plan.monthly_token_budget:>12,}  {plan.overage_policy.value:<16}"
            f"billing day {plan.billing_day}"
        )


def _allocate(context: AppContext) -> None:
    result = context.token_budget_service.allocate(
        ask("Plan ID: "),
        choose_enum(TargetType, "Allocate to"),
        ask("Department name or employee ID: "),
        ask_int("Tokens: "),
    )
    print("Allocation saved.")
    print(
        f"Unallocated tokens left on the plan: {result.unallocated_tokens:,}")


def _list_allocations(context: AppContext) -> None:
    plan_id = ask("Plan ID: ")
    allocations = context.token_budget_service.list_allocations(plan_id)
    if not allocations:
        print("No allocations yet.")
    for item in allocations:
        print(f"{item.target_type.value:<12}{item.target_id:<16}{item.tokens:>12,}")
    print(
        "Unallocated: "
        f"{context.token_budget_service.unallocated_tokens(plan_id):,}"
    )


def _record_usage(context: AppContext) -> None:
    result = context.token_usage_service.record_usage(
        ask("Plan ID: "),
        ask("Employee ID: "),
        ask("Model: "),
        ask_int("Input tokens: "),
        ask_int("Output tokens: "),
        ask_date("Usage date (YYYY-MM-DD): "),
    )
    print(f"Usage recorded. Plan: {result.plan_used:,}/{result.plan_limit:,}")
    if result.user_limit is not None:
        print(f"Employee: {result.user_used:,}/{result.user_limit:,}")
    for alert in result.alerts:
        print(f"ALERT: {alert}")


def _import_usage(context: AppContext) -> None:
    source = JsonFileUsageSource(Path(ask("Path to the JSON file: ")))
    report = context.usage_import_service.import_from(source)
    print(f"Imported {report.imported} record(s).")
    for failure in report.failures:
        print(f"Skipped - {failure}")


def _status(context: AppContext) -> None:
    plan_id = ask("Plan ID: ")
    today = date.today()
    status = context.budget_status_service.get_status(plan_id, today)
    print(f"Budget:     {status.budget:,}")
    print(f"Used:       {status.used:,} ({status.used_percent}%)")
    print(f"Forecast:   {status.forecast_month_end:,} by cycle end")
    print(f"Overrun risk: {status.overrun_risk.value}")
    print("Idle seats: " + (", ".join(status.idle_seats) or "none"))
    heavy = context.budget_status_service.heavy_users(plan_id, today)
    for user in heavy:
        print(
            f"Heavy user: {user.employee_id} ({user.used:,} tokens, "
            f"others average {user.team_average:,})"
        )


def _grant_seat(context: AppContext) -> None:
    seat = context.ai_seat_service.grant(
        ask("Plan ID: "), ask("Employee ID: "), date.today())
    print(f"{seat.employee_id} now has access to {seat.plan_id}.")


def _revoke_seat(context: AppContext) -> None:
    context.ai_seat_service.revoke(ask("Plan ID: "), ask("Employee ID: "))
    print("AI access revoked.")


def _grant_top_up(context: AppContext) -> None:
    top_up = context.top_up_service.grant_top_up(
        ask("Plan ID: "),
        choose_enum(BudgetLevel, "Top-up level"),
        ask("Target (employee ID, department, or the plan ID): "),
        ask_int("Extra tokens: "),
        date.today(),
    )
    print(
        f"Top-up of {top_up.tokens:,} tokens granted to {top_up.target_id} "
        f"for the cycle starting {top_up.cycle_start}."
    )


def _run_checks(context: AppContext) -> None:
    alerts = context.budget_status_service.run_checks(date.today())
    print(f"{len(alerts)} AI budget alert(s) raised.")
