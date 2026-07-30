import unittest
from app.services.context_packer import ContextPacker
from app.services.composer import prompt_composer
from app.schemas import CategoryContext, MerchantContext, CustomerContext

class TestComposer(unittest.TestCase):
    def setUp(self):
        self.mock_category = CategoryContext(
            slug="dentists",
            voice={
                "tone": "peer_clinical",
                "vocab_allowed": ["caries", "scaling"],
                "taboos": ["guaranteed", "completely cure"]
            },
            peer_stats={
                "avg_rating": 4.5,
                "avg_reviews": 80,
                "avg_ctr": 0.02,
                "scope": "metro"
            },
            offer_catalog=[
                {"title": "Dental Cleaning @ ₹299", "value": "299", "audience": "new_user"}
            ]
        )

        self.mock_merchant = MerchantContext(
            merchant_id="m_001",
            category_slug="dentists",
            identity={
                "name": "Dr. Meera's Dental Clinic",
                "city": "Delhi",
                "locality": "Lajpat",
                "verified": True,
                "languages": ["en"]
            },
            subscription={
                "status": "active",
                "plan": "Pro",
                "days_remaining": 60
            },
            performance={
                "window_days": 30,
                "views": 1000,
                "calls": 10,
                "directions": 20,
                "ctr": 0.02
            },
            offers=[
                {"id": "o1", "title": "Free Consult", "status": "active"}
            ],
            customer_aggregate={
                "total_unique_ytd": 100,
                "lapsed_180d_plus": 20,
                "retention_6mo_pct": 0.35
            }
        )

        self.mock_decision = {
            "trigger_id": "trg_001",
            "merchant_id": "m_001",
            "playbook": "research_digest",
            "cta": "Reply 'YES' to start this campaign.",
            "selected_offer": {"id": "o1", "title": "Free Consult"},
            "selected_digest": {"title": "Whitening Study", "summary": "whitening works"},
            "urgency": 2,
            "variables": {
                "owner_name": "Meera",
                "offer_title": "Free Consult"
            }
        }

    def test_pack_category_rules_xml(self):
        xml = ContextPacker.pack_category_rules(self.mock_category)
        self.assertIn("<category_rules>", xml)
        self.assertIn("<tone>peer_clinical</tone>", xml)
        self.assertIn("guaranteed", xml)

    def test_pack_merchant_context_xml(self):
        xml = ContextPacker.pack_merchant_context(self.mock_merchant)
        self.assertIn("<merchant_context>", xml)
        self.assertIn("<merchant_name>Dr. Meera's Dental Clinic</merchant_name>", xml)
        self.assertIn("Free Consult", xml)

    def test_pack_conversation_history_empty(self):
        xml = ContextPacker.pack_conversation_history([])
        self.assertIn("No prior messages", xml)

    def test_pack_conversation_history_with_turns(self):
        history = [
            {"from": "vera", "msg": "Hello Doc"},
            {"from": "merchant", "msg": "Yes please"}
        ]
        xml = ContextPacker.pack_conversation_history(history)
        self.assertIn('<turn sender="vera">Hello Doc</turn>', xml)
        self.assertIn('<turn sender="merchant">Yes please</turn>', xml)

    def test_compose_prompt_full_output(self):
        history = [{"from": "vera", "msg": "Hi"}]
        prompts = prompt_composer.compose_prompt(
            decision=self.mock_decision,
            merchant=self.mock_merchant,
            category=self.mock_category,
            history=history
        )
        
        self.assertIn("system", prompts)
        self.assertIn("user", prompts)
        self.assertIn("Vera, a professional, helpful, and data-driven Merchant Growth Partner", prompts["system"])
        self.assertIn("<campaign_decision>", prompts["user"])
        self.assertIn("Reply 'YES' to start this campaign.", prompts["user"])
        self.assertIn("<owner_name>Meera</owner_name>", prompts["user"])

if __name__ == "__main__":
    unittest.main()
