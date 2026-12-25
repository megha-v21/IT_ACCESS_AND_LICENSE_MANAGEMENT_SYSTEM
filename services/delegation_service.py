from datetime import date

from exceptions import AppError
from models.delegation import Delegation
from models.employee import EmployeeStatus
from repositories.delegation_repository import IDelegationRepository
from repositories.employee_repository import IEmployeeRepository


class DelegationService:
    def __init__(
        self,
        delegations: IDelegationRepository,
        employees: IEmployeeRepository,
    ) -> None:
        self._delegations = delegations
        self._employees = employees

    def set_delegate(
        self, approver_id: str, delegate_id: str, start_date: date, end_date: date
    ) -> Delegation:
        approver = self._employees.get(approver_id.strip())
        if approver is None:
            raise AppError(f"Employee {approver_id.strip()} not found.")
        delegate = self._employees.get(delegate_id.strip())
        if delegate is None:
            raise AppError(f"Employee {delegate_id.strip()} not found.")
        if delegate.status != EmployeeStatus.ACTIVE:
            raise AppError(f"{delegate.name} is not active.")
        if delegate.employee_id == approver.employee_id:
            raise AppError("You cannot delegate to yourself.")
        if end_date < start_date:
            raise AppError("The end date cannot be before the start date.")
        delegation = Delegation(
            approver.employee_id, delegate.employee_id, start_date, end_date
        )
        self._delegations.add(delegation)
        return delegation

    def delegations_for(self, approver_id: str) -> list[Delegation]:
        return [
            d for d in self._delegations.list_all()
            if d.approver_id == approver_id.strip()
        ]
