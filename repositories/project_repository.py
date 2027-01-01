from abc import ABC, abstractmethod

from exceptions import AppError
from models.project import Project


class IProjectRepository(ABC):
    @abstractmethod
    def add(self, project: Project) -> None: ...

    @abstractmethod
    def get(self, project_id: str) -> Project | None: ...

    @abstractmethod
    def list_all(self) -> list[Project]: ...


class InMemoryProjectRepository(IProjectRepository):
    def __init__(self) -> None:
        self._projects: dict[str, Project] = {}

    def add(self, project: Project) -> None:
        if project.project_id in self._projects:
            raise AppError(f"Project {project.project_id} already exists.")
        self._projects[project.project_id] = project

    def get(self, project_id: str) -> Project | None:
        return self._projects.get(project_id)

    def list_all(self) -> list[Project]:
        return list(self._projects.values())