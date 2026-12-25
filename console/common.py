from collections.abc import Callable
from datetime import date
from enum import Enum

from console.input_helpers import ask
from exceptions import AppError
from utils.dates import parse_date


def run_action(action: Callable[[], None]) -> None:
    try:
        action()
    except AppError as error:
        print(error)


def choose_enum(enum_class: type[Enum], label: str):
    options = ", ".join(item.value for item in enum_class)
    try:
        return enum_class(ask(f"{label} ({options}): ").upper())
    except ValueError:
        raise AppError(f"{label} must be one of: {options}") from None


def ask_optional(prompt: str) -> str | None:
    """Like ask, but pressing Enter is allowed and returns None."""
    value = input(prompt).strip()
    return value or None


def ask_optional_date(prompt: str) -> date | None:
    while True:
        text = input(prompt).strip()
        if not text:
            return None
        try:
            return parse_date(text)
        except AppError as error:
            print(error)
