import logging
from typing import List, Dict, Any
from app.schemas import MerchantContext, CategoryContext

logger = logging.getLogger("vera")

def calculate_ctr_deficit(merchant: MerchantContext, category: CategoryContext) -> float:
    """
    Computes the percentage gap between the merchant's CTR and the category peer average.
    Positive value indicates the merchant is underperforming.
    """
    deficit = category.peer_stats.avg_ctr - merchant.performance.ctr
    return max(0.0, round(deficit, 4))


def calculate_views_deficit(merchant: MerchantContext, category: CategoryContext) -> int:
    """
    Computes the absolute gap between the merchant's monthly views and the peer average.
    """
    deficit = category.peer_stats.avg_views_30d - merchant.performance.views
    return max(0, deficit)


def calculate_calls_deficit(merchant: MerchantContext, category: CategoryContext) -> int:
    """
    Computes the absolute gap between the merchant's monthly phone call leads and the peer average.
    """
    deficit = category.peer_stats.avg_calls_30d - merchant.performance.calls
    return max(0, deficit)


def calculate_directions_deficit(merchant: MerchantContext, category: CategoryContext) -> int:
    """
    Computes the absolute gap between direction requests and the peer average.
    """
    deficit = category.peer_stats.avg_directions_30d - merchant.performance.directions
    return max(0, deficit)


def is_subscription_high_risk(merchant: MerchantContext) -> bool:
    """
    Checks if a subscription is in a high-risk state (expired, or expiring within 30 days).
    """
    status = merchant.subscription.status.lower().strip()
    if status in ("expired", "suspended"):
        return True
    if status in ("active", "trial") and merchant.subscription.days_remaining <= 30:
        return True
    return False


def extract_performance_signals(merchant: MerchantContext, category: CategoryContext) -> List[str]:
    """
    Evaluates merchant performance metrics against category benchmarks and returns 
    a list of identified growth/deficit signal labels.
    """
    signals = []
    
    # 1. Evaluate CTR
    if merchant.performance.ctr < category.peer_stats.avg_ctr:
        signals.append("ctr_below_peer_median")
        
    # 2. Evaluate Views
    if merchant.performance.views < category.peer_stats.avg_views_30d:
        signals.append("views_below_peer_median")
        
    # 3. Evaluate Call leads
    if merchant.performance.calls < category.peer_stats.avg_calls_30d:
        signals.append("calls_below_peer_median")
        
    # 4. Evaluate Direction requests
    if merchant.performance.directions < category.peer_stats.avg_directions_30d:
        signals.append("directions_below_peer_median")
        
    # 5. Evaluate Subscription health
    if is_subscription_high_risk(merchant):
        if merchant.subscription.status.lower().strip() == "expired":
            signals.append("subscription_expired")
        else:
            signals.append("subscription_expiring_soon")
            
    # Combine with any pre-populated signals passed in the merchant context
    for s in merchant.signals:
        normalized_sig = s.strip().lower()
        # Extract signal name from format like "stale_posts:22d" -> "stale_posts"
        base_name = normalized_sig.split(":")[0]
        if base_name and base_name not in signals:
            signals.append(base_name)
            
    logger.debug(f"Extracted signals for merchant {merchant.merchant_id}: {signals}")
    return signals


def calculate_lapsed_percentage(merchant: MerchantContext) -> float:
    """
    Calculates the ratio of lapsed customers (180d+) compared to the YTD active base.
    """
    ytd = merchant.customer_aggregate.total_unique_ytd
    if ytd <= 0:
        return 0.0
    lapsed = merchant.customer_aggregate.lapsed_180d_plus
    return round(lapsed / ytd, 4)
