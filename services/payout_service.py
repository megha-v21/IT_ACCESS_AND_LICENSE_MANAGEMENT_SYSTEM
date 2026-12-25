from abc import ABC, abstractmethod


class IPayoutService(ABC):
    @abstractmethod
    def pay(self, employee_id: str, amount: int, reference: str) -> str:
        """Pay the employee and return a confirmation message."""


class SimulatedPayoutService(IPayoutService):
    def pay(self, employee_id: str, amount: int, reference: str) -> str:
        return f"Simulated payout of {amount} to {employee_id} (ref {reference})"
