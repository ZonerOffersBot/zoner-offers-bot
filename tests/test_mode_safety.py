"""Safety checks for isolated pre-deployment test mode."""
import os, unittest
class TestModeSafety(unittest.TestCase):
 def test_test_database_is_separate(self):
  if os.getenv("RUN_DB_INTEGRATION")=="1":
   self.assertTrue(os.getenv("TEST_DATABASE_URL"),"TEST_DATABASE_URL is required")
   self.assertNotEqual(os.getenv("TEST_DATABASE_URL"),os.getenv("DATABASE_URL"),"Test DB must not be production DB")
 def test_gateway_disabled_in_test_mode(self):
  if os.getenv("SHOP_TEST_MODE","0")=="1": self.assertEqual(os.getenv("PAYMENTS_ENABLED","0"),"0")
if __name__=="__main__": unittest.main()
