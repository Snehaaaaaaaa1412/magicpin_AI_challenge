import unittest
from datetime import datetime, timezone
from app.state import state_store
from app.conversation.intent_detector import IntentDetector
from app.conversation.auto_reply_filter import AutoReplyFilter
from app.conversation.conversation_state import ConversationStateManager
from app.conversation.reply_handler import reply_handler

class TestConversation(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        state_store.teardown()

    def test_intent_detection_commitment_cta(self):
        # Explicit CTA keyword match
        intent = IntentDetector.detect_intent("Yes please, let's boost!", "Reply 'BOOST' to apply.")
        self.assertEqual(intent, "commitment")
        
        # General commitment word
        intent = IntentDetector.detect_intent("ok deal", "")
        self.assertEqual(intent, "commitment")

    def test_intent_detection_opt_out(self):
        intent = IntentDetector.detect_intent("Stop sending me messages.", "")
        self.assertEqual(intent, "opt_out")

    def test_intent_detection_hostile(self):
        intent = IntentDetector.detect_intent("This is annoying spam", "")
        self.assertEqual(intent, "hostile")

    def test_intent_detection_question(self):
        intent = IntentDetector.detect_intent("what is the total cost?", "")
        self.assertEqual(intent, "question")

    def test_auto_reply_phrase_detection(self):
        self.assertTrue(AutoReplyFilter.is_auto_reply("Auto-reply: Out of office until next week"))
        self.assertFalse(AutoReplyFilter.is_auto_reply("Sure, let's proceed."))

    def test_auto_reply_loop_repetition(self):
        history = [
            {"from": "vera", "msg": "Hi Doctor"},
            {"from": "merchant", "msg": "out of office"},
            {"from": "vera", "msg": "Hi Doctor"},
            {"from": "merchant", "msg": "out of office"}
        ]
        # Incoming third identical response
        self.assertTrue(AutoReplyFilter.detect_loop(history, "out of office"))
        
        # Check non-loop scenario
        self.assertFalse(AutoReplyFilter.detect_loop(history, "yes please"))

    def test_state_manager_lifecycle(self):
        # 1. Create clean state
        state = ConversationStateManager.get_or_create_state("conv_001", "m_001")
        self.assertEqual(state["conversation_id"], "conv_001")
        self.assertEqual(state["status"], "active")
        
        # 2. Update state and save
        state["status"] = "completed"
        v = ConversationStateManager.save_state("conv_001", state)
        self.assertEqual(v, 2) # Increments version 1 -> 2
        
        # 3. Retrieve saved state
        state2 = ConversationStateManager.get_or_create_state("conv_001", "m_001")
        self.assertEqual(state2["status"], "completed")

    async def test_reply_handler_commitment_flow(self):
        # Initialize campaign decision in active state first
        state = ConversationStateManager.get_or_create_state("conv_002", "m_002")
        state["last_campaign_decision"] = {
            "playbook": "performance_drop",
            "cta": "Reply 'BOOST' to apply.",
            "selected_offer": {"id": "o1", "title": "Scaling Discount"}
        }
        ConversationStateManager.save_state("conv_002", state)
        
        res = await reply_handler.handle_reply(
            conversation_id="conv_002",
            merchant_id="m_002",
            message="boost now"
        )
        self.assertIn("Scaling Discount", res)
        self.assertIn("scheduled and launched", res)
        
        # State should be updated to completed
        updated = ConversationStateManager.get_or_create_state("conv_002", "m_002")
        self.assertEqual(updated["status"], "completed")

    async def test_reply_handler_opt_out_flow(self):
        res = await reply_handler.handle_reply(
            conversation_id="conv_003",
            merchant_id="m_003",
            message="remove me"
        )
        self.assertIn("successfully opted out", res)
        
        # State should be updated to opted_out
        updated = ConversationStateManager.get_or_create_state("conv_003", "m_003")
        self.assertEqual(updated["status"], "opted_out")
        
        # Try messaging again -> returns early opt-out warning
        res2 = await reply_handler.handle_reply(
            conversation_id="conv_003",
            merchant_id="m_003",
            message="hello"
        )
        self.assertIn("opted out of magicpin", res2)

    async def test_reply_handler_loop_blocked_flow(self):
        state = ConversationStateManager.get_or_create_state("conv_004", "m_004")
        state["history"] = [
            {"from": "merchant", "msg": "out of office"},
            {"from": "merchant", "msg": "out of office"}
        ]
        ConversationStateManager.save_state("conv_004", state)
        
        # Third identical message triggers loop blocking
        res = await reply_handler.handle_reply(
            conversation_id="conv_004",
            merchant_id="m_004",
            message="out of office"
        )
        self.assertIsNone(res)
        
        updated = ConversationStateManager.get_or_create_state("conv_004", "m_004")
        self.assertEqual(updated["status"], "loop_blocked")

if __name__ == "__main__":
    unittest.main()
