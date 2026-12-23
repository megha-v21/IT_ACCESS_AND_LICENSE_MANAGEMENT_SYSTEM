from datetime import date

from exceptions import AppError
from models.employee import Employee, EmployeeStatus
from models.request import Request
from repositories.delegation_repository import IDelegationRepository
from repositories.employee_repository import IEmployeeRepository
from repositories.project_repository import IProjectRepository


class ApproverService:
    def __init__(
        self,
        employees: IEmployeeRepository,
        projects: IProjectRepository,
        delegations: IDelegationRepository,
    ) -> None:
        self._employees = employees
        self._projects = projects
        self._delegations = delegations

    def find_approver(
        self, employee: Employee, project_id: str | None
    ) -> Employee:
        """The person a new request belongs to. Delegation is applied later."""
        approver_id = self._base_approver_id(employee, project_id)

        # Nobody approves their own request: go one level up.
        if approver_id == employee.employee_id:
            if employee.manager_id is None:
                raise AppError(
                    "No one above you can approve this request. "
                    "Contact an administrator."
                )
            approver_id = employee.manager_id

        approver = self._employees.get(approver_id)
        if approver is None or approver.status != EmployeeStatus.ACTIVE:
            raise AppError(f"Approver {approver_id} is not available.")
        if approver.employee_id == employee.employee_id:
            raise AppError("You cannot approve your own request.")
        return approver

    def acting_approver_id(self, approver_id: str, today: date) -> str:
        """Who is covering for approver_id today: their delegate, or themselves."""
        delegation = self._delegations.active_for(approver_id, today)
        return delegation.delegate_id if delegation else approver_id

    def may_decide(self, request: Request, person_id: str, today: date) -> bool:
        person = self._employees.get(person_id)
        if person is None or person.status != EmployeeStatus.ACTIVE:
            return False
        if person.employee_id == request.employee_id:
            return False  # nobody decides their own request
        if person.employee_id == request.approver_id:
            return True
        delegation = self._delegations.active_for(request.approver_id, today)
        return (
            delegation is not None
            and delegation.delegate_id == person.employee_id
        )

    def _base_approver_id(self, employee: Employee, project_id: str | None) -> str:
        if project_id:
            project = self._projects.get(project_id)
            if project is None:
                raise AppError(f"Project {project_id} does not exist.")
            return project.manager_id
        if employee.manager_id is None:
            raise AppError(
                "You have no manager assigned. Contact an administrator.")
        return employee.manager_id
