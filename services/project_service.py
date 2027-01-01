from exceptions import AppError
from models.employee import EmployeeStatus
from models.project import Project
from repositories.employee_repository import IEmployeeRepository
from repositories.project_repository import IProjectRepository


class ProjectService:
    def __init__(
        self, projects: IProjectRepository, employees: IEmployeeRepository
    ) -> None:
        self._projects = projects
        self._employees = employees

    def add_project(self, project_id: str, name: str, manager_id: str) -> Project:
        project_id = project_id.strip().upper()
        name, manager_id = name.strip(), manager_id.strip()
        if not (project_id and name and manager_id):
            raise AppError("Project ID, name and manager are all required.")
        manager = self._employees.get(manager_id)
        if manager is None:
            raise AppError(f"Employee {manager_id} not found.")
        if manager.status != EmployeeStatus.ACTIVE:
            raise AppError(f"{manager.name} is not active.")
        project = Project(project_id, name, manager.employee_id)
        self._projects.add(project)  # refuses a duplicate ID
        return project

    def list_projects(self) -> list[Project]:
        return self._projects.list_all()
