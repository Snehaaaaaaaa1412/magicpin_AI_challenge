import logging
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from app.conversation.intent_detector import IntentDetector
from app.conversation.auto_reply_filter import AutoReplyFilter
from app.conversation.conversation_state import ConversationStateManager

logger = logging.getLogger("vera")

class ReplyHandler:
    """
    Orchestrates the lifecycle of active merchant response webhook events.
    Handles intents, filters auto-replies, and generates state responses.
    """
    
    def __init__(self):
        pass

    async def handle_reply(
        self, 
        conversation_id: str, 
        merchant_id: str, 
        message: str, 
        received_at: Optional[str] = None,
        turn_number: int = 0
    ) -> Optional[str]:
        """
        Processes incoming merchant message and returns Vera's reply.
        
        Returns:
            str: Response message content, or None if response is filtered (auto-reply loop).
        """
        # 1. Fetch or initialize conversation state
        state = ConversationStateManager.get_or_create_state(conversation_id, merchant_id)
        current_status = state.get("status", "active").strip().lower()
        
        # 2. Block inactive or opted-out threads early
        if current_status == "opted_out":
            logger.warning(f"Conversation {conversation_id} is opted out. Aborting reply.")
            return "This clinic number has opted out of magicpin campaign notifications."
            
        if current_status == "loop_blocked":
            logger.warning(f"Conversation {conversation_id} is blocked in an auto-reply loop. Ignoring.")
            return None

        # 3. Detect automated replies and repetition loops
        is_auto = AutoReplyFilter.is_auto_reply(message)
        is_loop = AutoReplyFilter.detect_loop(state.get("history", []), message)
        
        if is_auto or is_loop:
            logger.warning(
                f"Auto-reply loop triggered on {conversation_id}. "
                f"IsAuto: {is_auto}, IsLoop: {is_loop}. Shifting to loop_blocked state."
            )
            state["status"] = "loop_blocked"
            ConversationStateManager.save_state(conversation_id, state)
            return None

        # 4. Log incoming message to history
        timestamp = received_at or datetime.now(timezone.utc).isoformat() + "Z"
        state["history"].append({
            "from": "merchant",
            "msg": message,
            "ts": timestamp
        })
        state["turn_number"] = max(state.get("turn_number", 0) + 1, turn_number)

        # 5. Extract target CTA from last campaign decision if present
        last_decision = state.get("last_campaign_decision") or {}
        expected_cta = last_decision.get("cta", "")
        offer_title = last_decision.get("selected_offer", {}).get("title", "the suggested coupon")
        playbook = last_decision.get("playbook", "general")

        # 6. Run Intent Detection
        intent = IntentDetector.detect_intent(message, expected_cta)
        logger.info(f"Detected intent '{intent}' for conversation '{conversation_id}'")

        response_text = ""
        
        if intent == "opt_out":
            state["status"] = "opted_out"
            response_text = "You have successfully opted out of magicpin campaigns. We will no longer message you."
            
        elif intent == "commitment":
            state["status"] = "completed"
            response_text = f"Got it! Your campaign for '{offer_title}' has been successfully scheduled and launched on magicpin."
            
        elif intent == "question":
            # Direct response mapping for questions
            if playbook == "research_digest":
                response_text = (
                    f"This research-backed campaign highlights study benefits of {offer_title} "
                    f"to your patient base. Reply with your CTA confirmation to launch it."
                )
            else:
                response_text = (
                    f"This campaign activates coupon '{offer_title}' to boost your magicpin views. "
                    f"Reply with the CTA confirmation to launch it."
                )
                
        elif intent == "hostile":
            state["status"] = "opted_out"
            response_text = "Apologies for the inconvenience. We have unsubscribed your number from further suggestions."
            
        else: # general / miscellaneous
            response_text = (
                f"Thanks for your message. To set up and deploy the campaign '{offer_title}' "
                f"on your profile, please confirm by replying with the target CTA word."
            )

        # 7. Log Vera's response turn to history
        state["history"].append({
            "from": "vera",
            "msg": response_text,
            "ts": datetime.now(timezone.utc).isoformat() + "Z"
        })
        
        # 8. Save updated state and return text
        ConversationStateManager.save_state(conversation_id, state)
        return response_text

# Global singleton reply handler instance
reply_handler = ReplyHandler()
