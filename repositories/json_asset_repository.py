from datetime import date
from pathlib import Path

from models.asset import Asset, AssetStatus, AssetType
from repositories.asset_repository import InMemoryAssetRepository
from repositories.json_store import JsonFileStore


def asset_to_dict(asset: Asset) -> dict:
    return {
        "serial_number": asset.serial_number,
        "asset_type": asset.asset_type.value,
        "brand_model": asset.brand_model,
        "purchase_date": asset.purchase_date.isoformat(),
        "warranty_end": asset.warranty_end.isoformat(),
        "repair_count": asset.repair_count,
        "status": asset.status.value,
        "repair_started_on": (
            asset.repair_started_on.isoformat() if asset.repair_started_on else None),
    }


def asset_from_dict(data: dict) -> Asset:
    return Asset(
        serial_number=data["serial_number"],
        asset_type=AssetType(data["asset_type"]),
        brand_model=data["brand_model"],
        purchase_date=date.fromisoformat(data["purchase_date"]),
        warranty_end=date.fromisoformat(data["warranty_end"]),
        repair_count=data.get("repair_count", 0),
        status=AssetStatus(data["status"]),
        repair_started_on=(
            date.fromisoformat(data["repair_started_on"])
            if data.get("repair_started_on") else None),
    )


class JsonAssetRepository(InMemoryAssetRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        for record in self._store.load():
            asset = asset_from_dict(record)
            self._assets[asset.serial_number] = asset

    def add(self, asset: Asset) -> None:
        super().add(asset)
        self._save()

    def update(self, asset: Asset) -> None:
        super().update(asset)
        self._save()

    def _save(self) -> None:
        self._store.save([asset_to_dict(a) for a in self._assets.values()])
