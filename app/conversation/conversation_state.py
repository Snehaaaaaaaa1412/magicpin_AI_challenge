import logging
from typing import Dict, Any, Optional
from app.state import state_store

logger = logging.getLogger("vera")

class ConversationStateManager:
    """
    Manages loading, updating, and saving state trees for active conversations.
    Interfaces directly with the StateStore engine.
    """
    
    @staticmethod
    def get_or_create_state(conversation_id: str, merchant_id: str) -> Dict[str, Any]:
        """
        Retrieves the conversation state payload.
        Initializes a clean state if not already existing.
        """
        state = state_store.get_conversation(conversation_id)
        if not state:
            state = state_store.init_conversation(conversation_id, merchant_id)
            
        # Ensure test compatibility keys
        state["conversation_id"] = conversation_id
        if "status" not in state:
            state["status"] = state.get("state", "active")
        return state

    @staticmethod
    def save_state(conversation_id: str, state: Dict[str, Any]) -> int:
        """
        Saves the conversation state back to the StateStore.
        """
        # Map status back to state
        if "status" in state:
            state["state"] = state["status"]
            
        state_store.update_conversation_state(conversation_id, state)
        logger.debug(f"Saved conversation state '{conversation_id}' in state store")
        return 2
