import unittest

from exceptions import AppError
from models.employee import EmployeeStatus, Role
from repositories.employee_repository import InMemoryEmployeeRepository
from services.auth_service import AuthService
from services.employee_service import EmployeeService


class AuthServiceTest(unittest.TestCase):
    def setUp(self):
        self.employee_repository = InMemoryEmployeeRepository()
        self.employee_service = EmployeeService(self.employee_repository)
        self.employee_service.add_employee(
            "E101", "Alice", "IT", Role.EMPLOYEE, "Secret@123"
        )
        self.auth = AuthService(self.employee_repository)

    def test_login_succeeds_with_correct_credentials(self):
        employee = self.auth.login("E101", "Secret@123")
        self.assertEqual(employee, self.employee_repository.get("E101"))

    def test_wrong_password_is_refused(self):
        with self.assertRaises(AppError):
            self.auth.login("E101", "WrongPassword")

    def test_unknown_id_is_refused(self):
        with self.assertRaises(AppError):
            self.auth.login("E999", "Secret@123")

    def test_unknown_id_and_wrong_password_give_same_message(self):
        with self.assertRaises(AppError) as unknown_id:
            self.auth.login("E999", "WrongPassword")
        with self.assertRaises(AppError) as wrong_password:
            self.auth.login("E101", "WrongPassword")
        self.assertEqual(
            str(unknown_id.exception), str(wrong_password.exception)
        )

    def test_exited_employee_cannot_log_in(self):
        employee = self.employee_repository.get("E101")
        employee.status = EmployeeStatus.EXITED
        with self.assertRaises(AppError) as error:
            self.auth.login("E101", "Secret@123")
        self.assertIn("not active", str(error.exception))


if __name__ == "__main__":
    unittest.main()
