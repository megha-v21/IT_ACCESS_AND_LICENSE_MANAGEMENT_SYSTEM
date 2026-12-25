import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from exceptions import AppError
from utils.dates import parse_date


@dataclass(frozen=True)
class UsageEntry:
    plan_id: str
    employee_id: str
    model: str
    tokens_in: int
    tokens_out: int
    used_on: date


class IUsageSource(ABC):
    @abstractmethod
    def read(self) -> list[UsageEntry]:
        """Return every usage entry this source holds."""


class ManualUsageSource(IUsageSource):
    def __init__(self, entries: list[UsageEntry]) -> None:
        self._entries = list(entries)

    def read(self) -> list[UsageEntry]:
        return list(self._entries)


class JsonFileUsageSource(IUsageSource):
    """Reads a JSON list of {plan_id, employee_id, model, tokens_in, tokens_out, used_on}."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> list[UsageEntry]:
        if not self._path.exists():
            raise AppError(f"File {self._path} was not found.")
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            raise AppError(f"File {self._path} is not valid JSON.") from None
        if not isinstance(data, list):
            raise AppError("The usage file must contain a list of records.")
        return [self._entry(i, record) for i, record in enumerate(data, 1)]

    @staticmethod
    def _entry(position: int, record: object) -> UsageEntry:
        if not isinstance(record, dict):
            raise AppError(f"Record {position} is not an object.")
        try:
            tokens_in, tokens_out = record["tokens_in"], record["tokens_out"]
            for value in (tokens_in, tokens_out):
                if isinstance(value, bool) or not isinstance(value, int):
                    raise AppError(
                        f"Record {position}: token counts must be whole numbers.")
            return UsageEntry(
                plan_id=str(record["plan_id"]),
                employee_id=str(record["employee_id"]),
                model=str(record["model"]),
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                used_on=parse_date(str(record["used_on"])),
            )
        except KeyError as missing:
            raise AppError(
                f"Record {position} is missing {missing}.") from None
        except AppError as error:
            if str(error).startswith(f"Record {position}"):
                raise
            raise AppError(f"Record {position}: {error}") from None


@dataclass(frozen=True)
class ImportReport:
    imported: int
    failures: list[str]


class UsageImportService:
    def __init__(self, usage_service) -> None:
        self._usage = usage_service  # anything with record_usage(...)

    def import_from(self, source: IUsageSource) -> ImportReport:
        imported = 0
        failures: list[str] = []
        for position, entry in enumerate(source.read(), 1):
            try:
                self._usage.record_usage(
                    entry.plan_id, entry.employee_id, entry.model,
                    entry.tokens_in, entry.tokens_out, entry.used_on,
                )
                imported += 1
            except AppError as error:
                failures.append(f"Record {position}: {error}")
        return ImportReport(imported, failures)
