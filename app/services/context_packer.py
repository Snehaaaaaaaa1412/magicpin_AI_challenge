from typing import Dict, Any, List, Optional
from app.schemas import MerchantContext, CategoryContext, CustomerContext

class ContextPacker:
    """
    Compiles context variables, historical messages, and decision parameters
    into structured XML blocks to optimize LLM grounding and model comprehension.
    """

    @staticmethod
    def pack_category_rules(category: CategoryContext) -> str:
        """Packages category voice metrics and taboo guidelines."""
        taboos_str = ", ".join([f"'{t}'" for t in category.voice.taboos]) if category.voice.taboos else "None"
        vocab_allowed_str = ", ".join([f"'{v}'" for v in category.voice.vocab_allowed]) if category.voice.vocab_allowed else "None"
        
        return f"""<category_rules>
  <slug>{category.slug}</slug>
  <tone>{category.voice.tone}</tone>
  <vocab_allowed>[{vocab_allowed_str}]</vocab_allowed>
  <taboos>[{taboos_str}]</taboos>
</category_rules>"""

    @staticmethod
    def pack_merchant_context(merchant: MerchantContext) -> str:
        """Packages merchant business parameters, names, localities, and metrics."""
        offers_str = "\n".join([
            f"    - ID: {o.id}, Title: {o.title}, Status: {o.status}"
            for o in merchant.offers
        ]) if merchant.offers else "    - No custom offers loaded"

        return f"""<merchant_context>
  <merchant_name>{merchant.identity.name}</merchant_name>
  <locality>{merchant.identity.locality}</locality>
  <city>{merchant.identity.city}</city>
  <performance>
    <views>{merchant.performance.views}</views>
    <calls>{merchant.performance.calls}</calls>
    <directions>{merchant.performance.directions}</directions>
    <ctr>{merchant.performance.ctr * 100:.2f}%</ctr>
  </performance>
  <custom_offers>
{offers_str}
  </custom_offers>
</merchant_context>"""

    @staticmethod
    def pack_campaign_decision(decision: Dict[str, Any]) -> str:
        """Packages selected coupons, playbooks, and Call-to-Actions (CTAs)."""
        offer = decision.get("selected_offer")
        offer_str = f"ID: {offer['id']}, Title: {offer['title']}" if offer else "None"
        
        digest = decision.get("selected_digest")
        digest_str = f"Title: {digest['title']}, Summary: {digest['summary']}" if digest else "None"

        return f"""<campaign_decision>
  <playbook>{decision['playbook']}</playbook>
  <selected_offer>{offer_str}</selected_offer>
  <selected_digest>{digest_str}</selected_digest>
  <cta>{decision['cta']}</cta>
</campaign_decision>"""

    @staticmethod
    def pack_conversation_history(history: List[Dict[str, Any]]) -> str:
        """Standardizes multi-turn message turns into an XML sequence block."""
        if not history:
            return "<conversation_history>\n  - No prior messages.\n</conversation_history>"
            
        turns = []
        for turn in history:
            role = turn.get("from", "unknown")
            msg = turn.get("msg", "").strip()
            turns.append(f"  <turn sender=\"{role}\">{msg}</turn>")
            
        turns_str = "\n".join(turns)
        return f"""<conversation_history>
{turns_str}
</conversation_history>"""

    @classmethod
    def pack_user_prompt(
        cls, 
        decision: Dict[str, Any], 
        merchant: MerchantContext, 
        category: CategoryContext, 
        history: List[Dict[str, Any]], 
        customer: Optional[CustomerContext] = None
    ) -> str:
        """
        Orchestrates all packages into the final XML input prompt for LLM evaluation.
        """
        blocks = [
            cls.pack_category_rules(category),
            cls.pack_merchant_context(merchant),
            cls.pack_campaign_decision(decision)
        ]
        
        # Hydrate customer specific attributes if present
        if customer:
            blocks.append(f"""<customer_context>
  <customer_name>{customer.identity.name}</customer_name>
  <last_visit>{customer.relationship.last_visit}</last_visit>
  <state>{customer.state}</state>
</customer_context>""")
            
        # Append message history
        blocks.append(cls.pack_conversation_history(history))
        
        # Inject decision variables for explicit grounding
        vars_str = "\n".join([
            f"  <{k}>{v}</#{k}>" for k, v in decision.get("variables", {}).items()
        ]).replace("</#", "</") # Safe closing tags
        
        blocks.append(f"""<grounding_variables>
{vars_str}
</grounding_variables>""")
        
        return "\n\n".join(blocks)
