import unittest
from app.state import StateStore, StaleVersionException

class TestStateStore(unittest.TestCase):
    def test_push_context_success(self):
        store = StateStore()
        payload = {"name": "Dr. Meera"}
        
        # Assert successful push
        result = store.push_context("merchant", "m001", 1, payload)
        self.assertTrue(result)
        
        # Assert retrieval is accurate
        retrieved = store.get_payload("merchant", "m001")
        self.assertEqual(retrieved, payload)

    def test_push_context_idempotency_and_stale_rejection(self):
        store = StateStore()
        payload1 = {"name": "Dr. Meera", "views": 100}
        payload2 = {"name": "Dr. Meera", "views": 120}
        
        # Ingest version 1
        store.push_context("merchant", "m001", 1, payload1)
        
        # Ingesting version 1 again should raise StaleVersionException (idempotency enforcement)
        with self.assertRaises(StaleVersionException) as context:
            store.push_context("merchant", "m001", 1, payload2)
        self.assertEqual(context.exception.current_version, 1)
        
        # Ingesting version 0 (older version) should also raise StaleVersionException
        with self.assertRaises(StaleVersionException) as context:
            store.push_context("merchant", "m001", 0, payload2)
        self.assertEqual(context.exception.current_version, 1)

    def test_push_context_update_success(self):
        store = StateStore()
        payload1 = {"name": "Dr. Meera", "views": 100}
        payload2 = {"name": "Dr. Meera", "views": 120}
        
        # Ingest version 1
        store.push_context("merchant", "m001", 1, payload1)
        
        # Ingest version 2 (newer version) - should succeed
        result = store.push_context("merchant", "m001", 2, payload2)
        self.assertTrue(result)
        self.assertEqual(store.get_payload("merchant", "m001"), payload2)

    def test_get_all_payloads(self):
        store = StateStore()
        store.push_context("merchant", "m001", 1, {"name": "Dr. Meera"})
        store.push_context("merchant", "m002", 1, {"name": "Studio 11"})
        
        all_merchants = store.get_all_payloads("merchant")
        self.assertEqual(len(all_merchants), 2)
        self.assertEqual(all_merchants["m001"], {"name": "Dr. Meera"})
        self.assertEqual(all_merchants["m002"], {"name": "Studio 11"})

    def test_conversation_state_lifecycle(self):
        store = StateStore()
        
        # Initialize thread
        store.init_conversation("conv_abc", "m001", "c001")
        conv = store.get_conversation("conv_abc")
        self.assertIsNotNone(conv)
        self.assertEqual(conv["merchant_id"], "m001")
        self.assertEqual(conv["customer_id"], "c001")
        self.assertEqual(conv["state"], "active")
        self.assertEqual(conv["turn_index"], 1)
        
        # Add messages
        store.add_message("conv_abc", "vera", "Hello Dr. Meera")
        store.add_message("conv_abc", "merchant", "Ok chalu karo")
        
        conv = store.get_conversation("conv_abc")
        self.assertEqual(len(conv["history"]), 2)
        self.assertEqual(conv["history"][0]["from"], "vera")
        self.assertEqual(conv["history"][1]["from"], "merchant")
        self.assertEqual(conv["turn_index"], 3)
        
        # Update conversation status metadata
        store.update_conversation_state("conv_abc", {"state": "ended", "auto_reply_streak": 2})
        conv = store.get_conversation("conv_abc")
        self.assertEqual(conv["state"], "ended")
        self.assertEqual(conv["auto_reply_streak"], 2)

    def test_suppression_log(self):
        store = StateStore()
        key = "research:dentists:2026-W17"
        
        self.assertFalse(store.is_suppressed(key))
        store.log_suppression(key)
        self.assertTrue(store.is_suppressed(key))

    def test_teardown(self):
        store = StateStore()
        store.push_context("merchant", "m001", 1, {"name": "Dr. Meera"})
        store.init_conversation("conv_abc", "m001")
        store.log_suppression("key_abc")
        
        store.teardown()
        
        self.assertIsNone(store.get_payload("merchant", "m001"))
        self.assertIsNone(store.get_conversation("conv_abc"))
        self.assertFalse(store.is_suppressed("key_abc"))

if __name__ == "__main__":
    unittest.main()
