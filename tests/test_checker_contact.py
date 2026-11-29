import unittest
from types import SimpleNamespace
from checker_contact import verify_own_contact


class OwnContactVerificationTests(unittest.TestCase):
    def test_accepts_only_sender_own_contact_and_masks_number(self):
        msg = SimpleNamespace(
            from_user=SimpleNamespace(id=42),
            contact=SimpleNamespace(user_id=42, phone_number="+91 98765 43210"),
        )
        masked, error = verify_own_contact(msg)
        self.assertIsNone(error)
        self.assertEqual(masked, "********3210")

    def test_rejects_contact_belonging_to_someone_else(self):
        msg = SimpleNamespace(
            from_user=SimpleNamespace(id=42),
            contact=SimpleNamespace(user_id=99, phone_number="+91 98765 43210"),
        )
        masked, error = verify_own_contact(msg)
        self.assertIsNone(masked)
        self.assertIn("only your own", error)

    def test_rejects_contact_without_telegram_owner_id(self):
        msg = SimpleNamespace(
            from_user=SimpleNamespace(id=42),
            contact=SimpleNamespace(user_id=None, phone_number="+91 98765 43210"),
        )
        masked, error = verify_own_contact(msg)
        self.assertIsNone(masked)
        self.assertIsNotNone(error)


if __name__ == "__main__":
    unittest.main()
