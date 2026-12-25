from pathlib import Path

from models.project import Project
from repositories.json_store import JsonFileStore
from repositories.project_repository import InMemoryProjectRepository


def project_to_dict(project: Project) -> dict:
    return {
        "project_id": project.project_id,
        "name": project.name,
        "manager_id": project.manager_id,
    }


def project_from_dict(data: dict) -> Project:
    return Project(
        project_id=data["project_id"],
        name=data["name"],
        manager_id=data["manager_id"],
    )


class JsonProjectRepository(InMemoryProjectRepository):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._store = JsonFileStore(path)
        for record in self._store.load():
            project = project_from_dict(record)
            self._projects[project.project_id] = project

    def add(self, project: Project) -> None:
        super().add(project)
        self._save()

    def _save(self) -> None:
        self._store.save([project_to_dict(p) for p in self._projects.values()])
