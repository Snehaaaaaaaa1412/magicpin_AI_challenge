import logging
from typing import Dict, Any, Optional, List
from app.schemas import MerchantContext, CategoryContext, TriggerContext, CustomerContext
from app.engine.signals import extract_performance_signals
from app.engine.category_guard import CategoryGuard

logger = logging.getLogger("vera")

class PlaybookEngine:
    """
    Selects playbooks, CTA text, and offers based on trigger kinds.
    Enforces deterministic business rules to ensure consistency.
    """

    @staticmethod
    def select_offer(merchant: MerchantContext, category: CategoryContext, preference_type: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Deterministic offer selection algorithm:
        1. Filters out taboo-violating offers.
        2. Prioritizes merchant's custom active offers.
        3. Falls back to category catalog templates.
        4. Matches audience preference if specified.
        """
        # Filter all custom merchant offers for safety
        safe_custom = CategoryGuard.filter_safe_merchant_offers(merchant.offers, category)
        
        # Filter category catalog templates for safety
        safe_catalog = CategoryGuard.filter_safe_template_offers(category.offer_catalog, category)
        
        # Look for matching active merchant offer
        for offer in safe_custom:
            if offer.status.strip().lower() == "active":
                return {
                    "id": offer.id,
                    "title": offer.title,
                    "source": "merchant_custom"
                }
                
        # Look in category catalog template
        for t in safe_catalog:
            if preference_type and t.audience.strip().lower() == preference_type.strip().lower():
                return {
                    "id": f"cat_{t.title.lower().replace(' ', '_')}",
                    "title": t.title,
                    "source": "category_catalog"
                }
        
        # Absolute fallback to first catalog offer if no audience preference matches
        if safe_catalog:
            return {
                "id": f"cat_{safe_catalog[0].title.lower().replace(' ', '_')}",
                "title": safe_catalog[0].title,
                "source": "category_catalog"
            }
            
        return None

    @classmethod
    def resolve_decision(cls, trigger: TriggerContext, merchant: MerchantContext, category: CategoryContext, customer: Optional[CustomerContext] = None) -> Dict[str, Any]:
        """
        Core playbook selector. Routes trigger kind to its execution pipeline.
        
        Returns:
            dict: Playbook parameters, CTA, selected offer/digest, and variables.
        """
        kind = trigger.kind.strip().lower()
        decision = {
            "trigger_id": trigger.id,
            "merchant_id": merchant.merchant_id,
            "playbook": kind,
            "cta": "",
            "selected_offer": None,
            "selected_digest": None,
            "urgency": trigger.urgency,
            "variables": {}
        }
        
        # Map variables
        decision["variables"]["owner_name"] = merchant.identity.name.split("'")[0].replace("Dr. ", "").split(" ")[0]
        decision["variables"]["merchant_name"] = merchant.identity.name
        decision["variables"]["city"] = merchant.identity.city
        decision["variables"]["locality"] = merchant.identity.locality
        
        if kind == "research_digest":
            cls._execute_research_digest(trigger, merchant, category, decision)
        elif kind == "performance_drop":
            cls._execute_performance_drop(trigger, merchant, category, decision)
        elif kind == "recall_due":
            cls._execute_recall_due(trigger, merchant, category, customer, decision)
        elif kind == "post_alert":
            cls._execute_post_alert(trigger, merchant, category, decision)
        else:
            # General fallback playbook
            cls._execute_general_fallback(trigger, merchant, category, decision)
            
        return decision

    @classmethod
    def _execute_research_digest(cls, trigger: TriggerContext, merchant: MerchantContext, category: CategoryContext, decision: Dict[str, Any]):
        """
        Playbook: Research Digest.
        Associates academic studies with corresponding merchant service promos.
        """
        payload = trigger.payload
        digest_id = payload.get("top_item_id")
        
        # Find matching digest in category list
        matching_digest = None
        for item in category.digest:
            if item.id == digest_id:
                matching_digest = item
                break
                
        # Safe fallback if digest id mismatch
        if not matching_digest and category.digest:
            matching_digest = category.digest[0]
            
        decision["selected_digest"] = matching_digest.model_dump() if matching_digest else None
        
        # Ingest variables
        if matching_digest:
            decision["variables"]["digest_title"] = matching_digest.title
            decision["variables"]["digest_summary"] = matching_digest.summary
            
        # Select offer matching the study target segment if defined
        pref_type = None
        if matching_digest and matching_digest.patient_segment:
            pref_type = "repeat_user" if "repeat" in matching_digest.patient_segment.lower() else "new_user"
            
        offer = cls.select_offer(merchant, category, preference_type=pref_type)
        decision["selected_offer"] = offer
        
        if offer:
            decision["variables"]["offer_title"] = offer["title"]
            
        decision["cta"] = "Reply 'YES' to launch this research-backed promo campaign on magicpin."

    @classmethod
    def _execute_performance_drop(cls, trigger: TriggerContext, merchant: MerchantContext, category: CategoryContext, decision: Dict[str, Any]):
        """
        Playbook: Performance Drop.
        Highlights benchmark deficits and suggests a boost deal.
        """
        signals = extract_performance_signals(merchant, category)
        
        # Determine the most critical gap
        deficit_metric = "engagement"
        current_value = ""
        peer_value = ""
        
        if "ctr_below_peer_median" in signals:
            deficit_metric = "CTR"
            current_value = f"{merchant.performance.ctr * 100:.1f}%"
            peer_value = f"{category.peer_stats.avg_ctr * 100:.1f}%"
        elif "views_below_peer_median" in signals:
            deficit_metric = "monthly views"
            current_value = str(merchant.performance.views)
            peer_value = str(category.peer_stats.avg_views_30d)
        elif "calls_below_peer_median" in signals:
            deficit_metric = "calls inquiries"
            current_value = str(merchant.performance.calls)
            peer_value = str(category.peer_stats.avg_calls_30d)
            
        decision["variables"]["deficit_metric"] = deficit_metric
        decision["variables"]["current_value"] = current_value
        decision["variables"]["peer_value"] = peer_value
        
        offer = cls.select_offer(merchant, category, preference_type="new_user")
        decision["selected_offer"] = offer
        if offer:
            decision["variables"]["offer_title"] = offer["title"]
            
        decision["cta"] = f"Reply 'BOOST' to auto-apply this coupon and launch your visibility campaign."

    @classmethod
    def _execute_recall_due(cls, trigger: TriggerContext, merchant: MerchantContext, category: CategoryContext, customer: Optional[CustomerContext], decision: Dict[str, Any]):
        """
        Playbook: Lapsed Recall.
        Targets specific lapsed users or high lapsed aggregates.
        """
        if customer:
            decision["customer_id"] = customer.customer_id
            decision["variables"]["customer_name"] = customer.identity.name
            decision["variables"]["last_visit"] = customer.relationship.last_visit
            
            # Select specific retention offer
            offer = cls.select_offer(merchant, category, preference_type="repeat_user")
            decision["selected_offer"] = offer
            if offer:
                decision["variables"]["offer_title"] = offer["title"]
                
            decision["cta"] = f"Reply 'SEND' to ping {customer.identity.name} with this loyalty incentive."
        else:
            # Aggregate lapsed warning
            lapsed_count = merchant.customer_aggregate.lapsed_180d_plus
            decision["variables"]["lapsed_count"] = lapsed_count
            
            offer = cls.select_offer(merchant, category, preference_type="repeat_user")
            decision["selected_offer"] = offer
            if offer:
                decision["variables"]["offer_title"] = offer["title"]
                
            decision["cta"] = f"Reply 'LOYALTY' to dispatch a custom promo to your {lapsed_count} lapsed customers."

    @classmethod
    def _execute_post_alert(cls, trigger: TriggerContext, merchant: MerchantContext, category: CategoryContext, decision: Dict[str, Any]):
        """
        Playbook: Post Stale Alert.
        Offers Google Post draft solutions.
        """
        stale_days = 15 # default
        for s in merchant.signals:
            if s.startswith("stale_posts:"):
                try:
                    stale_days = int(s.split(":")[1].replace("d", ""))
                except Exception:
                    pass
                    
        decision["variables"]["stale_days"] = stale_days
        decision["cta"] = "Reply 'POST' to preview and publish these stale-post drafts."

    @classmethod
    def _execute_general_fallback(cls, trigger: TriggerContext, merchant: MerchantContext, category: CategoryContext, decision: Dict[str, Any]):
        """
        Playbook Fallback.
        Safeguards response generation when kind is unknown.
        """
        offer = cls.select_offer(merchant, category)
        decision["selected_offer"] = offer
        if offer:
            decision["variables"]["offer_title"] = offer["title"]
            
        decision["cta"] = "Reply 'START' to discuss growth insights with Vera."
