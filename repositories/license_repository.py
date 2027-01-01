from abc import ABC, abstractmethod

from models.license import License


class ILicenseRepository(ABC):
    @abstractmethod
    def add(self, lic: License) -> None:
        """Store a new license."""

    @abstractmethod
    def get(self, license_id: str) -> License | None:
        """Return the license with this ID, or None."""

    @abstractmethod
    def update(self, lic: License) -> None:
        """Save changes to an existing license."""

    @abstractmethod
    def list_all(self) -> list[License]:
        """Return all licenses."""


class InMemoryLicenseRepository(ILicenseRepository):
    def __init__(self) -> None:
        self._licenses: dict[str, License] = {}

    def add(self, lic: License) -> None:
        self._licenses[lic.license_id] = lic

    def get(self, license_id: str) -> License | None:
        return self._licenses.get(license_id)

    def update(self, lic: License) -> None:
        self._licenses[lic.license_id] = lic

    def list_all(self) -> list[License]:
        return list(self._licenses.values())
