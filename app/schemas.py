from pydantic import BaseModel, Field
from typing import List, Optional, Any, Dict

# =============================================================================
# 1. CATEGORY CONTEXT SCHEMAS
# =============================================================================

class OfferTemplate(BaseModel):
    title: str
    value: str
    audience: str

class VoiceProfile(BaseModel):
    tone: str
    vocab_allowed: Optional[List[str]] = Field(default_factory=list)
    taboos: Optional[List[str]] = Field(default_factory=list)

class PeerStats(BaseModel):
    avg_rating: float
    avg_reviews: Optional[int] = Field(default=0, alias="avg_review_count")
    avg_review_count: Optional[int] = None
    avg_views_30d: Optional[int] = 0
    avg_calls_30d: Optional[int] = 0
    avg_directions_30d: Optional[int] = 0
    avg_ctr: float
    avg_leads_30d: Optional[int] = 0
    retention_6mo_median_pct: Optional[float] = 0.0
    scope: str

    class Config:
        populate_by_name = True

class DigestItem(BaseModel):
    id: str
    kind: str
    title: str
    source: str
    trial_n: Optional[int] = None
    patient_segment: Optional[str] = None
    summary: str

class ContentItem(BaseModel):
    id: str
    title: str
    channel: str
    body: str

class SeasonalBeat(BaseModel):
    month_range: str
    note: str

class TrendSignal(BaseModel):
    query: str
    delta_yoy: float
    segment_age: str

class CategoryContext(BaseModel):
    slug: str
    offer_catalog: List[OfferTemplate] = Field(default_factory=list)
    voice: VoiceProfile
    peer_stats: PeerStats
    digest: List[DigestItem] = Field(default_factory=list)
    patient_content_library: List[ContentItem] = Field(default_factory=list)
    seasonal_beats: List[SeasonalBeat] = Field(default_factory=list)
    trend_signals: List[TrendSignal] = Field(default_factory=list)


# =============================================================================
# 2. MERCHANT CONTEXT SCHEMAS
# =============================================================================

class MerchantIdentity(BaseModel):
    name: str
    city: str
    locality: str
    place_id: Optional[str] = None
    verified: bool
    languages: List[str] = Field(default_factory=list)

class MerchantSubscription(BaseModel):
    status: str
    plan: str
    days_remaining: int

class Delta7d(BaseModel):
    views_pct: Optional[float] = None
    calls_pct: Optional[float] = None

class PerformanceSnapshot(BaseModel):
    window_days: int
    views: int
    calls: int
    directions: int
    ctr: float
    delta_7d: Optional[Delta7d] = None

class MerchantOffer(BaseModel):
    id: str
    title: str
    status: str

class ConversationTurn(BaseModel):
    ts: str
    from_role: str = Field(alias="from")
    body: str
    engagement: Optional[str] = None

    class Config:
        populate_by_name = True

class CustomerAggregate(BaseModel):
    total_unique_ytd: int
    lapsed_180d_plus: int
    retention_6mo_pct: float

class MerchantContext(BaseModel):
    merchant_id: str
    category_slug: str
    identity: MerchantIdentity
    subscription: MerchantSubscription
    performance: PerformanceSnapshot
    offers: List[MerchantOffer] = Field(default_factory=list)
    conversation_history: List[ConversationTurn] = Field(default_factory=list)
    customer_aggregate: CustomerAggregate
    signals: List[str] = Field(default_factory=list)


# =============================================================================
# 3. CUSTOMER CONTEXT SCHEMAS
# =============================================================================

class CustomerIdentity(BaseModel):
    name: str
    phone_redacted: Optional[str] = None
    language_pref: str

class CustomerRelationship(BaseModel):
    first_visit: str
    last_visit: str
    visits_total: int
    services_received: List[str] = Field(default_factory=list)

class CustomerPreferences(BaseModel):
    preferred_slots: str
    channel: str

class CustomerConsent(BaseModel):
    opted_in_at: str
    scope: List[str] = Field(default_factory=list)

class CustomerContext(BaseModel):
    customer_id: str
    merchant_id: str
    identity: CustomerIdentity
    relationship: CustomerRelationship
    state: str
    preferences: CustomerPreferences
    consent: CustomerConsent


# =============================================================================
# 4. TRIGGER CONTEXT SCHEMAS
# =============================================================================

class TriggerContext(BaseModel):
    id: str
    scope: str
    kind: str
    source: str
    merchant_id: str
    customer_id: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    urgency: int
    suppression_key: str
    expires_at: str
