import re
from typing import List, Dict, Any

class AutoReplyFilter:
    """
    Identifies automated messaging patterns and detects loop repetitions
    to prevent spam and resource exhaustion.
    """
    
    AUTO_REPLY_PHRASES = [
        r"out of office",
        r"automatic reply",
        r"auto-reply",
        r"auto reply",
        r"thank you for your message\. i am",
        r"currently away",
        r"will get back to you",
        r"this is an automated",
        r"automated response"
    ]

    @classmethod
    def is_auto_reply(cls, message: str) -> bool:
        """
        Checks if the message text matches common automated response patterns.
        """
        if not message:
            return False
            
        clean_msg = message.strip().lower()
        for pattern in cls.AUTO_REPLY_PHRASES:
            if re.search(pattern, clean_msg):
                return True
        return False

    @staticmethod
    def detect_loop(history: List[Dict[str, Any]], incoming_message: str) -> bool:
        """
        Checks if the incoming message matches the last 2 merchant messages 
        consecutively (forming a repeat loop of 3).
        """
        if not history or not incoming_message:
            return False
            
        incoming_clean = incoming_message.strip().lower()
        
        # Filter history to only include merchant turns
        merchant_msgs = [
            turn.get("msg", "").strip().lower()
            for turn in history
            if turn.get("from") == "merchant"
        ]
        
        # We need at least 2 prior merchant messages to form a loop of 3
        if len(merchant_msgs) < 2:
            return False
            
        # Check if the last two merchant replies match the incoming reply
        if merchant_msgs[-1] == incoming_clean and merchant_msgs[-2] == incoming_clean:
            return True
            
        return False
