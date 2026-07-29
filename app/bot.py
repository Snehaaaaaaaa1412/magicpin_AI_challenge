import logging
from fastapi import FastAPI
from app.config import settings, setup_logging

# Initialize structured logging configurations
setup_logging()
logger = logging.getLogger("vera")

# Initialize the core FastAPI application
app = FastAPI(
    title="magicpin Vera Merchant Assistant",
    description="Deterministic Decision Engine with LLM Response Composition",
    version=settings.bot_version
)

@app.get("/")
async def root():
    """Default welcome route to verify server status."""
    return {
        "status": "online",
        "service": "magicpin-vera-merchant-assistant",
        "version": settings.bot_version,
        "team": settings.bot_team_name
    }
