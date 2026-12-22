import unittest

from utils.security import hash_password, verify_password


class SecurityTest(unittest.TestCase):
    def test_correct_password_verifies(self):
        stored = hash_password("Secret@123")
        self.assertTrue(verify_password("Secret@123", stored))

    def test_wrong_password_fails(self):
        stored = hash_password("Secret@123")
        self.assertFalse(verify_password("WrongPassword", stored))

    def test_malformed_stored_value_returns_false(self):
        # "garbage" has no "$" in it, so the stored format is invalid
        self.assertFalse(verify_password("Secret@123", "garbage"))

    def test_same_password_gives_different_hashes(self):
        # hash the same password twice and check the two results differ
        stored1 = hash_password("Secret@123")
        stored2 = hash_password("Secret@123")
        self.assertNotEqual(stored1, stored2)

if __name__ == "__main__":
    unittest.main()