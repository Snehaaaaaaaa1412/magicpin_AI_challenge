import unittest
from unittest.mock import patch, AsyncMock
import httpx
from app.services.templates import get_fallback_message
from app.services.response_validator import ResponseValidator
from app.services.provider import llm_provider
from app.schemas import CategoryContext

class TestLLMLayer(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.mock_category = CategoryContext(
            slug="dentists",
            voice={
                "tone": "peer_clinical",
                "vocab_allowed": ["caries"],
                "taboos": ["guaranteed", "completely cure"]
            },
            peer_stats={
                "avg_rating": 4.5,
                "avg_reviews": 80,
                "avg_ctr": 0.02,
                "scope": "metro"
            },
            offer_catalog=[]
        )

        self.mock_decision = {
            "trigger_id": "trg_001",
            "merchant_id": "m_001",
            "playbook": "performance_drop",
            "cta": "Reply 'BOOST' to launch.",
            "selected_offer": {"id": "o1", "title": "Free Consult"},
            "urgency": 2,
            "variables": {
                "owner_name": "Meera",
                "offer_title": "Free Consult",
                "deficit_metric": "views",
                "current_value": "800",
                "peer_value": "1000",
                "cta": "Reply 'BOOST' to launch."
            }
        }

    def test_fallback_templates_performance_drop(self):
        msg = get_fallback_message("performance_drop", self.mock_decision["variables"])
        self.assertIn("Dr. Meera", msg)
        self.assertIn("views", msg)
        self.assertIn("average is 800", msg)
        self.assertIn("Reply 'BOOST' to launch.", msg)

    def test_fallback_templates_recall_due_individual(self):
        vars_dict = {
            "owner_name": "Meera",
            "customer_name": "Riya",
            "last_visit": "2026-03-01",
            "offer_title": "Scale & Polish @ ₹499",
            "cta": "Reply 'SEND' to ping."
        }
        msg = get_fallback_message("recall_due", vars_dict)
        self.assertIn("patient Riya is due for a recall", msg)
        self.assertIn("last visit was on 2026-03-01", msg)
        self.assertIn("Reply 'SEND' to ping.", msg)

    def test_validator_taboo_word_rejection(self):
        message = "Our treatment is guaranteed to fix your occlusion! Reply 'BOOST' to launch."
        is_valid, reason = ResponseValidator.validate_response(
            message=message,
            category=self.mock_category,
            decision=self.mock_decision
        )
        self.assertFalse(is_valid)
        self.assertEqual(reason, "taboo_word_detected")

    def test_validator_cta_missing_rejection(self):
        message = "Hi Dr. Meera, we recommend launching a campaign to boost your clinic visibility."
        is_valid, reason = ResponseValidator.validate_response(
            message=message,
            category=self.mock_category,
            decision=self.mock_decision
        )
        self.assertFalse(is_valid)
        self.assertEqual(reason, "cta_missing_or_modified")

    def test_validator_success(self):
        message = "Hi Dr. Meera, let's launch a Scale & Polish campaign to boost views. Reply 'BOOST' to launch."
        is_valid, reason = ResponseValidator.validate_response(
            message=message,
            category=self.mock_category,
            decision=self.mock_decision
        )
        self.assertTrue(is_valid)
        self.assertEqual(reason, "")

    @patch("httpx.AsyncClient.post")
    async def test_provider_generate_response_success(self, mock_post):
        # Configure mock post response
        from unittest.mock import MagicMock
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "  Sample response from LLM   "
                    }
                }
            ]
        }
        mock_post.return_value = mock_response

        # Call provider method (override settings check locally in tests if key is empty)
        with patch("app.services.provider.settings") as mock_settings:
            mock_settings.llm_api_key = "test_key"
            mock_settings.llm_provider = "openai"
            mock_settings.llm_model = "gpt-4o-mini"
            mock_settings.llm_timeout_seconds = 5
            mock_settings.llm_temperature = 0.0
            mock_settings.llm_seed = 42

            res = await llm_provider.generate_response("system", "user")
            self.assertEqual(res, "Sample response from LLM")

    @patch("httpx.AsyncClient.post")
    async def test_provider_generate_response_timeout(self, mock_post):
        # Configure mock post to raise TimeoutException
        mock_post.side_effect = httpx.TimeoutException("Connection timed out")

        with patch("app.services.provider.settings") as mock_settings:
            mock_settings.llm_api_key = "test_key"
            mock_settings.llm_provider = "openai"
            mock_settings.llm_model = "gpt-4o-mini"
            mock_settings.llm_timeout_seconds = 5

            res = await llm_provider.generate_response("system", "user")
            self.assertIsNone(res)

if __name__ == "__main__":
    unittest.main()
