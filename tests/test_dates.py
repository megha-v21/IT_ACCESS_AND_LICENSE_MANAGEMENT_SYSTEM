import unittest
from datetime import date

from exceptions import AppError
from utils.dates import parse_date


class ParseDateTest(unittest.TestCase):
    def test_valid_date(self):
        self.assertEqual(parse_date("2023-01-01"), date(2023, 1, 1))

    def test_wrong_format(self):
        with self.assertRaises(AppError):
            parse_date("2023/01/01")

    def test_impossible_data(self):
        with self.assertRaises(AppError):
            parse_date("2026-02-30")

    def test_spaces_are_stripped(self):
        self.assertEqual(parse_date(" 2023-01-01 "), date(2023, 1, 1))


if __name__ == "__main__":
    unittest.main()
