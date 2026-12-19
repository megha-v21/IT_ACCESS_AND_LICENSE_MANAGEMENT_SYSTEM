from dataclasses import dataclass
from enum import Enum

class Role(Enum):
    ADMIN = "ADMIN"
    EMPLOYEE = "EMPLOYEE"
    MANAGER = "MANAGER"
    FINANCE = "FINANCE"


class EmployeeStatus(Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


@dataclass
class Employee:
    employee_id : str
    name: str
    department: str
    role: Role
    password_hash: str
    manager_id : str | None = None
    status: EmployeeStatus = EmployeeStatus.ACTIVE


