import json
from abc import ABC, abstractmethod
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterator

from models.audit import AuditEntry

SYSTEM_ACTOR = "SYSTEM"


class IAuditLog(ABC):
    @abstractmethod
    def record(self, action: str, details: str = "") -> AuditEntry:
        """Write one entry for the current actor."""

    @abstractmethod
    def set_actor(self, actor_id: str | None) -> None:
        """Set who the following entries are attributed to (None = the system)."""

    @abstractmethod
    def recent(self, limit: int) -> list[AuditEntry]:
        """Return the newest entries first."""

    @abstractmethod
    def all_entries(self) -> list[AuditEntry]:
        """Return every entry, oldest first."""

    @contextmanager
    def acting_as(self, actor_id: str) -> Iterator[None]:
        self.set_actor(actor_id)
        try:
            yield
        finally:
            self.set_actor(None)


class InMemoryAuditLog(IAuditLog):
    def __init__(self, clock: Callable[[], datetime] = datetime.now) -> None:
        self._clock = clock
        self._actor: str | None = None
        self._entries: list[AuditEntry] = []

    def record(self, action: str, details: str = "") -> AuditEntry:
        entry = AuditEntry(
            self._clock().replace(microsecond=0),
            self._actor or SYSTEM_ACTOR,
            action,
            details,
        )
        self._persist(entry)
        self._entries.append(entry)
        return entry

    def set_actor(self, actor_id: str | None) -> None:
        self._actor = actor_id

    def recent(self, limit: int) -> list[AuditEntry]:
        if limit <= 0:
            return []
        return list(reversed(self._entries[-limit:]))

    def all_entries(self) -> list[AuditEntry]:
        return list(self._entries)

    def _persist(self, entry: AuditEntry) -> None:
        """Hook for subclasses that save entries."""


class FileAuditLog(InMemoryAuditLog):
    """Keeps one JSON object per line and loads the existing lines on start."""

    def __init__(
        self, path: Path, clock: Callable[[], datetime] = datetime.now
    ) -> None:
        super().__init__(clock)
        self._path = Path(path)
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        with self._path.open(encoding="utf-8") as file:
            for line in file:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    self._entries.append(AuditEntry(
                        datetime.fromisoformat(data["timestamp"]),
                        data["actor"], data["action"], data.get("details", ""),
                    ))
                except (ValueError, KeyError):
                    continue  # skip a damaged line instead of failing at startup

    def _persist(self, entry: AuditEntry) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps({
            "timestamp": entry.timestamp.isoformat(),
            "actor": entry.actor,
            "action": entry.action,
            "details": entry.details,
        })
        with self._path.open("a", encoding="utf-8") as file:
            file.write(line + "\n")
