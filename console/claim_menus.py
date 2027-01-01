from console.common import ask_optional, choose_enum, run_action
from console.context import AppContext
from console.input_helpers import ask, ask_date, ask_int
from exceptions import AppError
from models.claim import Claim, ClaimCategory
from models.employee import Employee


def claims_menu(employee: Employee, context: AppContext) -> None:
    while True:
        print(f"\n--- Reimbursement claims ({employee.name}) ---")
        print("1. Submit a claim")
        print("2. My claims")
        print("3. Cancel a claim")
        print("4. Pending claim approvals")
        print("5. Resubmit a rejected claim")
        print("6. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            run_action(lambda: _submit(employee, context))
        elif choice == 2:
            _print_claims(
                context.reimbursement_service.claims_for_employee(employee.employee_id))
        elif choice == 3:
            run_action(lambda: _cancel(employee, context))
        elif choice == 4:
            run_action(lambda: _approvals(employee, context))
        elif choice == 5:
            run_action(lambda: _resubmit(employee, context))
        elif choice == 6:
            return
        else:
            print("Please choose 1 to 6.")


def finance_menu(finance: Employee, context: AppContext) -> None:
    while True:
        print(f"\n--- Finance ({finance.name}) ---")
        print("1. Claims waiting for verification")
        print("2. Verify a claim")
        print("3. Reject a claim")
        print("4. Claims waiting for payment")
        print("5. Mark a claim as paid")
        print("6. Monthly reimbursement totals")
        print("7. All claims")
        print("8. Back")
        choice = ask_int("Choose: ")

        if choice == 1:
            _print_claims(
                context.reimbursement_service.awaiting_verification())
        elif choice == 2:
            run_action(lambda: _verify(finance, context))
        elif choice == 3:
            run_action(lambda: _finance_reject(finance, context))
        elif choice == 4:
            _print_claims(context.reimbursement_service.awaiting_payment())
        elif choice == 5:
            run_action(lambda: _pay(finance, context))
        elif choice == 6:
            _print_totals(context)
        elif choice == 7:
            _print_claims(context.reimbursement_service.all_claims())
        elif choice == 8:
            return
        else:
            print("Please choose 1 to 8.")


def _claim_details() -> dict:
    return dict(
        title=ask("Title: "),
        category=choose_enum(ClaimCategory, "Category"),
        amount=ask_int("Amount: "),
        purchase_date=ask_date("Purchase date (YYYY-MM-DD): "),
        vendor=ask("Vendor: "),
        receipt_number=ask("Receipt number: "),
        today=ask_date("Today (YYYY-MM-DD): "),
    )


def _print_submission(submission) -> None:
    claim = submission.claim
    print(
        f"Claim {claim.claim_id} submitted. "
        f"Waiting for approval by {claim.approver_id}."
    )
    for warning in submission.warnings:
        print(f"Note: {warning}")


def _submit(employee: Employee, context: AppContext) -> None:
    submission = context.reimbursement_service.submit_claim(
        employee.employee_id, **_claim_details())
    _print_submission(submission)


def _resubmit(employee: Employee, context: AppContext) -> None:
    claim_id = ask("Rejected claim ID: ")
    submission = context.reimbursement_service.resubmit_claim(
        claim_id, employee.employee_id, **_claim_details())
    _print_submission(submission)


def _cancel(employee: Employee, context: AppContext) -> None:
    claim_id = ask("Claim ID to cancel: ")
    today = ask_date("Today (YYYY-MM-DD): ")
    claim = context.reimbursement_service.cancel_claim(
        claim_id, employee.employee_id, today)
    print(f"Claim {claim.claim_id} cancelled.")


def _approvals(employee: Employee, context: AppContext) -> None:
    today = ask_date("Today (YYYY-MM-DD): ")
    pending = context.reimbursement_service.pending_for_approver(
        employee.employee_id, today)
    if not pending:
        print("No claims are waiting for your decision.")
        return
    _print_claims(pending)

    claim_id = ask_optional("Claim ID to decide (Enter to go back): ")
    if claim_id is None:
        return
    decision = ask("Approve or reject (A/R): ").upper()
    if decision == "A":
        text = ask_optional("Approved amount (Enter for the full amount): ")
        amount = _to_amount(text) if text else None
        comment = ask_optional("Comment (required if reduced): ")
        claim = context.reimbursement_service.approve_claim(
            claim_id, employee.employee_id, amount, comment, today)
        print(f"Claim {claim.claim_id} approved for {claim.approved_amount}.")
    elif decision == "R":
        reason = ask("Reason for rejecting: ")
        claim = context.reimbursement_service.reject_claim(
            claim_id, employee.employee_id, reason, today)
        print(f"Claim {claim.claim_id} rejected.")
    else:
        print("Please type A or R.")


def _verify(finance: Employee, context: AppContext) -> None:
    claim_id = ask("Claim ID: ")
    today = ask_date("Today (YYYY-MM-DD): ")
    claim = context.reimbursement_service.verify_claim(
        claim_id, finance.employee_id, today)
    print(f"Claim {claim.claim_id} verified.")


def _finance_reject(finance: Employee, context: AppContext) -> None:
    claim_id = ask("Claim ID: ")
    reason = ask("Reason for rejecting: ")
    today = ask_date("Today (YYYY-MM-DD): ")
    claim = context.reimbursement_service.reject_claim(
        claim_id, finance.employee_id, reason, today)
    print(f"Claim {claim.claim_id} rejected.")


def _pay(finance: Employee, context: AppContext) -> None:
    claim_id = ask("Claim ID: ")
    claim = context.reimbursement_service.get_claim(claim_id)
    reference = ask("Payment reference: ")
    serial = None
    if claim.category == ClaimCategory.HARDWARE:
        print("Register the purchased device under Asset management first.")
        serial = ask("Serial number of the registered asset: ")
    today = ask_date("Today (YYYY-MM-DD): ")
    paid = context.reimbursement_service.mark_paid(
        claim_id, finance.employee_id, reference, today, serial)
    print(f"Claim {paid.claim_id} paid ({paid.payment_reference}).")


def _print_totals(context: AppContext) -> None:
    totals = context.reimbursement_service.monthly_totals()
    if not totals:
        print("Nothing has been reimbursed yet.")
    for month, amount in totals.items():
        print(f"{month}: {amount}")


def _to_amount(text: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise AppError("The amount must be a whole number.") from None


def _print_claims(claims: list[Claim]) -> None:
    if not claims:
        print("No claims found.")
    for claim in claims:
        amount = str(claim.amount)
        if claim.approved_amount is not None and claim.approved_amount != claim.amount:
            amount += f" (approved {claim.approved_amount})"
        note = f" | note: {claim.decision_comment}" if claim.decision_comment else ""
        print(
            f"{claim.claim_id} | {claim.employee_id} | {claim.category.value} "
            f"| {claim.title} | {amount} | {claim.status.value}{note}"
        )
