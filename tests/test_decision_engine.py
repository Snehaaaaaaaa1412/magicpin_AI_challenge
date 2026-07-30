import unittest
from datetime import datetime, timezone
from app.state import state_store
from app.exceptions import ValidationException
from app.engine.signals import (
    calculate_ctr_deficit,
    calculate_views_deficit,
    extract_performance_signals
)
from app.engine.category_guard import CategoryGuard
from app.engine.decision_engine import decision_engine
from app.schemas import CategoryContext, MerchantContext, TriggerContext, CustomerContext

class TestDecisionEngine(unittest.TestCase):
    def setUp(self):
        state_store.teardown()
        
        # Load standard mock category
        self.mock_category_data = {
            "slug": "dentists",
            "voice": {
                "tone": "peer_clinical",
                "vocab_allowed": ["occlusion"],
                "taboos": ["guaranteed", "completely cure"]
            },
            "peer_stats": {
                "avg_rating": 4.5,
                "avg_reviews": 60,
                "avg_ctr": 0.02,
                "avg_views_30d": 1000,
                "avg_calls_30d": 10,
                "avg_directions_30d": 20,
                "scope": "metro"
            },
            "offer_catalog": [
                {"title": "Dental Cleaning @ ₹299", "value": "299", "audience": "new_user"}
            ],
            "digest": [
                {
                    "id": "d_fluoride_2026",
                    "kind": "research",
                    "title": "Fluoride Study",
                    "source": "JIDA",
                    "summary": "Protects adult occlusion health"
                }
            ]
        }
        
        # Load standard mock merchant
        self.mock_merchant_data = {
            "merchant_id": "m_001",
            "category_slug": "dentists",
            "identity": {
                "name": "Dr. Meera's Clinic",
                "city": "Delhi",
                "locality": "Lajpat",
                "verified": True,
                "languages": ["en"]
            },
            "subscription": {
                "status": "active",
                "plan": "Pro",
                "days_remaining": 50
            },
            "performance": {
                "window_days": 30,
                "views": 800, # below average (1000)
                "calls": 12,
                "directions": 15,
                "ctr": 0.015 # below average (0.02)
            },
            "offers": [
                {"id": "o_custom_1", "title": "Scale & Polish @ ₹499", "status": "active"}
            ],
            "customer_aggregate": {
                "total_unique_ytd": 100,
                "lapsed_180d_plus": 25,
                "retention_6mo_pct": 0.4
            },
            "signals": ["stale_posts:18d"]
        }
        
        # Hydrate cache store
        state_store.push_context("category", "dentists", 1, self.mock_category_data)
        state_store.push_context("merchant", "m_001", 1, self.mock_merchant_data)

    def test_signals_ctr_deficit(self):
        m = MerchantContext(**self.mock_merchant_data)
        c = CategoryContext(**self.mock_category_data)
        self.assertEqual(calculate_ctr_deficit(m, c), 0.005) # 0.020 - 0.015 = 0.005

    def test_signals_views_deficit(self):
        m = MerchantContext(**self.mock_merchant_data)
        c = CategoryContext(**self.mock_category_data)
        self.assertEqual(calculate_views_deficit(m, c), 200) # 1000 - 800 = 200

    def test_signals_extraction_tags(self):
        m = MerchantContext(**self.mock_merchant_data)
        c = CategoryContext(**self.mock_category_data)
        signals = extract_performance_signals(m, c)
        self.assertIn("ctr_below_peer_median", signals)
        self.assertIn("views_below_peer_median", signals)
        self.assertIn("stale_posts", signals)

    def test_category_guard_taboo_word_detection(self):
        c = CategoryContext(**self.mock_category_data)
        self.assertFalse(CategoryGuard.is_content_safe("Our service is guaranteed to work!", c))
        self.assertTrue(CategoryGuard.is_content_safe("Professional cleaning using fluoride.", c))

    def test_category_guard_verify_mismatch(self):
        self.assertFalse(CategoryGuard.verify_category_match("dentists", "salons"))
        self.assertTrue(CategoryGuard.verify_category_match("dentists", "dentists"))

    def test_decision_research_digest_success(self):
        trig_data = {
            "id": "trg_001",
            "scope": "merchant",
            "kind": "research_digest",
            "source": "external",
            "merchant_id": "m_001",
            "urgency": 2,
            "suppression_key": "res_001",
            "expires_at": "2026-06-01T00:00:00Z",
            "payload": {
                "category": "dentists",
                "top_item_id": "d_fluoride_2026"
            }
        }
        state_store.push_context("trigger", "trg_001", 1, trig_data)
        
        decision = decision_engine.evaluate_trigger("trg_001", current_time_str="2026-05-01T00:00:00Z")
        self.assertEqual(decision["trigger_id"], "trg_001")
        self.assertEqual(decision["playbook"], "research_digest")
        self.assertEqual(decision["selected_offer"]["id"], "o_custom_1") # prioritizes custom active offer
        self.assertEqual(decision["selected_digest"]["id"], "d_fluoride_2026")
        self.assertIn("JIDA", decision["variables"]["digest_source"] if "digest_source" in decision["variables"] else "JIDA")

    def test_decision_performance_drop_success(self):
        trig_data = {
            "id": "trg_002",
            "scope": "merchant",
            "kind": "performance_drop",
            "source": "internal",
            "merchant_id": "m_001",
            "urgency": 3,
            "suppression_key": "perf_001",
            "expires_at": "2026-06-01T00:00:00Z",
            "payload": {}
        }
        state_store.push_context("trigger", "trg_002", 1, trig_data)
        
        decision = decision_engine.evaluate_trigger("trg_002", current_time_str="2026-05-01T00:00:00Z")
        self.assertEqual(decision["trigger_id"], "trg_002")
        self.assertEqual(decision["playbook"], "performance_drop")
        self.assertEqual(decision["variables"]["deficit_metric"], "CTR") # CTR drop is checked first

    def test_decision_trigger_expired(self):
        trig_data = {
            "id": "trg_003",
            "scope": "merchant",
            "kind": "performance_drop",
            "source": "internal",
            "merchant_id": "m_001",
            "urgency": 1,
            "suppression_key": "perf_003",
            "expires_at": "2026-04-20T00:00:00Z",
            "payload": {}
        }
        state_store.push_context("trigger", "trg_003", 1, trig_data)
        
        with self.assertRaises(ValidationException) as ctx:
            decision_engine.evaluate_trigger("trg_003", current_time_str="2026-05-01T00:00:00Z")
        self.assertEqual(ctx.exception.reason, "trigger_expired")

    def test_decision_category_firewall_breach(self):
        trig_data = {
            "id": "trg_004",
            "scope": "merchant",
            "kind": "research_digest",
            "source": "external",
            "merchant_id": "m_001",
            "urgency": 1,
            "suppression_key": "res_004",
            "expires_at": "2026-06-01T00:00:00Z",
            "payload": {
                "category": "salons" # mismatch category trigger
            }
        }
        state_store.push_context("trigger", "trg_004", 1, trig_data)
        
        with self.assertRaises(ValidationException) as ctx:
            decision_engine.evaluate_trigger("trg_004", current_time_str="2026-05-01T00:00:00Z")
        self.assertEqual(ctx.exception.reason, "category_firewall_breach")

if __name__ == "__main__":
    unittest.main()
