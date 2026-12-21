from collections.abc import Callable
from enum import Enum

from console.input_helpers import ask
from exceptions import AppError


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
