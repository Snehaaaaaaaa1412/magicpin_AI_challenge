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

from app.exceptions import setup_exception_handlers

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
