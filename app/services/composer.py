from typing import Dict, Any, List, Optional
from app.schemas import MerchantContext, CategoryContext, CustomerContext
from app.services.system_prompt import VERA_SYSTEM_PROMPT
from app.services.context_packer import ContextPacker

class PromptComposer:
    """
    Coordinates System and User prompt assembly for LLM consumption.
    Integrates system rules, XML packed states, and grounding parameters.
    """
    
    def __init__(self):
        pass

    def compose_prompt(
        self, 
        decision: Dict[str, Any], 
        merchant: MerchantContext, 
        category: CategoryContext, 
        history: List[Dict[str, Any]], 
        customer: Optional[CustomerContext] = None
    ) -> Dict[str, str]:
        """
        Synthesizes structured contexts into complete prompts.
        
        Returns:
            dict: { "system": system_prompt, "user": user_prompt }
        """
        # Pack the user context in structured XML formats
        user_prompt = ContextPacker.pack_user_prompt(
            decision=decision,
            merchant=merchant,
            category=category,
            history=history,
            customer=customer
        )
        
        return {
            "system": VERA_SYSTEM_PROMPT.strip(),
            "user": user_prompt.strip()
        }

# Global singleton composer instance
prompt_composer = PromptComposer()
