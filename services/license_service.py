from datetime import date

from exceptions import AppError
from models.license import License
from repositories.license_repository import ILicenseRepository


class LicenseService:
    def __init__(self, repository: ILicenseRepository) -> None:
        self._repository = repository

    def add_license(
        self,
        license_id: str,
        software_name: str,
        total_seats: int,
        expiry_date: date,
        cost: int,
    ) -> License:
        license_id = license_id.strip()
        software_name = software_name.strip()
        if not license_id or not software_name:
            raise AppError("License ID and software name are required.")
        if total_seats < 1:
            raise AppError("Total seats must be at least 1.")
        if cost < 0:
            raise AppError("Cost cannot be negative.")
        if self._repository.get(license_id) is not None:
            raise AppError(f"License {license_id} already exists.")
        lic = License(license_id, software_name,
                      total_seats, expiry_date, cost)
        self._repository.add(lic)
        return lic

    def get_license(self, license_id: str) -> License:
        lic = self._repository.get(license_id.strip())
        if lic is None:
            raise AppError(f"License {license_id.strip()} not found.")
        return lic

    def list_licenses(self) -> list[License]:
        return self._repository.list_all()

    def save(self, lic: License) -> None:
        self._repository.update(lic)

    def renew_license(self, license_id: str, new_expiry: date) -> License:
        lic = self.get_license(license_id)
        if new_expiry <= lic.expiry_date:
            raise AppError(
                f"New expiry must be after the current expiry ({lic.expiry_date}).")
        lic.expiry_date = new_expiry
        self._repository.update(lic)
        return lic

    def licenses_held_by(self, employee_id: str) -> list[License]:
        return [lic for lic in self._repository.list_all() if employee_id in lic.holders]
