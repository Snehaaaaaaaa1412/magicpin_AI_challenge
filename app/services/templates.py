# Fallback message templates for magicpin Vera

FALLBACK_TEMPLATES = {
    "research_digest": (
        "Hi Dr. {owner_name}, a recent JIDA study ({digest_title}) shows insights regarding: "
        "\"{digest_summary}\". Based on this, we recommend launching a campaign to target "
        "this cohort. Let's offer: {offer_title}. {cta}"
    ),
    "performance_drop": (
        "Hi Dr. {owner_name}, your magicpin performance audit shows a drop in {deficit_metric}. "
        "Your current average is {current_value} compared to the peer median of {peer_value}. "
        "We recommend running: {offer_title} to recover traffic. {cta}"
    ),
    "recall_due": (
        "Hi Dr. {owner_name}, {lapsed_count} of your customers have lapsed (180+ days since last visit). "
        "We suggest targeting them with this promo: {offer_title}. {cta}"
    ),
    "recall_due_individual": (
        "Hi Dr. {owner_name}, your patient {customer_name} is due for a recall "
        "(last visit was on {last_visit}). We suggest sending this incentive: {offer_title}. {cta}"
    ),
    "post_alert": (
        "Hi Dr. {owner_name}, your magicpin Google posts have been stale for {stale_days} days, "
        "which reduces search visibility. Let's post updates focusing on whitening and aligners to boost traffic. {cta}"
    ),
    "general": (
        "Hi Dr. {owner_name}, hope you are doing well. Let's set up a growth strategy on magicpin. "
        "We can activate this campaign offer: {offer_title}. {cta}"
    )
}

def get_fallback_message(playbook: str, variables: dict) -> str:
    """
    Constructs a clean, rule-compliant campaign suggestion message in case 
    the LLM service is unreachable or validation fails.
    """
    # Route individual recall trigger specifically
    template_key = playbook
    if playbook == "recall_due" and "customer_name" in variables:
        template_key = "recall_due_individual"
        
    template = FALLBACK_TEMPLATES.get(template_key, FALLBACK_TEMPLATES["general"])
    
    # Establish defaults for formatting keys to prevent KeyError crashes
    fmt_vars = {
        "owner_name": variables.get("owner_name", "Doctor"),
        "digest_title": variables.get("digest_title", "new study"),
        "digest_summary": variables.get("digest_summary", "preventative care health improvements"),
        "offer_title": variables.get("offer_title", "Special Consultation"),
        "deficit_metric": variables.get("deficit_metric", "views"),
        "current_value": variables.get("current_value", "below average"),
        "peer_value": variables.get("peer_value", "peer levels"),
        "lapsed_count": variables.get("lapsed_count", "several"),
        "customer_name": variables.get("customer_name", "Customer"),
        "last_visit": variables.get("last_visit", "recent months"),
        "stale_days": variables.get("stale_days", "15"),
        "cta": variables.get("cta", "Reply 'START' to discuss.")
    }
    
    return template.format(**fmt_vars)
