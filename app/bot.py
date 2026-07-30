import time
import logging
from fastapi import FastAPI
from app.config import settings, setup_logging
from app.state import state_store

# Track server start time to calculate uptime
START_TIME = time.time()

# Initialize structured logging configurations
setup_logging()
logger = logging.getLogger("vera")

from pydantic import BaseModel, Field, ValidationError
from typing import Dict, Any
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
    payload: Dict[str, Any] = Field(..., description="Raw dictionary containing context parameters")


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

