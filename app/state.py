import threading
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone

class StaleVersionException(Exception):
    """Exception raised when an incoming context version is less than or equal to the cached version."""
    def __init__(self, current_version: int):
        super().__init__(f"Incoming version is stale. Current version is {current_version}.")
        self.current_version = current_version


class StateStore:
    """
    A thread-safe, in-memory context store.
    Manages categories, merchants, customers, triggers, and conversation histories
    to fulfill the stateful requirements of the magicpin AI Challenge.
    """
    def __init__(self):
        # Master locks to ensure thread safety during concurrent read/writes
        self._lock = threading.RLock()
        
        # In-memory collections scoped by key -> {"version": int, "payload": dict}
        self._categories: Dict[str, Dict[str, Any]] = {}
        self._merchants: Dict[str, Dict[str, Any]] = {}
        self._customers: Dict[str, Dict[str, Any]] = {}
        self._triggers: Dict[str, Dict[str, Any]] = {}
        
        # Conversations mapping: conversation_id -> thread metadata and turn history
        # Schema: {
        #   "merchant_id": str,
        #   "customer_id": str | None,
        #   "state": "active" | "waiting" | "ended",
        #   "turn_index": int,
        #   "auto_reply_streak": int,
        #   "history": [{"from": str, "msg": str, "ts": str}],
        #   "updated_at": str
        # }
        self._conversations: Dict[str, Dict[str, Any]] = {}
        
        # Suppression keys mapping to verify deduplication status (suppression_key -> True)
        self._suppressed_keys: Dict[str, bool] = {}

    def push_context(self, scope: str, context_id: str, version: int, payload: Dict[str, Any]) -> bool:
        """
        Ingests context data into the designated memory pool.
        Enforces idempotency and version sequences.
        
        Args:
            scope: One of "category", "merchant", "customer", "trigger".
            context_id: Unique string key identifying the record.
            version: The sequential version integer of the incoming context.
            payload: The raw dictionary containing context fields.
            
        Returns:
            bool: True if the context was successfully written.
            
        Raises:
            StaleVersionException: If the incoming version is <= the stored version.
            ValueError: If the scope is unsupported.
        """
        with self._lock:
            # 1. Resolve target cache pool based on the scope parameter
            if scope == "category":
                pool = self._categories
            elif scope == "merchant":
                pool = self._merchants
            elif scope == "customer":
                pool = self._customers
            elif scope == "trigger":
                pool = self._triggers
            else:
                raise ValueError(f"Unsupported context scope: {scope}")
            
            # 2. Check existing version to enforce idempotency and conflict rules
            current_record = pool.get(context_id)
            if current_record:
                current_version = current_record["version"]
                if version <= current_version:
                    raise StaleVersionException(current_version=current_version)
            
            # 3. Write update atomically
            pool[context_id] = {
                "version": version,
                "payload": payload,
                "updated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            }
            return True

    def get_payload(self, scope: str, context_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves the payload of a specific context key.
        
        Args:
            scope: One of "category", "merchant", "customer", "trigger".
            context_id: Unique key.
            
        Returns:
            dict | None: The raw payload dict, or None if not found.
        """
        with self._lock:
            if scope == "category":
                record = self._categories.get(context_id)
            elif scope == "merchant":
                record = self._merchants.get(context_id)
            elif scope == "customer":
                record = self._customers.get(context_id)
            elif scope == "trigger":
                record = self._triggers.get(context_id)
            else:
                return None
            
            return record["payload"] if record else None

    def get_all_payloads(self, scope: str) -> Dict[str, Dict[str, Any]]:
        """
        Retrieves all active payloads within a specific scope.
        Useful for calculating counts for the liveness endpoint (/healthz).
        """
        with self._lock:
            if scope == "category":
                pool = self._categories
            elif scope == "merchant":
                pool = self._merchants
            elif scope == "customer":
                pool = self._customers
            elif scope == "trigger":
                pool = self._triggers
            else:
                return {}
            
            return {k: v["payload"] for k, v in pool.items()}

    def get_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves conversation thread metadata and message logs."""
        with self._lock:
            return self._conversations.get(conversation_id)

    def init_conversation(self, conversation_id: str, merchant_id: str, customer_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Initializes a conversation record if it doesn't already exist.
        
        Returns:
            dict: The conversation record state.
        """
        with self._lock:
            if conversation_id not in self._conversations:
                self._conversations[conversation_id] = {
                    "merchant_id": merchant_id,
                    "customer_id": customer_id,
                    "state": "active",
                    "turn_index": 1,
                    "auto_reply_streak": 0,
                    "history": [],
                    "updated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                }
            return self._conversations[conversation_id]

    def add_message(self, conversation_id: str, from_role: str, body: str) -> Optional[Dict[str, Any]]:
        """
        Appends a message to the conversation history thread.
        
        Args:
            conversation_id: Thread ID.
            from_role: Role of sender (e.g. "vera", "merchant", "customer").
            body: The text of the message.
            
        Returns:
            dict | None: Updated conversation state block, or None if thread is uninitialized.
        """
        with self._lock:
            thread = self._conversations.get(conversation_id)
            if not thread:
                return None
            
            # Append message to list
            thread["history"].append({
                "from": from_role,
                "msg": body,
                "ts": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            })
            thread["turn_index"] = len(thread["history"]) + 1
            thread["updated_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            return thread

    def update_conversation_state(self, conversation_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Updates specific metadata fields in an active conversation thread."""
        with self._lock:
            thread = self._conversations.get(conversation_id)
            if not thread:
                return None
            for k, v in updates.items():
                if k in thread:
                    thread[k] = v
            thread["updated_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            return thread

    def is_suppressed(self, suppression_key: str) -> bool:
        """Checks if a trigger message suppression key is logged."""
        with self._lock:
            return self._suppressed_keys.get(suppression_key, False)

    def log_suppression(self, suppression_key: str) -> None:
        """Logs a suppression key, marking the notification as sent."""
        with self._lock:
            if suppression_key:
                self._suppressed_keys[suppression_key] = True

    def teardown(self) -> None:
        """Resets the store, wiping all records to prepare for a clean test run."""
        with self._lock:
            self._categories.clear()
            self._merchants.clear()
            self._customers.clear()
            self._triggers.clear()
            self._conversations.clear()
            self._suppressed_keys.clear()


# Global singleton instance of the state store
state_store = StateStore()
