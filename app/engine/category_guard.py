import logging
from typing import List, Dict, Any
from app.schemas import CategoryContext, MerchantOffer, OfferTemplate

logger = logging.getLogger("vera")

class CategoryGuard:
    """
    Implements deterministic boundary controls (Firewalls) to prevent 
    policy violations (taboo words, mismatch categories) before LLM generation.
    """
    
    @staticmethod
    def is_content_safe(content: str, category: CategoryContext) -> bool:
        """
        Checks if a string contains any category-specific taboo words.
        Performs case-insensitive checks to protect brand safety.
        """
        if not content:
            return True
            
        normalized_content = content.lower()
        # Clean voice taboos list
        taboos = category.voice.taboos
        
        for taboo in taboos:
            normalized_taboo = taboo.strip().lower()
            if not normalized_taboo:
                continue
            # Simple substring matching for safety
            if normalized_taboo in normalized_content:
                logger.warning(
                    f"Policy violation: Found taboo word '{taboo}' in proposed content."
                )
                return False
        return True

    @classmethod
    def filter_safe_merchant_offers(cls, offers: List[MerchantOffer], category: CategoryContext) -> List[MerchantOffer]:
        """
        Filters out any active merchant offers containing taboo terms.
        """
        safe_offers = []
        for offer in offers:
            if cls.is_content_safe(offer.title, category):
                safe_offers.append(offer)
            else:
                logger.warning(
                    f"Offer '{offer.title}' (ID: {offer.id}) flagged and removed due to taboo violation."
                )
        return safe_offers

    @classmethod
    def filter_safe_template_offers(cls, templates: List[OfferTemplate], category: CategoryContext) -> List[OfferTemplate]:
        """
        Filters out any catalog offer templates containing taboo terms.
        """
        safe_templates = []
        for t in templates:
            if cls.is_content_safe(t.title, category):
                safe_templates.append(t)
            else:
                logger.warning(
                    f"Template offer '{t.title}' flagged and removed due to taboo violation."
                )
        return safe_templates

    @staticmethod
    def verify_category_match(merchant_category: str, trigger_category: str) -> bool:
        """
        Enforces category containment. Triggers must strictly match the merchant's 
        category vertical to prevent cross-posting errors.
        """
        m_cat = merchant_category.strip().lower()
        t_cat = trigger_category.strip().lower()
        
        # Exact match or containment checks
        if m_cat == t_cat:
            return True
            
        logger.error(
            f"Category firewall breach: Attempted to run trigger for category '{t_cat}' "
            f"on a merchant belonging to category '{m_cat}'."
        )
        return False
