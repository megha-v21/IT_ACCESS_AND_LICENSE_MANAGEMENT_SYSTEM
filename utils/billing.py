from datetime import date


def cycle_start(day: date, billing_day: int) -> date:
    """The first day of the billing cycle that contains `day`."""
    if day.day >= billing_day:
        return date(day.year, day.month, billing_day)
    if day.month == 1:
        return date(day.year - 1, 12, billing_day)
    return date(day.year, day.month - 1, billing_day)


def next_cycle_start(start: date) -> date:
    if start.month == 12:
        return date(start.year + 1, 1, start.day)
    return date(start.year, start.month + 1, start.day)


def cycle_length_days(start: date) -> int:
    return (next_cycle_start(start) - start).days
