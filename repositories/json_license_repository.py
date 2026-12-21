from datetime import date
from pathlib import Path

from models.license import License
from repositories.json_store import JsonFileStore
from repositories.license_repository import InMemoryLicenseRepository


def license_to_dict(lic: License) -> dict:
    return {
        "license_id": lic.license_id,
        "software_name": lic.software_name,
        "total_seats": lic.total_seats,
        "expiry_date": lic.expiry_date.isoformat(),
        "cost": lic.cost,
        "holders": list(lic.holders),
    }


def license_from_dict(data: dict) -> License:
    return License(
        license_id=data["license_id"],
        software_name=data["software_name"],
        total_seats=data["total_seats"],
        expiry_date=date.fromisoformat(data["expiry_date"]),
        cost=data["cost"],
        holders=list(data.get("holders", [])),
    )


class JsonLicenseRepository(InMemoryLicenseRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        for record in self._store.load():
            lic = license_from_dict(record)
            self._licenses[lic.license_id] = lic

    def add(self, lic: License) -> None:
        super().add(lic)
        self._save()

    def update(self, lic: License) -> None:
        super().update(lic)
        self._save()

    def _save(self) -> None:
        self._store.save([license_to_dict(lic)
                         for lic in self._licenses.values()])
