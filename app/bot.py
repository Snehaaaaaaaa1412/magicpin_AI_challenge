import time
import logging
from typing import Dict, Any, List, Optional
from fastapi import FastAPI
from pydantic import BaseModel, Field, ValidationError

from app.config import settings, setup_logging
from app.state import state_store
from app.exceptions import ValidationException, setup_exception_handlers
from app.hydration import (
    hydrate_category_context,
    hydrate_merchant_context,
    hydrate_customer_context,
    hydrate_trigger_context
)
from app.schemas import (
    CategoryContext,
    MerchantContext,
    CustomerContext,
    TriggerContext
)

# Import deterministic engine, prompt builders, and LLM providers
from app.engine.decision_engine import decision_engine
from app.services.composer import prompt_composer
from app.services.provider import llm_provider
from app.services.response_validator import ResponseValidator
from app.services.templates import get_fallback_message

# Import conversation workflows and state managers
from app.conversation.reply_handler import reply_handler
from app.conversation.conversation_state import ConversationStateManager

# Track server start time to calculate uptime
START_TIME = time.time()

# Initialize structured logging configurations
setup_logging()
logger = logging.getLogger("vera")

# Initialize the core FastAPI application
app = FastAPI(
    title="magicpin Vera Merchant Assistant",
    description="Deterministic Decision Engine with LLM Response Composition",
    version=settings.bot_version
)

# Set up custom exception mapping
setup_exception_handlers(app)


@app.get("/")
async def root():
    """Default welcome route to verify server status."""
    return {
        "status": "online",
        "service": "magicpin-vera-merchant-assistant",
        "version": settings.bot_version,
        "team": settings.bot_team_name
    }


@app.get("/v1/healthz")
async def healthz():
    """
    Liveness probe. Used by the Magicpin Judge Harness to monitor uptime
    and verify the integrity of loaded contexts in memory.
    """
    category_count = len(state_store.get_all_payloads("category"))
    merchant_count = len(state_store.get_all_payloads("merchant"))
    customer_count = len(state_store.get_all_payloads("customer"))
    trigger_count = len(state_store.get_all_payloads("trigger"))
    
    uptime = int(time.time() - START_TIME)
    
    logger.debug(
        f"Health check invoked. Uptime: {uptime}s. "
        f"Contexts loaded -> cat: {category_count}, mx: {merchant_count}, "
        f"cx: {customer_count}, trg: {trigger_count}"
    )
    
    return {
        "status": "ok",
        "uptime_seconds": uptime,
        "contexts_loaded": {
            "category": category_count,
            "merchant": merchant_count,
            "customer": customer_count,
            "trigger": trigger_count
        }
    }


@app.get("/v1/metadata")
async def metadata():
    """
    Discovery metadata. Returns team details, engine version,
    and LLM model info for the leaderboard and reviews.
    """
    logger.debug("Metadata requested by judge harness.")
    return {
        "team_name": settings.bot_team_name,
        "team_members": settings.bot_team_members,
        "model": settings.llm_model,
        "approach": settings.bot_approach,
        "contact_email": settings.bot_contact_email,
        "version": settings.bot_version
    }


class ContextIngestRequest(BaseModel):
    scope: str = Field(..., description="Scope of the incoming context (category, merchant, customer, trigger)")
    id: str = Field(..., description="Unique identifier or slug for the context record")
    version: int = Field(..., description="Context payload version (integer sequence)")
    payload: Dict[str, Any] = Field(..., description="Raw dictionary containing context fields")


@app.post("/v1/context")
async def ingest_context(request: ContextIngestRequest):
    """
    Ingest and cache contextual layers (Category, Merchant, Customer, Trigger).
    Applies hydration defaults, runs validation schemas, verifies version conflicts,
    and stores payload in the thread-safe State Store cache.
    """
    scope = request.scope.strip().lower()
    if scope not in ("category", "merchant", "customer", "trigger"):
        raise ValidationException(
            reason="invalid_scope",
            details=f"Scope '{request.scope}' is invalid. Allowed scopes: category, merchant, customer, trigger"
        )
    
    # 1. Hydrate the dictionary to set safe default lists/dicts
    raw_payload = request.payload
    if scope == "category":
        hydrated = hydrate_category_context(raw_payload)
    elif scope == "merchant":
        hydrated = hydrate_merchant_context(raw_payload)
    elif scope == "customer":
        hydrated = hydrate_customer_context(raw_payload)
    else:  # trigger
        hydrated = hydrate_trigger_context(raw_payload)

    # Inject metadata ids into payloads for schema check matches
    if scope == "category":
        hydrated["slug"] = request.id
    elif scope == "merchant":
        hydrated["merchant_id"] = request.id
    elif scope == "customer":
        hydrated["customer_id"] = request.id
    elif scope == "trigger":
        hydrated["id"] = request.id

    # 2. Run structural schema validations
    try:
        if scope == "category":
            CategoryContext(**hydrated)
        elif scope == "merchant":
            MerchantContext(**hydrated)
        elif scope == "customer":
            CustomerContext(**hydrated)
        elif scope == "trigger":
            TriggerContext(**hydrated)
    except ValidationError as e:
        # Re-raise as our custom ValidationException to trigger the HTTP 400 handler
        raise ValidationException(
            reason="schema_validation_failed",
            details=str(e)
        )
    
    # 3. Store payload in state cache
    # This may raise StaleVersionException (mapped to HTTP 409)
    state_store.push_context(scope, request.id, request.version, raw_payload)
    
    logger.info(f"Successfully cached context -> Scope: {scope}, ID: {request.id}, Version: {request.version}")
    
    return {
        "accepted": True,
        "scope": scope,
        "id": request.id,
        "version": request.version
    }


class TickRequest(BaseModel):
    now: str
    available_triggers: List[str]


@app.post("/v1/tick")
async def run_tick(request: TickRequest):
    """
    Evaluates available triggers in order. Resolves deterministic playbooks,
    generates responses through the LLM, validates alignment, and emits up to 20 actions.
    """
    actions = []
    
    for trigger_id in request.available_triggers:
        # Enforce the hard limit of 20 outbound actions per tick execution
        if len(actions) >= 20:
            logger.info("Outbound action cap of 20 reached. Truncating batch execution.")
            break
            
        try:
            # 1. Deterministic evaluation of trigger campaign parameters
            decision = decision_engine.evaluate_trigger(trigger_id, request.now)
            
            merchant_id = decision["merchant_id"]
            customer_id = decision.get("customer_id")
            playbook = decision["playbook"]
            suppression_key = f"{playbook}_reminder_{merchant_id}"
            
            # Check suppression
            if state_store.is_suppressed(suppression_key):
                logger.info(f"Trigger {trigger_id} skipped: suppression key '{suppression_key}' is active.")
                continue
                
            # 2. Retrieve contexts needed for prompt generation
            merchant_payload = state_store.get_payload("merchant", merchant_id)
            merchant = MerchantContext(**merchant_payload)
            
            category_payload = state_store.get_payload("category", merchant.category_slug)
            category = CategoryContext(**category_payload)
            
            customer = None
            if customer_id:
                customer_payload = state_store.get_payload("customer", customer_id)
                customer = CustomerContext(**customer_payload)
                
            # Initialize conversation conversation ID
            conversation_id = f"conv_{merchant_id}"
            if customer_id:
                conversation_id = f"conv_{merchant_id}_{customer_id}"
                
            # Load message history
            conv_state = ConversationStateManager.get_or_create_state(conversation_id, merchant_id)
            history = conv_state.get("history", [])
            
            # 3. Prompt Assembly
            prompts = prompt_composer.compose_prompt(
                decision=decision,
                merchant=merchant,
                category=category,
                history=history,
                customer=customer
            )
            
            # 4. LLM response generation
            message = await llm_provider.generate_response(prompts["system"], prompts["user"])
            
            # 5. Validation and safety rules
            if message:
                is_valid, reason = ResponseValidator.validate_response(message, category, decision)
                if not is_valid:
                    logger.warning(f"LLM output failed validation: {reason}. Switching to fallback template.")
                    message = get_fallback_message(playbook, decision["variables"])
            else:
                logger.warning("LLM provider returned empty response. Resorting to fallback template.")
                message = get_fallback_message(playbook, decision["variables"])
                
            # 6. Push message log and suppress trigger key
            state_store.add_message(conversation_id, "vera", message)
            state_store.log_suppression(suppression_key)
            
            # Save the resolved decision tree in the thread cache for turn context grounding
            conv_state["last_campaign_decision"] = decision
            ConversationStateManager.save_state(conversation_id, conv_state)
            
            actions.append({
                "type": "send_message",
                "trigger_id": trigger_id,
                "conversation_id": conversation_id,
                "merchant_id": merchant_id,
                "customer_id": customer_id,
                "body": message,
                "urgency": decision["urgency"]
            })
            
        except Exception as e:
            # Shield the batch loop from individual evaluation crashers
            logger.error(f"Error executing trigger '{trigger_id}': {str(e)}", exc_info=True)
            continue
            
    return {"actions": actions}


class ReplyWebhookRequest(BaseModel):
    conversation_id: str
    merchant_id: str
    customer_id: Optional[str] = None
    from_role: str
    message: str
    received_at: Optional[str] = None
    turn_number: int = 0


@app.post("/v1/reply")
async def process_reply(request: ReplyWebhookRequest):
    """
    Ingests inbound merchant message, executes intent checks, processes auto-replies,
    updates dialogue thread state, and returns the next execution action.
    """
    res_body = await reply_handler.handle_reply(
        conversation_id=request.conversation_id,
        merchant_id=request.merchant_id,
        message=request.message,
        received_at=request.received_at,
        turn_number=request.turn_number
    )
    
    state = ConversationStateManager.get_or_create_state(request.conversation_id, request.merchant_id)
    status = state.get("status", "active").strip().lower()
    
    if res_body is None:
        return {
            "action": "end",
            "body": ""
        }
    elif status == "opted_out":
        return {
            "action": "end",
            "body": res_body
        }
    elif status == "completed":
        return {
            "action": "send",
            "body": res_body
        }
    else:
        return {
            "action": "send",
            "body": res_body
        }
