import json
from pathlib import Path

from exceptions import AppError


class JsonFileStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> list[dict]:
        if not self._path.exists():
            return []
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            raise AppError(f"Data file {self._path} is corrupted.") from None

    def save(self, records: list[dict]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self._path.with_suffix(".tmp")
        temp_path.write_text(json.dumps(records, indent=2), encoding="utf-8")
        temp_path.replace(self._path)