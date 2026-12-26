# IT Asset and License Management System

A console application for tracking company IT assets, software licenses, AI plans and
token budgets, access requests, and expense reimbursements. It is written in Python
using only the standard library, with a layered, object-oriented design and
JSON file persistence.

## Contents

1. [Features](#features)
2. [Setup](#setup)
3. [Usage](#usage)
4. [Project layout](#project-layout)
5. [Design decisions](#design-decisions)
6. [Business rules and settings](#business-rules-and-settings)
7. [Running the tests](#running-the-tests)
8. [Development workflow](#development-workflow)
9. [Known limitations](#known-limitations)

## Features

| Area | What it does |
| --- | --- |
| Employees and login | Four roles (Admin, Manager, Employee, Finance). Passwords are stored as salted PBKDF2 hashes. Reporting lines, offboarding status. |
| Assets | Add assets with warranty dates. Lifecycle `AVAILABLE`, `ASSIGNED`, `IN_REPAIR`, `RETIRED` enforced by one transition table. |
| Assignments | Assign, return (good or damaged), replace. One asset per type per employee. Optional return-by date for temporary loans. Full history. |
| Licenses | Seats, expiry, renewal, over-allocation warnings through a replaceable seat policy. |
| Offboarding | Checklist of assets, license seats, AI access and open requests. An employee cannot be marked `EXITED` while holding anything. |
| Requests and approvals | Asset, license, AI access and AI token-increase requests. Direct-manager or project-manager approval, delegation while on leave, reminders after 2 days, escalation after 5, expiry of unfulfilled approvals after 14. |
| AI plans and budgets | Plans with monthly token budgets, allocation to departments or users, usage recording and bulk import, threshold alerts (50, 80, 100 percent), month-end forecast, idle-seat and heavy-user detection, overage policies, top-ups. |
| Reimbursements | Claims with window, duplicate-receipt and monthly-limit rules. Manager approval (reduced amounts allowed), finance verification, simulated payout, hardware registered as a company asset, one resubmission after rejection. |
| Notifications | Console, file log and simulated email channels behind one interface. |
| Alerts and rules | Warranty and license expiry, over-allocation, assets stuck in repair for more than 14 days, overdue temporary assignments, leaving employees who still hold assets, unpaid claims flagged for finance, claim status and payment notices. |
| Insights | Rule-based insights and plain-English risk summary, question commands, AI spend, budget forecast, approval bottlenecks, repeated-vendor claims. The provider is replaceable. |
| Audit log | Every action taken from the menus is recorded with who did it and when. |
| Dashboard | Shown to the admin after login: assets by status, license utilization, active alerts, pending offboardings, recent activities. |

## Setup

Requirements: Python 3.12 or newer. No third-party packages are needed.

```powershell
git clone https://github.com/megha-v21/IT_ACCESS_AND_LICENSE_MANAGEMENT_SYSTEM.git
cd IT_ACCESS_AND_LICENSE_MANAGEMENT_SYSTEM
python -m venv .venv
.venv\Scripts\Activate.ps1
python main.py
```

On macOS or Linux, activate the environment with `source .venv/bin/activate`.

On the first run the application creates the `data` folder (set by `DATA_DIR` in
`config.py`) and seeds one administrator:

| Employee ID | Password |
| --- | --- |
| `A001` | `admin123` |

These are demo credentials only. Change the password before any real use.

## Usage

Start the program with `python main.py`, log in, and use the numbered menus. Type the
number of an option and press Enter. Dates are entered as `YYYY-MM-DD`.

**Administrator.** After login the dashboard is printed, then the admin menu opens. It
covers employees, assets, assignments, licenses, offboarding, reports, alerts, requests
and fulfilment, projects and delegation, AI plans and budgets, reimbursement claims,
insights, and a dashboard and audit log option.

**Manager, Employee and Finance.** These users get a smaller menu: requests and
approvals, and reimbursement claims. Finance users also get a Finance menu for
verifying and paying claims. A manager sees the requests and claims that are waiting
for their decision in the same menus.

### A quick walkthrough

1. Log in as `A001`. Add a manager, an employee who reports to the manager, and a
   finance user (choose the `FINANCE` role).
2. Add an asset, then assign it to the employee. Give it a return-by date in the past
   to see an overdue-return alert on the dashboard.
3. As the employee, request a license. As the manager, approve it. As the admin,
   fulfil it from the requests menu.
4. Add an AI plan, allocate tokens, grant a seat, record usage, and run the checks to
   see threshold alerts.
5. As the employee, submit an `AI_SUBSCRIPTION` claim for 1800. A note says the monthly
   limit is 1500. The manager approves 1500 with a comment, finance verifies, then pays.
6. As the admin, open the insights menu, ask a question, and read the audit log.

### Where data is kept

Each module saves to its own JSON file in `data`: employees, assets, assignments,
licenses, projects, delegations, requests, AI plans, allocations, AI seats, usage,
top-ups and claims. Alerts go to a log file and the audit log is saved as
`data/audit.log`, one JSON entry per line. Employee files contain password hashes, so
the data folder is listed in `.gitignore` and must never be committed.

## Project layout

```
main.py                 Builds every service and starts the console
config.py               All thresholds, limits and file names
exceptions.py           AppError, raised by services for any rule violation
models/                 Plain dataclasses and enums (no logic beyond their own state)
repositories/           Storage interfaces, in-memory versions, JSON versions
services/               Business rules; no printing and no input
console/                Menus, input helpers, and the AppContext that holds the services
utils/                  Dates, billing cycles, password hashing
tests/                  unittest suites for every layer
```

Key services:

| File | Purpose |
| --- | --- |
| `asset_service.py`, `assignment_service.py` | Asset lifecycle, assignments, repairs |
| `license_service.py`, `seat_allocator.py`, `seat_policy.py` | Licenses and seat rules |
| `offboarding_service.py`, `holdings_service.py` | Leaving employees and what they hold |
| `request_service.py`, `approver_service.py`, `fulfilment_service.py` | Requests, approval routing, fulfilment |
| `request_maintenance_service.py`, `request_alert_publisher.py` | Reminders, escalation, expiry |
| `ai_plan_service.py`, `token_budget_service.py`, `token_usage_service.py` | AI plans, budgets, usage |
| `budget_status_service.py`, `overage_policy.py`, `top_up_service.py` | Thresholds, forecast, overage, top-ups |
| `reimbursement_service.py`, `claim_rules.py`, `payout_service.py` | Claims and payment |
| `alert_service.py`, `notification_service.py`, `claim_notifier.py` | Alerts and notification channels |
| `insight_provider.py`, `rule_based_insights.py`, `operations_insights.py`, `insight_service.py` | Insights |
| `audit_log.py`, `audited.py`, `audit_actions.py`, `dashboard_service.py` | Audit log and dashboard |

## Design decisions

**Layers with one direction of dependency.** Console calls services, services call
repository interfaces, and models depend on nothing. Services never print or read input,
and the console never contains a business rule. A service reports a problem by raising
`AppError`, and the console shows the message and returns to the menu.

**SOLID in practice.**
- Single responsibility: for example `ApproverService` only decides who may approve,
  `ClaimRule` classes each check one rule, and `DashboardService` only collects data.
- Open for extension: new behaviour is added by writing a new class behind an
  interface, not by editing the callers.
- Dependency inversion: services receive abstractions in their constructors. The wiring
  happens in one place, `main.py`.

**Replaceable behaviour behind interfaces.**

| Interface | Implementations |
| --- | --- |
| `IAssetRepository` and the other repositories | In-memory (used by tests) and JSON file |
| `INotificationService` | Console, file log, simulated email, multi-channel |
| `ISeatPolicy` | Strict and warn-only seat policies |
| `IOveragePolicy` | Hard cap, soft cap, top-up required |
| `IClaimRule` | Claim window, duplicate receipt, category limit |
| `IPayoutService` | Simulated payout |
| `IUsageSource` | Manual entry, JSON file import |
| `IInsightProvider` | Rule-based provider. An external AI adapter could replace it without touching any business service. |
| `IAuditLog` | In-memory and file-backed |

**One transition table per state machine.** Assets, requests and claims each define
their allowed status changes in one table, and a single `change_status` method applies
it. Invalid moves, such as `ASSIGNED` to `IN_REPAIR` outside a damaged return, are
rejected in one place.

**Dates are passed in, never read inside a service.** Services receive `today` as a
parameter, so every time-based rule (expiry, reminders, billing cycles, repair age) is
tested with fixed dates. Only the console reads the clock.

**Delegation is applied at decision time.** A request always stores its real approver.
When someone decides it, `ApproverService.may_decide` allows the approver or their
active delegate. Delegating never loses track of who owned the request.

**Wrappers instead of edits for cross-cutting behaviour.** The audit log and claim
notifications are added by wrapping a service (`Audited`, `ClaimNotifier`) in
`main.py`. The services themselves are unchanged and unaware. Only the first argument
or two of each audited call is logged, so passwords never reach the audit log.

**Safe persistence.** JSON repositories load in the constructor and rewrite the whole
file through a temporary file and an atomic replace, so a crash cannot leave a half-written
file.

**Money and token counts are integers.** Threshold and share checks use integer
arithmetic (for example `used * 100 < percent * limit`), which avoids floating-point
surprises at the boundaries.

**Business choices worth knowing.**
- A claim over the monthly limit is accepted at submission with a warning. The manager's
  approval is capped at the remaining limit.
- A hardware claim cannot be paid until the device is registered as an asset, and one
  asset cannot back two claims.
- Rejected and cancelled claims no longer count towards duplicates or limits.
- A claimant who is a manager has the claim routed to their own manager. Nobody can
  process their own request or claim.
- Leaving employees who hold assets or have unpaid claims appear as alerts and on the
  dashboard until resolved.

## Business rules and settings

The values below live in `config.py`, so a threshold can be changed without touching
any logic.

| Rule | Value |
| --- | --- |
| Expiry alerts | Warranties and licenses at 30, 15 and 7 days, and when expired |
| Request reminder, escalation, expiry | 2 days, 5 days, 14 days after approval |
| Asset stuck in repair | More than 14 days (`REPAIR_OVERDUE_DAYS`) |
| Claim submission window | 30 days from the purchase date |
| Monthly claim limits | `CLAIM_CATEGORY_MONTHLY_LIMITS` (AI subscription 1500; the others are adjustable assumptions) |
| AI token alerts | 50, 80 and 100 percent (`TOKEN_ALERT_THRESHOLDS`) |
| Idle AI seat | 30 days without use (`IDLE_SEAT_DAYS`) |
| Heavy AI user | More than 3 times the average of their team (`HEAVY_USER_FACTOR`) |
| Insights | Thresholds for unused licenses, asset age and repairs, approval delays and repeated vendors, all prefixed `INSIGHT_` |

## Running the tests

```powershell
python -m unittest
```

The suite contains more than 400 tests built on the standard `unittest` module. It
covers models, repositories (in-memory and JSON round trips), every service, the
insight rules, the audit wrapper, the dashboard, and the wiring in `main.py`
(including a restart test that checks state survives a reload). A single file runs with
`python -m unittest tests.test_reimbursement_flow`.

## Development workflow

Work was done on short-lived feature branches created from `develop`, for example
`feature/ai-budgets`, `feature/reimbursements`, `feature/insights` and
`feature/dashboard-and-rules`. Each branch was merged into `develop` through a pull
request, and `develop` is merged into `main` for a release. Commit messages follow
the `feat:`, `fix:`, `docs:` convention.

## Known limitations

- The "asset in repair for more than 14 days" rule measures from the date the repair
  was recorded. Repairs sent from the menu use the date the action was taken.
- Employees in offboarding can still submit claims until they are marked `EXITED`.
  There is no separate exit-date field.
- Unpaid claims for a leaving employee are reported through the alert engine and the
  dashboard rather than as a step inside the offboarding checklist.
- Notifications and payouts are simulated: email is printed, and payments are recorded
  with a reference but not sent anywhere.
- The license cost is assumed to cover 12 months (`INSIGHT_LICENSE_COST_MONTHS`) when
  estimating the monthly cost of unused seats.
- It is a single-user console application. Several people using the same data files at
  once is not supported.
- Logins are not written to the audit log; only actions taken from the menus are.
