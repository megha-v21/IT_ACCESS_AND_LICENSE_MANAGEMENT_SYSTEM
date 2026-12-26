from collections import Counter, defaultdict
from datetime import timedelta

import config
from models.claim import ClaimStatus
from models.insights import Insight, InsightCategory, InsightData, InsightSeverity
from models.request import RequestStatus
from utils.billing import cycle_length_days, cycle_start


def _name(data: InsightData, employee_id: str) -> str:
    employee = data.employees.get(employee_id)
    return f"{employee.name} ({employee_id})" if employee else str(employee_id)


def _department(data: InsightData, employee_id: str) -> str:
    employee = data.employees.get(employee_id)
    return employee.department if employee else "Unknown"


def _percent(part: int, whole: int) -> int:
    return (part * 100 + whole // 2) // whole


def _cycle_usages(data: InsightData, plan):
    start = cycle_start(data.today, plan.billing_day)
    usages = [
        u for u in data.usages
        if u.plan_id == plan.plan_id
        and u.used_on <= data.today
        and cycle_start(u.used_on, plan.billing_day) == start
    ]
    return start, usages


def _spend(data: InsightData):
    """Cost this billing cycle: per user, per department, per plan, plus active users."""
    by_user: dict[str, float] = defaultdict(float)
    plan_cost: dict[str, float] = {}
    active: dict[str, set[str]] = {}
    for plan in data.plans:
        _, usages = _cycle_usages(data, plan)
        cost = 0.0
        users: set[str] = set()
        for usage in usages:
            token_cost = usage.total * plan.cost_per_1k_tokens / 1000
            by_user[usage.employee_id] += token_cost
            cost += token_cost
            users.add(usage.employee_id)
        for seat in data.seats:
            if seat.plan_id == plan.plan_id:
                by_user[seat.employee_id] += plan.seat_cost
                cost += plan.seat_cost
        plan_cost[plan.plan_id] = cost
        active[plan.plan_id] = users
    by_department: dict[str, float] = defaultdict(float)
    for employee_id, cost in by_user.items():
        by_department[_department(data, employee_id)] += cost
    return by_user, by_department, plan_cost, active


# ---------- AI insights ----------

def ai_insights(data: InsightData) -> list[Insight]:
    if not data.plans:
        return []
    return (
        _spend_insights(data)
        + _budget_share_insights(data)
        + _cost_per_user_insights(data)
        + _forecast_insights(data)
    )


def _spend_insights(data: InsightData) -> list[Insight]:
    by_user, by_department, _, _ = _spend(data)
    if not by_user:
        return []
    departments = ", ".join(
        f"{name} {cost:.2f}"
        for name, cost in sorted(by_department.items(), key=lambda i: (-i[1], i[0]))
    )
    top = sorted(by_user.items(), key=lambda i: (-i[1], i[0]))[:config.INSIGHT_TOP_USERS]
    users = ", ".join(f"{_name(data, e)} {cost:.2f}" for e, cost in top)
    return [
        Insight(InsightCategory.AI, InsightSeverity.INFO,
                f"AI spend by department this cycle: {departments}.", "departments"),
        Insight(InsightCategory.AI, InsightSeverity.INFO,
                f"Top AI spenders this cycle: {users}.", "users"),
    ]


def _budget_share_insights(data: InsightData) -> list[Insight]:
    found = []
    for plan in data.plans:
        budget = plan.monthly_token_budget
        if budget <= 0:
            continue
        _, usages = _cycle_usages(data, plan)
        per_user: Counter = Counter()
        for usage in usages:
            per_user[usage.employee_id] += usage.total
        if not per_user:
            continue
        top = sorted(per_user.items(), key=lambda i: (-i[1], i[0]))[:config.INSIGHT_TOP_USERS]
        share = _percent(sum(tokens for _, tokens in top), budget)
        parts = ", ".join(f"{_name(data, e)} {_percent(t, budget)}%" for e, t in top)
        found.append(Insight(
            InsightCategory.AI, InsightSeverity.INFO,
            f"{plan.plan_id}: the top {len(top)} user(s) used {share}% of the monthly "
            f"token budget ({parts}).", plan.plan_id))
    return found


def _cost_per_user_insights(data: InsightData) -> list[Insight]:
    _, _, plan_cost, active = _spend(data)
    ranked = []
    found = []
    for plan in data.plans:
        users = len(active[plan.plan_id])
        cost = plan_cost[plan.plan_id]
        if users:
            ranked.append((cost / users, users, plan))
        elif cost > 0:
            found.append(Insight(
                InsightCategory.AI, InsightSeverity.WARNING,
                f"{plan.plan_id} has no active users this cycle but costs {cost:.2f}.",
                plan.plan_id))
    ranked.sort(key=lambda item: (-item[0], item[2].plan_id))
    for rank, (per_user, users, plan) in enumerate(ranked, 1):
        found.append(Insight(
            InsightCategory.AI, InsightSeverity.INFO,
            f"#{rank} cost per active user: {plan.plan_id} ({plan.provider}) at "
            f"{per_user:.2f} ({users} active user(s)).", plan.plan_id))
    return found


def _forecast_insights(data: InsightData) -> list[Insight]:
    found = []
    for plan in data.plans:
        budget = plan.monthly_token_budget
        if budget <= 0:
            continue
        start, usages = _cycle_usages(data, plan)
        used = sum(u.total for u in usages)
        elapsed = (data.today - start).days + 1
        forecast = (used * cycle_length_days(start) + elapsed // 2) // elapsed
        if forecast > budget:
            found.append(Insight(
                InsightCategory.AI, InsightSeverity.WARNING,
                f"{plan.plan_id} is forecast to use {forecast} of {budget} tokens by the "
                f"end of this cycle ({_percent(forecast, budget)}% of the budget). "
                f"Used so far: {used}.", plan.plan_id))
    return found


# ---------- approvals ----------

def _pending_by_approver(data: InsightData) -> Counter:
    counts: Counter = Counter()
    for request in data.requests:
        if request.status == RequestStatus.PENDING_APPROVAL and request.approver_id:
            counts[request.approver_id] += 1
    for claim in data.claims:
        if claim.status == ClaimStatus.SUBMITTED and claim.approver_id:
            counts[claim.approver_id] += 1
    return counts


def _decision_days(data: InsightData) -> dict[str, list[int]]:
    days: dict[str, list[int]] = defaultdict(list)
    for request in data.requests:
        if (request.decided_on is not None and request.approver_id
                and request.status != RequestStatus.CANCELLED):
            days[request.approver_id].append((request.decided_on - request.created_on).days)
    manager_decided = (
        ClaimStatus.MANAGER_APPROVED, ClaimStatus.VERIFIED, ClaimStatus.PAID)
    for claim in data.claims:
        if (claim.decided_on is not None and claim.approver_id
                and claim.status in manager_decided):
            days[claim.approver_id].append((claim.decided_on - claim.submitted_on).days)
    return days


def approval_insights(data: InsightData) -> list[Insight]:
    found = []
    pending = _pending_by_approver(data)
    if pending:
        top = max(pending.values())
        names = ", ".join(
            _name(data, a) for a in sorted(a for a, c in pending.items() if c == top))
        severity = (InsightSeverity.WARNING if top >= config.INSIGHT_BOTTLENECK_PENDING
                    else InsightSeverity.INFO)
        found.append(Insight(
            InsightCategory.APPROVAL, severity,
            f"Most pending approvals ({top}): {names}.", "pending"))
    decisions = _decision_days(data)
    if decisions:
        averages = {a: sum(d) / len(d) for a, d in decisions.items()}
        slowest = max(averages.values())
        names = ", ".join(
            _name(data, a) for a in sorted(a for a, v in averages.items() if v == slowest))
        severity = (InsightSeverity.WARNING if slowest > config.INSIGHT_SLOW_DECISION_DAYS
                    else InsightSeverity.INFO)
        found.append(Insight(
            InsightCategory.APPROVAL, severity,
            f"Slowest approver: {names}, averaging {slowest:.1f} days to decide.", "slow"))
    return found


# ---------- reimbursements ----------

def claim_insights(data: InsightData) -> list[Insight]:
    cutoff = data.today - timedelta(days=config.INSIGHT_REPEAT_VENDOR_DAYS)
    groups: dict[str, list] = defaultdict(list)
    for claim in data.claims:
        if claim.status in (ClaimStatus.REJECTED, ClaimStatus.CANCELLED):
            continue
        if cutoff <= claim.submitted_on <= data.today:
            groups[claim.vendor.strip().casefold()].append(claim)
    found = []
    ordered = sorted(groups.values(), key=lambda g: (-len(g), g[0].vendor.casefold()))
    for group in ordered:
        if len(group) < config.INSIGHT_REPEAT_VENDOR_CLAIMS:
            continue
        total = sum(c.amount for c in group)
        employees = len({c.employee_id for c in group})
        found.append(Insight(
            InsightCategory.CLAIM, InsightSeverity.WARNING,
            f"Vendor {group[0].vendor} appears in {len(group)} claims from {employees} "
            f"employee(s) in the last {config.INSIGHT_REPEAT_VENDOR_DAYS} days "
            f"(total {total}). A company license may be cheaper.", group[0].vendor))
    return found


# ---------- question answers ----------

def most_ai_tokens_team(data: InsightData) -> str:
    today = data.today
    counts: Counter = Counter()
    for usage in data.usages:
        if (usage.used_on.year == today.year and usage.used_on.month == today.month
                and usage.used_on <= today):
            counts[_department(data, usage.employee_id)] += usage.total
    if not counts:
        return "No AI tokens have been used this month."
    top = max(counts.values())
    teams = ", ".join(sorted(d for d, c in counts.items() if c == top))
    return f"Most AI tokens this month ({top}): {teams}."


def most_pending_approvals(data: InsightData) -> str:
    pending = _pending_by_approver(data)
    if not pending:
        return "Nothing is waiting for approval."
    top = max(pending.values())
    names = ", ".join(
        _name(data, a) for a in sorted(a for a, c in pending.items() if c == top))
    return f"Most pending approvals ({top}): {names}."


def idle_ai_seats(data: InsightData) -> str:
    last_used = {}
    for usage in data.usages:
        if usage.used_on > data.today:
            continue
        key = (usage.plan_id, usage.employee_id)
        if key not in last_used or usage.used_on > last_used[key]:
            last_used[key] = usage.used_on
    idle = []
    for seat in data.seats:
        reference = max(last_used.get((seat.plan_id, seat.employee_id), seat.granted_on),
                        seat.granted_on)
        days = (data.today - reference).days
        if days >= config.IDLE_SEAT_DAYS:
            idle.append((seat.plan_id, seat.employee_id, days))
    if not idle:
        return f"Every AI seat was used in the last {config.IDLE_SEAT_DAYS} days."
    lines = [
        f"  - {plan_id}: {_name(data, employee_id)} (unused for {days} days)"
        for plan_id, employee_id, days in sorted(idle)
    ]
    return f"AI seats unused for {config.IDLE_SEAT_DAYS} days or more:\n" + "\n".join(lines)


def reimbursed_this_quarter(data: InsightData) -> str:
    today = data.today
    quarter = (today.month - 1) // 3
    paid = [
        c for c in data.claims
        if c.status == ClaimStatus.PAID and c.paid_on is not None
        and c.paid_on.year == today.year and (c.paid_on.month - 1) // 3 == quarter
        and c.paid_on <= today
    ]
    total = sum(c.approved_amount if c.approved_amount is not None else c.amount for c in paid)
    return f"Reimbursed in Q{quarter + 1} {today.year}: {total} across {len(paid)} paid claim(s)."