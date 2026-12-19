from datetime import date

from utils.dates import parse_date
from exceptions import AppError


def ask(prompt: str) -> str:
    while True:
        value = input(prompt).strip()
        if not value:
            print("Input cannot be empty. Please try again.")
            continue
        return value


def ask_int(prompt: str) -> int:
    while True:
        raw = input(prompt).strip()
        try:
            return int(raw)
        except ValueError:
            print("Invalid input. Please enter an integer.")


def ask_date(prompt: str) -> str:
    while True:
        raw = input(prompt).strip()
        try:
            return parse_date(raw)
        except AppError as error:
            print(error)
