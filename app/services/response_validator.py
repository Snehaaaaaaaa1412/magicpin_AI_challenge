import logging
from typing import Tuple, Dict, Any
from app.schemas import CategoryContext
from app.engine.category_guard import CategoryGuard

logger = logging.getLogger("vera")

class ResponseValidator:
    """
    Validates LLM-composed responses against category guidelines, 
    taboo constraints, and exact Call-to-Action boundaries.
    """
    
    @staticmethod
    def validate_response(message: str, category: CategoryContext, decision: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Validates LLM message response.
        
        Returns:
            Tuple[bool, str]: (is_valid, validation_failure_reason)
        """
        if not message or not message.strip():
            return False, "message_empty"
            
        # 1. Enforce Taboo Word Screening
        if not CategoryGuard.is_content_safe(message, category):
            return False, "taboo_word_detected"
            
        # 2. Enforce exact CTA presence (case-insensitive check)
        target_cta = decision.get("cta", "").strip()
        if target_cta:
            # WhatsApp suggestions must contain the CTA
            if target_cta.lower() not in message.lower():
                logger.warning(
                    f"CTA check failed. Target CTA: '{target_cta}' was not found in message: '{message}'."
                )
                return False, "cta_missing_or_modified"
                
        return True, ""
