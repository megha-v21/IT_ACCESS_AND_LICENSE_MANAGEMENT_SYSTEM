from datetime import date

from exceptions import AppError
from models.asset import Asset, AssetStatus, AssetType
from repositories.asset_repository import IAssetRepository

ALLOWED_TRANSITIONS: dict[AssetStatus, set[AssetStatus]] = {
    AssetStatus.AVAILABLE: {AssetStatus.ASSIGNED, AssetStatus.IN_REPAIR, AssetStatus.RETIRED},
    AssetStatus.ASSIGNED: {AssetStatus.AVAILABLE, AssetStatus.IN_REPAIR},
    AssetStatus.IN_REPAIR: {AssetStatus.AVAILABLE, AssetStatus.RETIRED},
    AssetStatus.RETIRED: set(),
}


class AssetService:
    def __init__(self, repository: IAssetRepository) -> None:
        self._repository = repository

    def add_asset(
        self,
        serial_number: str,
        asset_type: AssetType,
        brand_model: str,
        purchase_date: date,
        warranty_end: date,
    ) -> Asset:
        serial_number = serial_number.strip()
        brand_model = brand_model.strip()
        if not serial_number or not brand_model:
            raise AppError("Serial number and brand/model are required.")
        if self._repository.get(serial_number) is not None:
            raise AppError(f"Asset {serial_number} already exists.")
        if warranty_end < purchase_date:
            raise AppError(
                "Warranty end date cannot be before the purchase date.")
        asset = Asset(serial_number, asset_type, brand_model,
                      purchase_date, warranty_end)
        self._repository.add(asset)
        return asset

    def get_asset(self, serial_number: str) -> Asset:
        asset = self._repository.get(serial_number.strip())
        if asset is None:
            raise AppError(f"Asset {serial_number.strip()} not found.")
        return asset

    def list_assets(self) -> list[Asset]:
        return self._repository.list_all()

    def change_status(
        self,
        serial_number: str,
        new_status: AssetStatus,
        via_return: bool = False,
        on: date | None = None,
    ) -> Asset:
        asset = self.get_asset(serial_number)
        old_status = asset.status
        allowed = new_status in ALLOWED_TRANSITIONS[old_status]
        if old_status == AssetStatus.ASSIGNED and new_status == AssetStatus.IN_REPAIR:
            allowed = via_return  # ASSIGNED -> IN_REPAIR only through a damaged return
        if not allowed:
            raise AppError(
                f"Cannot move asset {asset.serial_number} from "
                f"{old_status.value} to {new_status.value}"
            )
        if new_status == AssetStatus.IN_REPAIR:
            asset.repair_count += 1
            asset.repair_started_on = on or date.today()
        elif old_status == AssetStatus.IN_REPAIR:
            asset.repair_started_on = None
        asset.status = new_status
        self._repository.update(asset)
        return asset

    def send_for_repair(self, serial_number: str, on: date | None = None) -> Asset:
        return self.change_status(serial_number, AssetStatus.IN_REPAIR, on=on)

    def mark_repair_complete(self, serial_number: str) -> Asset:
        asset = self.get_asset(serial_number)
        if asset.status != AssetStatus.IN_REPAIR:
            raise AppError(f"Asset {asset.serial_number} is not in repair.")
        return self.change_status(serial_number, AssetStatus.AVAILABLE)

    def retire(self, serial_number: str) -> Asset:
        return self.change_status(serial_number, AssetStatus.RETIRED)
