import unittest
from fastapi.testclient import TestClient
from app.bot import app
from app.state import state_store

class TestEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        # Reset state cache before every test run
        state_store.teardown()

    def test_root_endpoint(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "online")
        self.assertEqual(data["service"], "magicpin-vera-merchant-assistant")

    def test_healthz_endpoint_initial(self):
        response = self.client.get("/v1/healthz")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("uptime_seconds", data)
        self.assertEqual(data["contexts_loaded"]["category"], 0)
        self.assertEqual(data["contexts_loaded"]["merchant"], 0)
        self.assertEqual(data["contexts_loaded"]["customer"], 0)
        self.assertEqual(data["contexts_loaded"]["trigger"], 0)

    def test_healthz_endpoint_with_data(self):
        # Push mock context directly into state_store
        state_store.push_context("merchant", "m001", 1, {"name": "Dr. Meera"})
        state_store.push_context("category", "dentists", 1, {"slug": "dentists"})
        
        response = self.client.get("/v1/healthz")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["contexts_loaded"]["merchant"], 1)
        self.assertEqual(data["contexts_loaded"]["category"], 1)
        self.assertEqual(data["contexts_loaded"]["customer"], 0)

    def test_metadata_endpoint(self):
        response = self.client.get("/v1/metadata")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue("team_name" in data)
        self.assertTrue("team_members" in data)
        self.assertTrue("model" in data)
        self.assertTrue("approach" in data)
        self.assertTrue("version" in data)

if __name__ == "__main__":
    unittest.main()
