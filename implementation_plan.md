# Implementation Plan — Magicpin AI Assistant ("Vera")

This document details the architectural layout, modules, and implementation stages of the Magicpin Merchant AI Assistant ("Vera") challenge.

---

## 🎯 Architecture Goals
1. **Decoupled Architecture:** Keep business rules and LLM content generation separated. 
2. **100% Deterministic Decision Logic:** Trigger processing, coupon matching, category firewalls, and opt-outs are handled in Python logic.
3. **Resilience & SLA Protection:** Hard-capped LLM timeouts of 5 seconds. Automatic fallback redirects to pre-configured templates if LLM is down.

---

## ⚙️ Phase Implementation Roadmap

### Phase 1: Server Setup & Configuration
*   **Target:** Setup configuration variables (`app/config.py`) and log formatting.
*   **Delivery:** Configured Pydantic-settings loading from `.env` and initialized logs.

### Phase 2: In-Memory cache Registry & Hydration
*   **Target:** Setup state engine (`app/state.py`) and date/currency hydrators (`app/hydration.py`).
*   **Delivery:** Designed thread-safe synchronizations (`RLock`), pre-compiled regex loaders for rupee text formatting, and parsed ISO datetime standardizations.

### Phase 3: Context Ingestion API
*   **Target:** Context endpoint `/v1/context` for incoming client layers.
*   **Delivery:** Runs Pydantic validators on `category`, `merchant`, `customer`, and `trigger`. Handled version constraints.

### Phase 4: Rules Decision Engine
*   **Target:** Build evaluation pipelines (`app/engine/`).
*   **Delivery:**
    *   `signals.py`: Evaluates performance averages against category peer data (CTR and views gaps).
    *   `category_guard.py`: Screens out taboo words and validates vertical containment.
    *   `playbooks.py`: Resolves CTAs, picks custom coupons, and binds template variables.
    *   `decision_engine.py`: Orchestrates trigger evaluations.

### Phase 5: XML Prompt Builder
*   **Target:** Grounding composer pipelines (`app/services/`).
*   **Delivery:** Organized states into structural XML tags to improve content copywriting and formatting.

### Phase 6: LLM Resiliency
*   **Target:** Setup completions provider, validation, and template fallbacks.
*   **Delivery:**
    *   `provider.py`: Non-blocking async completions API.
    *   `response_validator.py`: Screens generated copies for safety taboos and exact CTA inclusions.
    *   `templates.py`: Direct string replacement templates for error recovery.

### Phase 7: Webhooks & Conversations
*   **Target:** Message loop detectors, intents parsing, and webhook handlers.
*   **Delivery:**
    *   `auto_reply_filter.py`: Checks Out-of-Office responses and repeated loop sequences.
    *   `intent_detector.py`: Detects commitment, opt-out, questions, and hostility.
    *   `reply_handler.py` & `bot.py`: Implemented `/v1/tick` and `/v1/reply` webhook integration routes.

---

## 🧪 Verification Plan

All modules are verified via standard unittest execution:
*   **Total Tests:** 67 tests.
*   **Coverage:** 100% of routes, rule playbooks, LLM fallback pathways, auto-reply loop detections, and validation errors.
*   **Command:** `python -m unittest discover -s tests -p "test_*.py"`
