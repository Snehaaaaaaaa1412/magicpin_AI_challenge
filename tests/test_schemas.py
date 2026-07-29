import unittest
from pydantic import ValidationError
from app.schemas import (
    CategoryContext,
    MerchantContext,
    CustomerContext,
    TriggerContext
)

class TestSchemas(unittest.TestCase):
    def test_category_context_valid(self):
        data = {
            "slug": "dentists",
            "voice": {
                "tone": "peer_clinical",
                "vocab_allowed": ["caries", "fluoride"],
                "taboos": ["guarantee", "cure"]
            },
            "peer_stats": {
                "avg_rating": 4.5,
                "avg_reviews": 100,
                "avg_ctr": 0.035,
                "scope": "delhi_practices"
            },
            "offer_catalog": [
                {"title": "Dental Cleaning @ ₹299", "value": "299", "audience": "new_user"}
            ],
            "digest": [
                {
                    "id": "d1",
                    "kind": "research",
                    "title": "Fluoride Study",
                    "source": "JIDA 2026",
                    "summary": "Some research details"
                }
            ]
        }
        category = CategoryContext(**data)
        self.assertEqual(category.slug, "dentists")
        self.assertEqual(category.voice.tone, "peer_clinical")
        self.assertEqual(len(category.offer_catalog), 1)
        self.assertEqual(category.offer_catalog[0].title, "Dental Cleaning @ ₹299")

    def test_category_context_invalid_missing_fields(self):
        # Missing required voice and peer_stats blocks
        data = {
            "slug": "dentists"
        }
        with self.assertRaises(ValidationError):
            CategoryContext(**data)

    def test_merchant_context_valid(self):
        data = {
            "merchant_id": "m_001",
            "category_slug": "dentists",
            "identity": {
                "name": "Dr. Meera's Dental Clinic",
                "city": "Delhi",
                "locality": "Lajpat Nagar",
                "verified": True,
                "languages": ["en", "hi"]
            },
            "subscription": {
                "status": "active",
                "plan": "Pro",
                "days_remaining": 82
            },
            "performance": {
                "window_days": 30,
                "views": 2410,
                "calls": 18,
                "directions": 45,
                "ctr": 0.021
            },
            "offers": [
                {"id": "o1", "title": "Dental Cleaning @ ₹299", "status": "active"}
            ],
            "conversation_history": [
                {"ts": "2026-04-24T10:00:00Z", "from": "vera", "body": "Hello Doctor", "engagement": "replied"}
            ],
            "customer_aggregate": {
                "total_unique_ytd": 540,
                "lapsed_180d_plus": 78,
                "retention_6mo_pct": 0.38
            },
            "signals": ["stale_posts:22d", "ctr_below_peer_median"]
        }
        merchant = MerchantContext(**data)
        self.assertEqual(merchant.merchant_id, "m_001")
        self.assertEqual(merchant.identity.name, "Dr. Meera's Dental Clinic")
        self.assertEqual(len(merchant.conversation_history), 1)
        self.assertEqual(merchant.conversation_history[0].from_role, "vera")

    def test_trigger_context_valid(self):
        data = {
            "id": "t1",
            "scope": "merchant",
            "kind": "research_digest",
            "source": "external",
            "merchant_id": "m_001",
            "urgency": 2,
            "suppression_key": "res:dent:2026",
            "expires_at": "2026-05-03T00:00:00Z",
            "payload": {
                "category": "dentists",
                "top_item_id": "d1"
            }
        }
        trigger = TriggerContext(**data)
        self.assertEqual(trigger.id, "t1")
        self.assertEqual(trigger.payload["category"], "dentists")

if __name__ == "__main__":
    unittest.main()
