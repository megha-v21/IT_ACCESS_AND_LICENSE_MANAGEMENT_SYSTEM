ASSET_ACTIONS = {
    "add_asset": "Asset added",
    "send_for_repair": "Asset sent for repair",
    "mark_repair_complete": "Repair completed",
    "retire": "Asset retired",
}
ASSIGNMENT_ACTIONS = {
    "assign_asset": ("Asset assigned", 2),
    "return_asset": "Asset returned",
    "replace_asset": ("Asset replaced", 2),
}
EMPLOYEE_ACTIONS = {"add_employee": "Employee added"}
REQUEST_ACTIONS = {
    "submit_request": "Request submitted",
    "approve_request": "Request approved",
    "reject_request": "Request rejected",
    "cancel_request": "Request cancelled",
}
CLAIM_ACTIONS = {
    "submit_claim": "Claim submitted",
    "resubmit_claim": "Claim resubmitted",
    "cancel_claim": "Claim cancelled",
    "approve_claim": "Claim approved",
    "reject_claim": "Claim rejected",
    "verify_claim": "Claim verified",
    "mark_paid": "Claim paid",
}
AI_PLAN_ACTIONS = {"add_plan": "AI plan added"}
AI_SEAT_ACTIONS = {"grant": ("AI seat granted", 2),
                   "revoke": ("AI seat revoked", 2)}
TOKEN_BUDGET_ACTIONS = {"allocate": ("AI tokens allocated", 3)}
TOP_UP_ACTIONS = {"grant_top_up": "AI top-up granted"}
USAGE_ACTIONS = {"record_usage": ("AI usage recorded", 2)}
OFFBOARDING_ACTIONS = {"finish_offboarding": "Offboarding finished"}
ALERT_ACTIONS = {"run_checks": "Alert checks run"}
