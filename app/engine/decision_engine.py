import logging
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from app.state import state_store
from app.exceptions import ValidationException
from app.hydration import parse_datetime
from app.schemas import TriggerContext, MerchantContext, CategoryContext, CustomerContext
from app.engine.category_guard import CategoryGuard
from app.engine.playbooks import PlaybookEngine

logger = logging.getLogger("vera")

class DecisionEngine:
    """
    Main orchestrator for deterministic campaign logic.
    Coordinates signal processing, guardrails, and playbook resolution.
    """
    
    def __init__(self):
        pass

    def evaluate_trigger(self, trigger_id: str, current_time_str: Optional[str] = None) -> Dict[str, Any]:
        """
        Coordinates context retrieval, schema mapping, safety checks, 
        and playbook decisions.
        
        Args:
            trigger_id: String unique key of the trigger context.
            current_time_str: Optional ISO string denoting target time for expiration evaluation.
            
        Returns:
            dict: The CampaignDecision structure.
            
        Raises:
            ValidationException: If contexts are missing, categories mismatch, or trigger has expired.
        """
        # 1. Retrieve raw Trigger payload
        trigger_payload = state_store.get_payload("trigger", trigger_id)
        if not trigger_payload:
            raise ValidationException(
                reason="trigger_not_found",
                details=f"Trigger ID '{trigger_id}' is not loaded in the State Store."
            )
            
        # Ingest top-level ID since get_payload returns key contents
        trigger_payload["id"] = trigger_id
        
        try:
            trigger = TriggerContext(**trigger_payload)
        except Exception as e:
            raise ValidationException(
                reason="trigger_schema_failed",
                details=f"Trigger parsing failed: {str(e)}"
            )

        # 2. Check Expiration
        eval_time = parse_datetime(current_time_str) if current_time_str else datetime.now(timezone.utc)
        expires_at = parse_datetime(trigger.expires_at)
        if expires_at and eval_time > expires_at:
            raise ValidationException(
                reason="trigger_expired",
                details=f"Trigger '{trigger_id}' expired at {trigger.expires_at}. Current eval time: {current_time_str}"
            )

        # 3. Retrieve raw Merchant payload
        merchant_payload = state_store.get_payload("merchant", trigger.merchant_id)
        if not merchant_payload:
            raise ValidationException(
                reason="merchant_not_found",
                details=f"Merchant ID '{trigger.merchant_id}' (associated with trigger '{trigger_id}') is missing."
            )
        merchant_payload["merchant_id"] = trigger.merchant_id
        
        try:
            merchant = MerchantContext(**merchant_payload)
        except Exception as e:
            raise ValidationException(
                reason="merchant_schema_failed",
                details=f"Merchant parsing failed: {str(e)}"
            )

        # 4. Retrieve Category payload
        category_payload = state_store.get_payload("category", merchant.category_slug)
        if not category_payload:
            raise ValidationException(
                reason="category_not_found",
                details=f"Category '{merchant.category_slug}' (associated with merchant '{merchant.merchant_id}') is missing."
            )
        category_payload["slug"] = merchant.category_slug
        
        try:
            category = CategoryContext(**category_payload)
        except Exception as e:
            raise ValidationException(
                reason="category_schema_failed",
                details=f"Category parsing failed: {str(e)}"
            )

        # 5. Enforce Category Match Firewall
        # Verify that category parameters on the trigger payload (if present) match merchant slug
        trigger_cat = trigger.payload.get("category")
        if trigger_cat:
            if not CategoryGuard.verify_category_match(merchant.category_slug, trigger_cat):
                raise ValidationException(
                    reason="category_firewall_breach",
                    details=f"Trigger category '{trigger_cat}' does not match merchant category '{merchant.category_slug}'."
                )

        # 6. Retrieve Customer payload (if customer scope)
        customer = None
        if trigger.scope.strip().lower() == "customer" and trigger.customer_id:
            customer_payload = state_store.get_payload("customer", trigger.customer_id)
            if not customer_payload:
                raise ValidationException(
                    reason="customer_not_found",
                    details=f"Customer ID '{trigger.customer_id}' (associated with trigger '{trigger_id}') is missing."
                )
            customer_payload["customer_id"] = trigger.customer_id
            
            try:
                customer = CustomerContext(**customer_payload)
            except Exception as e:
                raise ValidationException(
                    reason="customer_schema_failed",
                    details=f"Customer parsing failed: {str(e)}"
                )

        # 7. Resolve Campaign Decision using the PlaybookEngine
        decision = PlaybookEngine.resolve_decision(trigger, merchant, category, customer)
        logger.info(
            f"Deterministic decision completed -> Trigger: {trigger_id}, "
            f"Merchant: {merchant.merchant_id}, Playbook: {decision['playbook']}"
        )
        return decision

# Global singleton decision engine instance
decision_engine = DecisionEngine()
