from dataclasses import dataclass

from services.asset_service import AssetService
from services.assignemnt_service import AssignmentService
from services.auth_service import AuthService
from services.employee_service import EmployeeService


@dataclass
class AppContext:
    auth_service: AuthService
    employee_service: EmployeeService
    asset_service: AssetService
    assignment_service: AssignmentService
