from datetime import date

from exceptions import AppError
from models.employee import Employee, EmployeeStatus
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
        self, employee: Employee, project_id: str | None, today: date
    ) -> Employee:
        approver_id = self._base_approver_id(employee, project_id)

        # Nobody approves their own request: go one level up.
        if approver_id == employee.employee_id:
            if employee.manager_id is None:
                raise AppError(
                    "No one above you can approve this request. "
                    "Contact an administrator."
                )
            approver_id = employee.manager_id

        # If the approver has handed over their approvals, use the delegate.
        delegation = self._delegations.active_for(approver_id, today)
        if delegation is not None:
            approver_id = delegation.delegate_id

        approver = self._employees.get(approver_id)
        if approver is None or approver.status != EmployeeStatus.ACTIVE:
            raise AppError(f"Approver {approver_id} is not available.")
        if approver.employee_id == employee.employee_id:
            raise AppError("You cannot approve your own request.")
        return approver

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
