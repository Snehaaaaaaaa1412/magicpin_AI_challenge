import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.exceptions import (
    StaleVersionException,
    ValidationException,
    setup_exception_handlers
)

class TestExceptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Create a mock FastAPI app to isolate exception handler testing
        cls.app = FastAPI()
        setup_exception_handlers(cls.app)
        cls.client = TestClient(cls.app, raise_server_exceptions=False)

        # Register test endpoints that raise exceptions
        @cls.app.get("/test-stale")
        async def route_stale():
            raise StaleVersionException(current_version=3)

        @cls.app.get("/test-validation")
        async def route_validation():
            raise ValidationException(reason="taboo_word_detected", details="found taboo word: guaranteed")

        @cls.app.get("/test-generic")
        async def route_generic():
            raise RuntimeError("Something went wrong internally")

    def test_stale_version_exception_properties(self):
        exc = StaleVersionException(current_version=5)
        self.assertEqual(exc.current_version, 5)
        self.assertIn("5", str(exc))

    def test_validation_exception_properties(self):
        exc = ValidationException(reason="cta_missing", details="no cta block found")
        self.assertEqual(exc.reason, "cta_missing")
        self.assertEqual(exc.details, "no cta block found")

    def test_stale_version_handler_response(self):
        response = self.client.get("/test-stale")
        self.assertEqual(response.status_code, 409)
        data = response.json()
        self.assertEqual(data["accepted"], False)
        self.assertEqual(data["reason"], "stale_version")
        self.assertEqual(data["current_version"], 3)

    def test_validation_exception_handler_response(self):
        response = self.client.get("/test-validation")
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertEqual(data["accepted"], False)
        self.assertEqual(data["reason"], "validation_failed")
        self.assertEqual(data["details"], "taboo_word_detected")

    def test_generic_exception_handler_response(self):
        response = self.client.get("/test-generic")
        self.assertEqual(response.status_code, 500)
        data = response.json()
        self.assertEqual(data["accepted"], False)
        self.assertEqual(data["reason"], "internal_server_error")
        self.assertEqual(data["details"], "An unexpected error occurred.")

if __name__ == "__main__":
    unittest.main()
