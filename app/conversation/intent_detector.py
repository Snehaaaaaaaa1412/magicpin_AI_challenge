import re

class IntentDetector:
    """
    Detects merchant intents from incoming message text deterministically.
    Categorizes intents into: opt_out, commitment, question, hostile, or general.
    """
    
    COMMIT_KEYWORDS = {"yes", "boost", "send", "post", "loyalty", "start", "ok", "okay", "confirm", "agree"}
    OPT_OUT_KEYWORDS = {"stop", "opt out", "no thanks", "remove", "don't message", "unsubscribe", "exit", "cancel"}
    HOSTILE_KEYWORDS = {"stupid", "idiot", "spam", "annoying", "fuck", "hate", "scam", "trash"}
    QUESTION_KEYWORDS = {"how", "what", "why", "who", "price", "cost", "explain", "details", "query", "help"}

    @classmethod
    def detect_intent(cls, message: str, expected_cta: str = "") -> str:
        """
        Determines the intent of the incoming message using keyword matching.
        """
        if not message:
            return "general"
            
        clean_msg = message.strip().lower()
        # Remove punctuation for clean matching
        clean_msg = re.sub(r"[^\w\s]", "", clean_msg)
        words = set(clean_msg.split())
        
        # 1. Check for expected CTA commitment matching first
        if expected_cta:
            # Extract key trigger word from CTA (e.g. "BOOST" from "Reply 'BOOST'")
            match = re.search(r"['\"](\w+)['\"]", expected_cta)
            if match:
                cta_word = match.group(1).lower()
                if cta_word in clean_msg or cta_word in words:
                    return "commitment"

        # 2. Check for explicit opt-out requests
        for kw in cls.OPT_OUT_KEYWORDS:
            if kw in clean_msg:
                return "opt_out"
                
        # 3. Check for general commitment keywords
        if words.intersection(cls.COMMIT_KEYWORDS):
            return "commitment"
            
        # 4. Check for hostile or abusive expressions
        for kw in cls.HOSTILE_KEYWORDS:
            if kw in clean_msg:
                return "hostile"
                
        # 5. Check for questions or informational queries
        for kw in cls.QUESTION_KEYWORDS:
            if kw in clean_msg:
                return "question"
                
        return "general"
