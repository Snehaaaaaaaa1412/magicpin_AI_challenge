import httpx
import logging
from typing import Optional, Dict, Any
from app.config import settings

logger = logging.getLogger("vera")

class LLMProvider:
    """
    Communicates with LLM API providers (Groq, OpenAI, Gemini) 
    using async HTTP requests with strict timeouts and error mapping.
    """
    
    def __init__(self):
        pass

    async def generate_response(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """
        Sends the prompts to the configured LLM API provider.
        Returns the message string, or None if the request fails or times out.
        """
        api_key = settings.llm_api_key.strip()
        provider = settings.llm_provider.lower().strip()
        
        # Fast exit if no API key is provided, shifting execution to fallbacks
        if not api_key:
            logger.warning("LLM API key is empty. Bypassing provider and falling back to template.")
            return None

        # Resolve HTTP endpoint and headers based on the selected provider
        if provider == "groq":
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
        elif provider == "gemini":
            url = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
        else:  # Default to openai standard URL
            url = "https://api.openai.com/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }

        body = {
            "model": settings.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": settings.llm_temperature,
            "max_tokens": 512
        }

        # Inject seed for deterministic generation if supported
        if settings.llm_seed is not None:
            body["seed"] = settings.llm_seed

        # Execute async post request with strict timeout limits
        try:
            async with httpx.AsyncClient() as client:
                logger.info(f"Sending LLM request to {provider} (Model: {settings.llm_model}, Timeout: {settings.llm_timeout_seconds}s)")
                response = await client.post(
                    url,
                    json=body,
                    headers=headers,
                    timeout=float(settings.llm_timeout_seconds)
                )
                
                # Check for client or server failures
                if response.status_code != 200:
                    logger.error(
                        f"LLM provider returned status code {response.status_code}. "
                        f"Response: {response.text}"
                    )
                    return None
                    
                data = response.json()
                choices = data.get("choices", [])
                if choices:
                    message_content = choices[0].get("message", {}).get("content", "")
                    return message_content.strip()
                    
                logger.error("LLM response matches expected schema but contains no choices.")
                return None

        except httpx.TimeoutException:
            logger.warning(
                f"LLM request timed out after {settings.llm_timeout_seconds} seconds. "
                "Resorting to fallback templates."
            )
            return None
        except Exception as e:
            logger.error(f"Failed to communicate with LLM provider: {str(e)}")
            return None

# Global singleton LLM provider instance
llm_provider = LLMProvider()
