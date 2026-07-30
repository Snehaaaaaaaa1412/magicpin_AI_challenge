import re
import logging
from datetime import datetime, timezone
from typing import Optional, Any, Dict

logger = logging.getLogger("vera")

def parse_datetime(dt_str: Optional[str]) -> Optional[datetime]:
    """
    Parses an ISO 8601 string representation of a timestamp into a timezone-aware 
    datetime object in UTC. Handles trailing Z and standard offsets.
    
    Args:
        dt_str: The raw ISO 8601 string (e.g. '2026-04-26T10:00:00Z').
        
    Returns:
        datetime | None: Timezone-aware UTC datetime object, or None if parsing fails.
    """
    if not dt_str:
        return None
    try:
        # Standardize the trailing 'Z' offset notation to '+00:00' for Python compatibility
        normalized = dt_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        # Force timezone alignment to UTC if it was parsed as a naive object
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception as e:
        logger.warning(f"Failed to parse datetime string '{dt_str}': {str(e)}")
        return None


# Pre-compiled regular expression for currency parsing
RUPEE_PATTERN = re.compile(r"₹\s*([\d,]+)")


def parse_rupees(title: Optional[str]) -> Optional[int]:
    """
    Parses numeric rupee values (₹) out of service offer titles.
    
    Example:
        'Dental Cleaning @ ₹299' -> 299
        'Haircut @ ₹99' -> 99
    """
    if not title:
        return None
    match = RUPEE_PATTERN.search(title)
    if not match:
        return None
    try:
        clean_num = match.group(1).replace(",", "")
        return int(clean_num)
    except ValueError:
        return None


def parse_service_name(title: Optional[str]) -> Optional[str]:
    """
    Extracts the clean service name from an offer title by split-trimming the text 
    before the '@' separator.
    
    Example:
        'Dental Cleaning @ ₹299' -> 'Dental Cleaning'
        'Free Consultation' -> 'Free Consultation'
    """
    if not title:
        return None
    if "@" in title:
        parts = title.split("@")
        name = parts[0].strip()
        return name if name else None
    return title.strip() or None


def hydrate_category_context(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitizes CategoryContext JSON payloads, setting clean list defaults 
    and avoiding null pointers during evaluation iterations.
    """
    payload.setdefault("offer_catalog", [])
    payload.setdefault("digest", [])
    payload.setdefault("patient_content_library", [])
    payload.setdefault("seasonal_beats", [])
    payload.setdefault("trend_signals", [])
    
    # Ensure VoiceProfile nested configurations exist
    voice = payload.setdefault("voice", {})
    if isinstance(voice, dict):
        voice.setdefault("vocab_allowed", [])
        voice.setdefault("taboos", [])
        
    return payload


def hydrate_merchant_context(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitizes MerchantContext JSON payloads. Normalizes metrics averages 
    and maps delta snapshots safely.
    """
    payload.setdefault("offers", [])
    payload.setdefault("conversation_history", [])
    payload.setdefault("signals", [])
    
    # Ensure PerformanceSnapshot is safely formatted
    perf = payload.setdefault("performance", {})
    if isinstance(perf, dict):
        perf.setdefault("window_days", 30)
        perf.setdefault("views", 0)
        perf.setdefault("calls", 0)
        perf.setdefault("directions", 0)
        perf.setdefault("ctr", 0.0)
        
        # Hydrate delta checks
        delta = perf.setdefault("delta_7d", {})
        if isinstance(delta, dict):
            delta.setdefault("views_pct", 0.0)
            delta.setdefault("calls_pct", 0.0)
            
    # Hydrate CustomerAggregate
    agg = payload.setdefault("customer_aggregate", {})
    if isinstance(agg, dict):
        agg.setdefault("total_unique_ytd", 0)
        agg.setdefault("lapsed_180d_plus", 0)
        agg.setdefault("retention_6mo_pct", 0.0)
        
    return payload


def hydrate_customer_context(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitizes CustomerContext JSON payloads, initializing consent lists 
    and preference settings.
    """
    # Enforce preferences defaults
    pref = payload.setdefault("preferences", {})
    if isinstance(pref, dict):
        pref.setdefault("preferred_slots", "any")
        pref.setdefault("channel", "whatsapp")
        
    # Enforce consent structures
    consent = payload.setdefault("consent", {})
    if isinstance(consent, dict):
        consent.setdefault("opted_in_at", datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"))
        consent.setdefault("scope", [])
        
    # Enforce relationship history lists
    rel = payload.setdefault("relationship", {})
    if isinstance(rel, dict):
        rel.setdefault("services_received", [])
        
    return payload


def hydrate_trigger_context(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitizes TriggerContext JSON payloads. Ensures payload parameters are 
    initialized to dictionary structures to prevent attribute check errors.
    """
    payload.setdefault("payload", {})
    return payload
