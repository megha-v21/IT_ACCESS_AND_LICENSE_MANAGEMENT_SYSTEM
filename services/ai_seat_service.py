from datetime import date

from exceptions import AppError
from models.ai_seat import AISeat
from models.employee import EmployeeStatus
from repositories.ai_seat_repository import IAISeatRepository
from repositories.employee_repository import IEmployeeRepository
from services.ai_plan_service import AIPlanService


class AISeatService:
    def __init__(
        self,
        plans: AIPlanService,
        seats: IAISeatRepository,
        employees: IEmployeeRepository,
    ) -> None:
        self._plans = plans
        self._seats = seats
        self._employees = employees

    def grant(self, plan_id: str, employee_id: str, today: date) -> AISeat:
        plan = self._plans.get_plan(plan_id)
        employee = self._employees.get(employee_id.strip())
        if employee is None:
            raise AppError(f"Employee {employee_id.strip()} not found.")
        if employee.status != EmployeeStatus.ACTIVE:
            raise AppError(f"{employee.name} is not active.")
        if self._seats.get(plan.plan_id, employee.employee_id) is not None:
            raise AppError(
                f"{employee.name} already has access to {plan.plan_id}."
            )
        seat = AISeat(plan.plan_id, employee.employee_id, today)
        self._seats.add(seat)
        return seat

    def revoke(self, plan_id: str, employee_id: str) -> None:
        plan = self._plans.get_plan(plan_id)
        employee_id = employee_id.strip()
        if self._seats.get(plan.plan_id, employee_id) is None:
            raise AppError(f"{employee_id} has no access to {plan.plan_id}.")
        self._seats.remove(plan.plan_id, employee_id)

    def revoke_all_for(self, employee_id: str) -> list[str]:
        """Remove every AI seat the employee holds. Returns the plan IDs."""
        employee_id = employee_id.strip()
        revoked = []
        for seat in self._seats.list_all():
            if seat.employee_id == employee_id:
                self._seats.remove(seat.plan_id, employee_id)
                revoked.append(seat.plan_id)
        return revoked

    def holders(self, plan_id: str) -> list[AISeat]:
        plan = self._plans.get_plan(plan_id)
        return self._seats.list_for_plan(plan.plan_id)

    def plans_held_by(self, employee_id: str) -> list[str]:
        return [
            s.plan_id for s in self._seats.list_all()
            if s.employee_id == employee_id.strip()
        ]
