import os
import logging
from typing import List
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Load environmental variables from .env file if it exists
load_dotenv()

class Settings(BaseModel):
    """
    App configuration settings, validated using Pydantic v2.
    Loads values from environment variables with safe defaults.
    """
    # LLM Settings
    llm_provider: str = Field(default="groq", description="LLM provider name (e.g. groq, openai, gemini)")
    llm_api_key: str = Field(default="", description="Secret key for the chosen LLM API provider")
    llm_model: str = Field(default="llama-3.3-70b-versatile", description="Model ID for context composition")
    llm_fallback_model: str = Field(default="llama-3.1-8b-instant", description="Fallback Model ID")
    llm_temperature: float = Field(default=0.0, description="Temperature for determinism")
    llm_seed: int = Field(default=42, description="Inference seed for reproducibility")
    llm_timeout_seconds: int = Field(default=8, description="Hard deadline for LLM response")

    # Bot Server Settings
    bot_url: str = Field(default="http://localhost:8080", description="Public or local base url of this bot")
    port: int = Field(default=8080, description="Network port to run the web server on")
    log_level: str = Field(default="INFO", description="Console logging verbosity level")

    # Team & Submission Metadata (Exposed on /v1/metadata)
    bot_team_name: str = Field(default="Team Alpha", description="Leaderboard team identifier")
    bot_team_members: List[str] = Field(
        default_factory=lambda: ["Candidate"],
        description="List of team members contributing"
    )
    bot_contact_email: str = Field(default="candidate@example.com", description="Contact email for followups")
    bot_version: str = Field(default="1.0.0", description="Semver release version of the bot")
    bot_approach: str = Field(
        default="deterministic decision engine with LLM composition fallback",
        description="Technical summary of the team approach"
    )

    @classmethod
    def load_from_env(cls) -> "Settings":
        """Factory method to construct Settings from environment variables."""
        # Convert comma-separated members string to list
        members_raw = os.getenv("BOT_TEAM_MEMBERS", "Candidate")
        if members_raw.startswith("[") and members_raw.endswith("]"):
            import json
            try:
                members = json.loads(members_raw)
            except Exception:
                members = [m.strip() for m in members_raw.strip("[]").split(",") if m.strip()]
        else:
            members = [m.strip() for m in members_raw.split(",") if m.strip()]

        try:
            port_val = int(os.getenv("PORT", "8080"))
        except ValueError:
            port_val = 8080

        try:
            temp_val = float(os.getenv("LLM_TEMPERATURE", "0.0"))
        except ValueError:
            temp_val = 0.0

        try:
            seed_val = int(os.getenv("LLM_SEED", "42"))
        except ValueError:
            seed_val = 42

        try:
            timeout_val = int(os.getenv("LLM_TIMEOUT_SECONDS", "8"))
        except ValueError:
            timeout_val = 8

        return cls(
            llm_provider=os.getenv("LLM_PROVIDER", "groq").lower().strip(),
            llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
            llm_model=os.getenv("LLM_MODEL", "llama-3.3-70b-versatile").strip(),
            llm_fallback_model=os.getenv("LLM_FALLBACK_MODEL", "llama-3.1-8b-instant").strip(),
            llm_temperature=temp_val,
            llm_seed=seed_val,
            llm_timeout_seconds=timeout_val,
            bot_url=os.getenv("BOT_URL", "http://localhost:8080").strip().rstrip("/"),
            port=port_val,
            log_level=os.getenv("LOG_LEVEL", "INFO").upper().strip(),
            bot_team_name=os.getenv("BOT_TEAM_NAME", "Team Alpha").strip(),
            bot_team_members=members,
            bot_contact_email=os.getenv("BOT_CONTACT_EMAIL", "candidate@example.com").strip(),
            bot_version=os.getenv("BOT_VERSION", "1.0.0").strip(),
            bot_approach=os.getenv("BOT_APPROACH", "deterministic decision engine with LLM composition fallback").strip()
        )


# Global singleton settings instance
settings = Settings.load_from_env()


def setup_logging() -> None:
    """Configures structured console logging with custom formatters."""
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    numeric_level = getattr(logging, settings.log_level, logging.INFO)
    
    logging.basicConfig(
        level=numeric_level,
        format=log_format,
        handlers=[logging.StreamHandler()]
    )
    # Reduce noise from underlying HTTP connections
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    
    logger = logging.getLogger("vera")
    logger.info(f"Logging initialized at level: {settings.log_level}")
    logger.info(f"Using LLM provider: {settings.llm_provider} (Model: {settings.llm_model})")
