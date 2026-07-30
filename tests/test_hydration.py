import unittest
from datetime import datetime, timezone
from app.hydration import (
    parse_datetime,
    parse_rupees,
    parse_service_name,
    hydrate_category_context,
    hydrate_merchant_context,
    hydrate_customer_context,
    hydrate_trigger_context
)

class TestHydration(unittest.TestCase):
    def test_parse_datetime_utc_z(self):
        dt = parse_datetime("2026-04-26T10:30:00Z")
        self.assertIsNotNone(dt)
        self.assertEqual(dt.year, 2026)
        self.assertEqual(dt.month, 4)
        self.assertEqual(dt.day, 26)
        self.assertEqual(dt.hour, 10)
        self.assertEqual(dt.minute, 30)
        self.assertEqual(dt.tzinfo, timezone.utc)

    def test_parse_datetime_offset(self):
        # 10:30:00+05:30 is equivalent to 05:00:00 UTC
        dt = parse_datetime("2026-04-26T10:30:00+05:30")
        self.assertIsNotNone(dt)
        self.assertEqual(dt.hour, 5)
        self.assertEqual(dt.minute, 0)
        self.assertEqual(dt.tzinfo, timezone.utc)

    def test_parse_datetime_invalid(self):
        self.assertIsNone(parse_datetime("invalid-date-string"))
        self.assertIsNone(parse_datetime(None))

    def test_parse_rupees(self):
        self.assertEqual(parse_rupees("Dental Cleaning @ ₹299"), 299)
        self.assertEqual(parse_rupees("Haircut @ ₹ 1,499"), 1499)
        self.assertEqual(parse_rupees("Free Consultation"), None)
        self.assertEqual(parse_rupees(None), None)

    def test_parse_service_name(self):
        self.assertEqual(parse_service_name("Dental Cleaning @ ₹299"), "Dental Cleaning")
        self.assertEqual(parse_service_name("Free Consultation"), "Free Consultation")
        self.assertEqual(parse_service_name("   Spaces Trimmed   "), "Spaces Trimmed")
        self.assertEqual(parse_service_name(None), None)

    def test_hydrate_category_context(self):
        raw = {"slug": "dentists"}
        hydrated = hydrate_category_context(raw)
        self.assertEqual(hydrated["slug"], "dentists")
        self.assertEqual(hydrated["offer_catalog"], [])
        self.assertEqual(hydrated["digest"], [])
        self.assertEqual(hydrated["voice"]["vocab_allowed"], [])
        self.assertEqual(hydrated["voice"]["taboos"], [])

    def test_hydrate_merchant_context(self):
        raw = {"merchant_id": "m_001", "category_slug": "dentists"}
        hydrated = hydrate_merchant_context(raw)
        self.assertEqual(hydrated["offers"], [])
        self.assertEqual(hydrated["performance"]["views"], 0)
        self.assertEqual(hydrated["performance"]["delta_7d"]["views_pct"], 0.0)
        self.assertEqual(hydrated["customer_aggregate"]["total_unique_ytd"], 0)

    def test_hydrate_customer_context(self):
        raw = {"customer_id": "c_001", "merchant_id": "m_001"}
        hydrated = hydrate_customer_context(raw)
        self.assertEqual(hydrated["preferences"]["preferred_slots"], "any")
        self.assertEqual(hydrated["consent"]["scope"], [])
        self.assertEqual(hydrated["relationship"]["services_received"], [])

    def test_hydrate_trigger_context(self):
        raw = {"id": "t1", "scope": "merchant"}
        hydrated = hydrate_trigger_context(raw)
        self.assertEqual(hydrated["payload"], {})

if __name__ == "__main__":
    unittest.main()
