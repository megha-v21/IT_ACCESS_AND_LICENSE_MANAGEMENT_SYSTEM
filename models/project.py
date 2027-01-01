from dataclasses import dataclass


@dataclass
class Project:
    project_id: str
    name: str
    manager_id: str
