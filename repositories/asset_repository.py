from abc import ABC, abstractmethod

from models.assets import Asset


class IAssetRepository(ABC):
    @abstractmethod
    def add(self, asset: Asset) -> None:
        """Store a new asset."""

    @abstractmethod
    def get(self, serial_number: str) -> Asset | None:
        """Return the asset with this serial number, or None."""

    @abstractmethod
    def update(self, asset: Asset) -> None:
        """Save changes to an existing asset."""

    @abstractmethod
    def list_all(self) -> list[Asset]:
        """Return all assets."""


class InMemoryAssetRepository(IAssetRepository):
    def __init__(self) -> None:
        self._assets: dict[str, Asset] = {}

    def add(self, asset: Asset) -> None:
        self._assets[asset.serial_number] = asset

    def get(self, serial_number: str) -> Asset | None:
        return self._assets.get(serial_number)

    def update(self, asset: Asset) -> None:
        self._assets[asset.serial_number] = asset

    def list_all(self) -> list[Asset]:
        return list(self._assets.values())
