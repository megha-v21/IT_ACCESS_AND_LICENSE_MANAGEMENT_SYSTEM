from abc import ABC, abstractmethod

from exceptions import AppError
from models.license import License


class ISeatPolicy(ABC):
    @abstractmethod
    def check_allocation(self, lic: License) -> bool:
        """Raise AppError if a new seat is not allowed.
        Return True if it is allowed but over the seat limit (to be flagged)."""


class StrictSeatPolicy(ISeatPolicy):
    def check_allocation(self, lic: License) -> bool:
        if lic.seats_used >= lic.total_seats:
            raise AppError(f"{lic.software_name} has no free seats")
        return False


class WarnOnlySeatPolicy(ISeatPolicy):
    def check_allocation(self, lic: License) -> bool:
        return lic.seats_used >= lic.total_seats
