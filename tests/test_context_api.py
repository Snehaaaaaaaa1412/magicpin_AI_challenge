import unittest
from fastapi.testclient import TestClient
from app.bot import app
from app.state import state_store

class TestContextAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        # Reset state cache before every test run
        state_store.teardown()

    def test_ingest_valid_category(self):
        payload = {
            "voice": {
                "tone": "peer_clinical",
                "vocab_allowed": ["caries"],
                "taboos": ["guarantee"]
            },
            "peer_stats": {
                "avg_rating": 4.5,
                "avg_reviews": 120,
                "avg_ctr": 0.025,
                "scope": "delhi_practices"
            }
        }
        
        response = self.client.post(
            "/v1/context",
            json={
                "scope": "category",
                "id": "dentists",
                "version": 1,
                "payload": payload
            }
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["accepted"], True)
        self.assertEqual(data["scope"], "category")
        self.assertEqual(data["id"], "dentists")
        self.assertEqual(data["version"], 1)

        # Verify it actually saved to memory
        saved_payload = state_store.get_payload("category", "dentists")
        self.assertIsNotNone(saved_payload)
        self.assertEqual(saved_payload["voice"]["tone"], "peer_clinical")

        # Verify internal version details
        record = state_store._categories.get("dentists")
        self.assertIsNotNone(record)
        self.assertEqual(record["version"], 1)

    def test_ingest_stale_version_conflict(self):
        payload = {
            "voice": {
                "tone": "peer_clinical"
            },
            "peer_stats": {
                "avg_rating": 4.2,
                "avg_reviews": 50,
                "avg_ctr": 0.015,
                "scope": "delhi_practices"
            }
        }

        # Ingest version 2 first
        response1 = self.client.post(
            "/v1/context",
            json={
                "scope": "category",
                "id": "dentists",
                "version": 2,
                "payload": payload
            }
        )
        self.assertEqual(response1.status_code, 200)

        # Attempt to ingest version 1 (stale)
        response2 = self.client.post(
            "/v1/context",
            json={
                "scope": "category",
                "id": "dentists",
                "version": 1,
                "payload": payload
            }
        )
        self.assertEqual(response2.status_code, 409)
        data2 = response2.json()
        self.assertEqual(data2["accepted"], False)
        self.assertEqual(data2["reason"], "stale_version")
        self.assertEqual(data2["current_version"], 2)

    def test_ingest_invalid_scope(self):
        response = self.client.post(
            "/v1/context",
            json={
                "scope": "location",
                "id": "delhi",
                "version": 1,
                "payload": {}
            }
        )
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertEqual(data["accepted"], False)
        self.assertEqual(data["reason"], "validation_failed")

    def test_ingest_schema_validation_failure(self):
        # Category missing required voice and peer_stats payloads
        response = self.client.post(
            "/v1/context",
            json={
                "scope": "category",
                "id": "dentists",
                "version": 1,
                "payload": {
                    "invalid_key": "some_value"
                }
            }
        )
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertEqual(data["accepted"], False)
        self.assertEqual(data["reason"], "validation_failed")

if __name__ == "__main__":
    unittest.main()
