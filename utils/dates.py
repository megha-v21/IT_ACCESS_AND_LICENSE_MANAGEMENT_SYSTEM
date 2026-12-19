from datetime import date, datetime

from exceptions import AppError


def parse_date(text: str) -> date:
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise AppError("wrong format for date. Expected format is YYYY-MM-DD")
