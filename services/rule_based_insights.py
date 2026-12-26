from collections import Counter, defaultdict
from fractions import Fraction
from services import operations_insights as operations

import config
from models.asset import AssetStatus, AssetType
from models.insights import (
    Insight,
    InsightCategory,
    InsightData,
    InsightQuestion,
    InsightSeverity,
)
from models.license import License
from services.insight_provider import IInsightProvider

_NUMBER_WORDS = (
    "zero", "one", "two", "three", "four", "five",
    "six", "seven", "eight", "nine", "ten",
)


def _count_word(count: int) -> str:
    return _NUMBER_WORDS[count] if count < len(_NUMBER_WORDS) else str(count)


def _join_clauses(clauses: list[str]) -> str:
    if len(clauses) == 1:
        return clauses[0]
    return ", ".join(clauses[:-1]) + ", and " + clauses[-1]


def _is_live(lic: License, today) -> bool:
    return lic.total_seats > 0 and lic.expiry_date >= today


def _is_underused(lic: License) -> bool:
    return (
        lic.total_seats > 0
        and lic.seats_used * 100 < config.INSIGHT_UNDERUSED_PERCENT * lic.total_seats
    )


def _monthly_seat_cost(lic: License) -> float:
    return lic.cost / lic.total_seats / config.INSIGHT_LICENSE_COST_MONTHS


def _label(asset_type: AssetType) -> str:
    return "other" if asset_type == AssetType.OTHERS else asset_type.value.lower()


class RuleBasedInsightProvider(IInsightProvider):
    def __init__(self) -> None:
        self._answers = {
            InsightQuestion.MOST_ASSETS: self._most_assets,
            InsightQuestion.LOWEST_UTILIZATION: self._lowest_utilization,
            InsightQuestion.MOST_LAPTOPS_DEPARTMENT: self._most_laptops_department,
            InsightQuestion.EXPIRING_THIS_MONTH: self._expiring_this_month,
            InsightQuestion.EXPIRING_THIS_MONTH: self._expiring_this_month,
            InsightQuestion.MOST_AI_TOKENS_TEAM: operations.most_ai_tokens_team,
            InsightQuestion.MOST_PENDING_APPROVALS: operations.most_pending_approvals,
            InsightQuestion.IDLE_AI_SEATS: operations.idle_ai_seats,
            InsightQuestion.REIMBURSED_THIS_QUARTER: operations.reimbursed_this_quarter,
        }

    def insights(self, data: InsightData) -> list[Insight]:
        return (
            self._unused_licenses(data)
            + self._asset_replacements(data)
            + self._cost_suggestions(data)
            + operations.ai_insights(data)
            + operations.approval_insights(data)
            + operations.claim_insights(data)
        )

    def answer(self, question: InsightQuestion, data: InsightData) -> str:
        return self._answers[question](data)

    # ---------- insights ----------

    def _unused_licenses(self, data: InsightData) -> list[Insight]:
        found = []
        for lic in data.licenses:
            if not _is_live(lic, data.today) or not _is_underused(lic):
                continue
            unused = lic.total_seats - lic.seats_used
            monthly = _monthly_seat_cost(lic) * unused
            found.append(Insight(
                InsightCategory.LICENSE, InsightSeverity.WARNING,
                f"{lic.software_name} ({lic.license_id}): only {lic.seats_used} of "
                f"{lic.total_seats} seats are in use ({lic.utilization_percent}%). "
                f"The {unused} unused seat(s) cost about {monthly:.2f} a month.",
                lic.license_id,
            ))
        return found

    def _asset_replacements(self, data: InsightData) -> list[Insight]:
        found = []
        max_days = config.INSIGHT_ASSET_MAX_AGE_YEARS * 365
        for asset in data.assets:
            if asset.status == AssetStatus.RETIRED:
                continue
            reasons = []
            age_days = (data.today - asset.purchase_date).days
            if age_days > max_days:
                reasons.append(f"it is {age_days // 365} years old")
            if asset.repair_count > config.INSIGHT_ASSET_MAX_REPAIRS:
                reasons.append(
                    f"it has been repaired {asset.repair_count} times")
            if reasons:
                found.append(Insight(
                    InsightCategory.ASSET, InsightSeverity.WARNING,
                    f"Replace {_label(asset.asset_type)} {asset.serial_number} "
                    f"({asset.brand_model}): {' and '.join(reasons)}.",
                    asset.serial_number,
                ))
        return found

    def _cost_suggestions(self, data: InsightData) -> list[Insight]:
        live = [lic for lic in data.licenses if _is_live(lic, data.today)]
        return (
            self._seat_reductions(live)
            + self._duplicate_licenses(live)
            + self._overlapping_software(live)
        )

    def _seat_reductions(self, live: list[License]) -> list[Insight]:
        found = []
        for lic in live:
            keep = max(lic.seats_used, 1)
            if not _is_underused(lic) or keep >= lic.total_seats:
                continue
            saving = _monthly_seat_cost(lic) * (lic.total_seats - keep)
            found.append(Insight(
                InsightCategory.COST, InsightSeverity.INFO,
                f"Reduce {lic.software_name} ({lic.license_id}) from "
                f"{lic.total_seats} to {keep} seats to save about {saving:.2f} a month.",
                lic.license_id,
            ))
        return found

    def _duplicate_licenses(self, live: list[License]) -> list[Insight]:
        groups: dict[str, list[License]] = defaultdict(list)
        for lic in live:
            groups[lic.software_name.strip().casefold()].append(lic)
        return [
            Insight(
                InsightCategory.COST, InsightSeverity.INFO,
                f"{len(group)} licenses exist for the same software, "
                f"{group[0].software_name} ({', '.join(l.license_id for l in group)}). "
                "Consider merging them into one.",
                group[0].license_id,
            )
            for group in groups.values() if len(group) > 1
        ]

    def _overlapping_software(self, live: list[License]) -> list[Insight]:
        found = []
        for group_name, keywords in config.INSIGHT_OVERLAP_GROUPS.items():
            names = {}
            for lic in live:
                lowered = lic.software_name.casefold()
                if any(keyword in lowered for keyword in keywords):
                    names.setdefault(lowered, lic.software_name)
            if len(names) >= 2:
                found.append(Insight(
                    InsightCategory.COST, InsightSeverity.INFO,
                    f"{group_name} tools overlap: {', '.join(names.values())}. "
                    "Consider consolidating on one.",
                    group_name,
                ))
        return found

    # ---------- risk summary ----------

    def risk_summary(self, data: InsightData) -> str:
        clauses = self._warranty_clauses(data) + self._license_clauses(data)
        if not clauses:
            return ("No risks found: no warranties or licenses expire soon "
                    "and no license is over-allocated.")
        sentence = _join_clauses(clauses) + "."
        return sentence[0].upper() + sentence[1:]

    def _warranty_clauses(self, data: InsightData) -> list[str]:
        days = config.INSIGHT_WARRANTY_DAYS
        counts: Counter = Counter()
        for asset in data.assets:
            if asset.status == AssetStatus.RETIRED:
                continue
            left = (asset.warranty_end - data.today).days
            if 0 <= left <= days:
                counts[_label(asset.asset_type)] += 1
        clauses = []
        for label, count in sorted(counts.items()):
            if count == 1:
                clauses.append(
                    f"one {label} warranty expires within {days} days")
            else:
                clauses.append(
                    f"{_count_word(count)} {label} warranties expire within {days} days")
        return clauses

    def _license_clauses(self, data: InsightData) -> list[str]:
        days = config.INSIGHT_LICENSE_EXPIRY_DAYS
        over = sum(1 for lic in data.licenses if lic.seats_used >
                   lic.total_seats)
        expired = sum(
            1 for lic in data.licenses if lic.expiry_date < data.today)
        soon = sum(
            1 for lic in data.licenses
            if 0 <= (lic.expiry_date - data.today).days <= days
        )
        clauses = []
        if over:
            clauses.append(
                "one license is over-allocated" if over == 1
                else f"{_count_word(over)} licenses are over-allocated")
        if soon:
            clauses.append(
                f"one license expires within {days} days" if soon == 1
                else f"{_count_word(soon)} licenses expire within {days} days")
        if expired:
            clauses.append(
                "one license has expired" if expired == 1
                else f"{_count_word(expired)} licenses have expired")
        return clauses

    # ---------- questions ----------

    @staticmethod
    def _person(data: InsightData, employee_id: str) -> str:
        employee = data.employees.get(employee_id)
        return f"{employee.name} ({employee_id})" if employee else employee_id

    def _most_assets(self, data: InsightData) -> str:
        counts = Counter(a.employee_id for a in data.active_assignments)
        if not counts:
            return "No assets are assigned right now."
        top = max(counts.values())
        holders = sorted(person for person,
                         count in counts.items() if count == top)
        names = ", ".join(self._person(data, person) for person in holders)
        return f"Most assets ({top}): {names}."

    def _lowest_utilization(self, data: InsightData) -> str:
        licenses = [lic for lic in data.licenses if lic.total_seats > 0]
        if not licenses:
            return "There are no licenses yet."
        lowest = min(Fraction(lic.seats_used, lic.total_seats)
                     for lic in licenses)
        lines = [
            f"Lowest utilization: {lic.software_name} ({lic.license_id}) at "
            f"{lic.utilization_percent}% ({lic.seats_used} of {lic.total_seats} seats)."
            for lic in licenses
            if Fraction(lic.seats_used, lic.total_seats) == lowest
        ]
        return "\n".join(lines)

    def _most_laptops_department(self, data: InsightData) -> str:
        by_serial = {asset.serial_number: asset for asset in data.assets}
        counts: Counter = Counter()
        for assignment in data.active_assignments:
            asset = by_serial.get(assignment.serial_number)
            if asset is None or asset.asset_type != AssetType.LAPTOP:
                continue
            employee = data.employees.get(assignment.employee_id)
            counts[employee.department if employee else "Unknown"] += 1
        if not counts:
            return "No laptops are assigned right now."
        top = max(counts.values())
        departments = ", ".join(
            sorted(d for d, c in counts.items() if c == top))
        return f"Most laptops ({top}): {departments}."

    def _expiring_this_month(self, data: InsightData) -> str:
        today = data.today

        def this_month(day) -> bool:
            return day.year == today.year and day.month == today.month and day >= today

        lines = []
        for asset in sorted(data.assets, key=lambda a: a.warranty_end):
            if asset.status != AssetStatus.RETIRED and this_month(asset.warranty_end):
                lines.append(
                    f"Warranty: {_label(asset.asset_type)} {asset.serial_number} "
                    f"({asset.brand_model}) on {asset.warranty_end}")
        for lic in sorted(data.licenses, key=lambda l: l.expiry_date):
            if this_month(lic.expiry_date):
                lines.append(
                    f"License: {lic.software_name} ({lic.license_id}) on {lic.expiry_date}")
        if not lines:
            return "Nothing else expires this month."
        return "Expiring this month:\n" + "\n".join(f"  - {line}" for line in lines)
