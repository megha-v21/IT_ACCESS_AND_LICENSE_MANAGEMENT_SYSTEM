from console.common import (
    ask_optional,
    ask_optional_date,
    choose_enum,
    run_action,
)
from console.context import AppContext
from console.input_helpers import ask, ask_date, ask_int
from exceptions import AppError
from models.asset import AssetType
from models.assignment import ReturnCondition
from models.employee import Employee
from models.request import Request, RequestType

_TYPE_CHOICES = {
    1: (RequestType.ASSET, "Asset"),
    2: (RequestType.LICENSE, "License"),
    3: (RequestType.AI_ACCESS, "AI plan access"),
    4: (RequestType.AI_TOKEN_INCREASE, "AI token increase"),
}

# ---------- everyone ----------


def requests_menu(employee: Employee, context: AppContext) -> None:
    while True:
        print(f"\n--- Requests and approvals ({employee.name}) ---")
        print("1. Submit a request")
        print("2. My requests")
        print("3. Cancel a request")
        print("4. Pending approvals")
        print("5. Set a delegate")
        print("6. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            run_action(lambda: _submit(employee, context))
        elif choice == 2:
            _print_requests(
                context.request_service.requests_for_employee(
                    employee.employee_id)
            )
        elif choice == 3:
            run_action(lambda: _cancel(employee, context))
        elif choice == 4:
            run_action(lambda: _approvals(employee, context))
        elif choice == 5:
            run_action(lambda: _set_delegate(employee, context))
        elif choice == 6:
            return
        else:
            print("Please choose 1 to 6.")


def _ask_request_type() -> RequestType:
    for number, (_, label) in _TYPE_CHOICES.items():
        print(f"{number}. {label}")
    choice = ask_int("Request type: ")
    if choice not in _TYPE_CHOICES:
        raise AppError("Please choose 1, 2, 3 or 4.")
    return _TYPE_CHOICES[choice][0]


def _item_prompt(request_type: RequestType) -> str:
    if request_type == RequestType.ASSET:
        options = ", ".join(t.value for t in AssetType)
        return f"Asset type ({options}): "
    if request_type == RequestType.LICENSE:
        return "Software name: "
    return "AI plan ID (for example AI1): "


def _submit(employee: Employee, context: AppContext) -> None:
    request_type = _ask_request_type()
    item = ask(_item_prompt(request_type))
    tokens = None
    if request_type == RequestType.AI_TOKEN_INCREASE:
        tokens = ask_int("Extra tokens needed: ")
    reason = ask("Reason: ")
    project = ask_optional("Project ID (press Enter to skip): ")
    needed_by = ask_optional_date("Needed by, YYYY-MM-DD (Enter to skip): ")
    today = ask_date("Today (YYYY-MM-DD): ")
    request = context.request_service.submit_request(
        employee.employee_id, request_type, item, reason, today,
        project, needed_by, tokens=tokens,
    )
    kind = " (replacement)" if request.is_replacement else ""
    print(
        f"Request {request.request_id} submitted{kind}. "
        f"Waiting for approval by {request.approver_id}."
    )


def _cancel(employee: Employee, context: AppContext) -> None:
    request_id = ask("Request ID to cancel: ")
    today = ask_date("Today (YYYY-MM-DD): ")
    request = context.request_service.cancel_request(
        request_id, employee.employee_id, today
    )
    print(f"Request {request.request_id} cancelled.")


def _approvals(employee: Employee, context: AppContext) -> None:
    today = ask_date("Today (YYYY-MM-DD): ")
    pending = context.request_service.pending_for_approver(
        employee.employee_id, today
    )
    if not pending:
        print("Nothing is waiting for your decision.")
        return
    for request in pending:
        print(f"{_describe(request)} | from {request.employee_id} "
              f"| reason: {request.reason}")

    request_id = ask_optional("Request ID to decide (Enter to go back): ")
    if request_id is None:
        return
    decision = ask("Approve or reject (A/R): ").upper()
    if decision == "A":
        comment = ask_optional("Comment (optional): ")
        context.request_service.approve_request(
            request_id, employee.employee_id, today, comment
        )
        print(f"Request {request_id.upper()} approved.")
    elif decision == "R":
        comment = ask("Reason for rejecting: ")
        context.request_service.reject_request(
            request_id, employee.employee_id, today, comment
        )
        print(f"Request {request_id.upper()} rejected.")
    else:
        print("Please type A or R.")


def _set_delegate(employee: Employee, context: AppContext) -> None:
    delegate_id = ask("Delegate's employee ID: ")
    start = ask_date("From (YYYY-MM-DD): ")
    end = ask_date("Until (YYYY-MM-DD): ")
    context.delegation_service.set_delegate(
        employee.employee_id, delegate_id, start, end
    )
    print(f"{delegate_id.upper()} will cover your approvals from {start} to {end}.")


# ---------- admin ----------

def request_admin_menu(admin: Employee, context: AppContext) -> None:
    while True:
        print(f"\n--- Request administration ({admin.name}) ---")
        print("1. View all requests")
        print("2. View approved requests waiting for fulfilment")
        print("3. Fulfil an asset request")
        print("4. Fulfil a license request")
        print("5. Fulfil an AI access request")
        print("6. Fulfil an AI token increase request")
        print("7. Add a project")
        print("8. View projects")
        print("9. Run request checks (reminders, escalation, expiry)")
        print("10. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            _print_requests(context.request_service.all_requests())
        elif choice == 2:
            _print_requests(context.fulfilment_service.approved_requests())
        elif choice == 3:
            run_action(lambda: _fulfil_asset(admin, context))
        elif choice == 4:
            run_action(lambda: _fulfil_license(admin, context))
        elif choice == 5:
            run_action(lambda: _fulfil_ai_access(admin, context))
        elif choice == 6:
            run_action(lambda: _fulfil_token_increase(admin, context))
        elif choice == 7:
            run_action(lambda: _add_project(context))
        elif choice == 8:
            _list_projects(context)
        elif choice == 9:
            run_action(lambda: _run_checks(context))
        elif choice == 10:
            return
        else:
            print("Please choose 1 to 10.")


def _fulfil_asset(admin: Employee, context: AppContext) -> None:
    request_id = ask("Request ID: ")
    request = context.request_service.get_request(request_id)
    serial = ask("Serial number of the asset to give: ")
    old_condition = None
    if request.is_replacement:
        old_condition = choose_enum(
            ReturnCondition, "Condition of the device being returned"
        )
    today = ask_date("Today (YYYY-MM-DD): ")
    context.fulfilment_service.fulfil_asset_request(
        request_id, admin.employee_id, serial, today, old_condition
    )
    print(f"Request {request.request_id} fulfilled.")


def _fulfil_license(admin: Employee, context: AppContext) -> None:
    request_id = ask("Request ID: ")
    license_id = ask("License ID to give a seat from: ")
    today = ask_date("Today (YYYY-MM-DD): ")
    request = context.fulfilment_service.fulfil_license_request(
        request_id, admin.employee_id, license_id, today
    )
    print(f"Request {request.request_id} fulfilled.")


def _fulfil_ai_access(admin: Employee, context: AppContext) -> None:
    request_id = ask("Request ID: ")
    today = ask_date("Today (YYYY-MM-DD): ")
    request = context.fulfilment_service.fulfil_ai_access_request(
        request_id, admin.employee_id, today
    )
    print(
        f"Request {request.request_id} fulfilled. "
        f"{request.employee_id} now has access to {request.item}."
    )


def _fulfil_token_increase(admin: Employee, context: AppContext) -> None:
    request_id = ask("Request ID: ")
    today = ask_date("Today (YYYY-MM-DD): ")
    request = context.fulfilment_service.fulfil_token_increase_request(
        request_id, admin.employee_id, today
    )
    print(
        f"Request {request.request_id} fulfilled. {request.tokens:,} extra "
        f"tokens granted on {request.item} for this billing cycle."
    )


def _add_project(context: AppContext) -> None:
    project = context.project_service.add_project(
        ask("Project ID: "), ask("Project name: "), ask(
            "Manager's employee ID: ")
    )
    print(f"Project {project.project_id} added.")


def _list_projects(context: AppContext) -> None:
    projects = context.project_service.list_projects()
    if not projects:
        print("No projects yet.")
    for project in projects:
        print(f"{project.project_id} | {project.name} | manager {project.manager_id}")


def _run_checks(context: AppContext) -> None:
    today = ask_date("Check date (YYYY-MM-DD): ")
    alerts = context.request_alert_publisher.run(today)
    print(f"{len(alerts)} request alert(s) generated.")


# ---------- shared ----------

def _describe(request: Request) -> str:
    text = (
        f"{request.request_id} | {request.request_type.value} | {request.item} "
        f"| {request.status.value} | approver {request.approver_id}"
    )
    if request.is_replacement:
        text += " | replacement"
    if request.decision_comment:
        text += f" | note: {request.decision_comment}"
    if request.tokens:
        text += f" | {request.tokens:,} tokens"
    return text


def _print_requests(requests: list[Request]) -> None:
    if not requests:
        print("No requests found.")
    for request in requests:
        print(_describe(request))
