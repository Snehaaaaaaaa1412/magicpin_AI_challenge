# Magicpin Merchant AI Assistant ("Vera")

Vera is a production-quality, stateful, and deterministic AI Merchant Growth Assistant designed to automate campaigns, share medical study insights, re-engage inactive customers, and manage dialogue flows with local merchants on WhatsApp.

Vera features a **decoupled architecture** that enforces strict boundary rules: business decisions remain 100% deterministic (written in Python logic), while LLM models serve solely as copywriters. All generated copy is validated against policy guards prior to transmission.

---

## 🚀 Key Features

*   **State Store Cache:** A thread-safe, concurrent-read/write, sequence-versioned in-memory store matching client categories, merchants, customers, triggers, and conversation histories.
*   **Ingestion Hydration:** Automatic payload sanitation, UTC datetime normalizations, and regular expression cleaners that standardize parameters (e.g. converting rupee formats like `₹299` -> `299`).
*   **Deterministic Decision Engine:** Code-driven rules that verify category firewall boundaries, monitor trigger expiration times, select optimal CTA actions, and prioritize custom coupons.
*   **Prompt Composer (XML Grounding):** Organizes context states into structured XML blocks to improve LLM generation quality and prevent hallucinations.
*   **LLM Provider with Failover:** Integrates with OpenAI-compatible APIs (Groq, OpenAI, Gemini) using strict timeouts. Automatically falls back to formatted, pre-configured templates if the LLM fails or times out.
*   **Policy Guardrails:** Screens generated copy for category-specific taboo terms (case-insensitive checks) and verifies exact CTA keyword matching.
*   **Conversation Webhooks:** Handles webhook `POST /v1/tick` and `POST /v1/reply` endpoints to manage multi-turn dialogues, detect opt-out intents, handle hostility, and block automated auto-reply message loops.

---

## 🛠️ Tech Stack

*   **Core Framework:** Python 3.11+, FastAPI, Uvicorn
*   **Data Validation:** Pydantic v2
*   **HTTP Client:** HTTPX (async client)
*   **Testing:** Unittest (async testing via `IsolatedAsyncioTestCase`)

---

## 📂 Project Structure

```
magicpin_AI_challenge/
├── app/
│   ├── conversation/         # Message loop detection, intent parsing, and states
│   │   ├── auto_reply_filter.py
│   │   ├── conversation_state.py
│   │   ├── intent_detector.py
│   │   └── reply_handler.py
│   ├── engine/               # Deficit calculations and category guard firewalls
│   │   ├── category_guard.py
│   │   ├── decision_engine.py
│   │   ├── playbooks.py
│   │   └── signals.py
│   ├── services/             # XML Prompt assembly, LLM provider, and validations
│   │   ├── composer.py
│   │   ├── context_packer.py
│   │   ├── provider.py
│   │   ├── response_validator.py
│   │   └── system_prompt.py
│   ├── bot.py                # FastAPI routes (context, tick, reply)
│   ├── config.py             # Logging configurations and env settings
│   ├── exceptions.py         # HTTP exception mappings and status codes
│   ├── hydration.py          # String sanitizers and date parsers
│   ├── schemas.py            # Pydantic v2 metadata data schemas
│   └── state.py              # Thread-safe in-memory cache registry
├── tests/                    # Unit and integration test suite
│   ├── test_composer.py
│   ├── test_config.py
│   ├── test_context_api.py
│   ├── test_conversation.py
│   ├── test_decision_engine.py
│   ├── test_endpoints.py
│   ├── test_exceptions.py
│   ├── test_hydration.py
│   ├── test_llm_layer.py
│   └── test_state.py
└── judge_simulator.py        # Magicpin's official judge simulator
```

---

## 🏁 Quick Start

### 1. Setup Virtual Environment
Install dependencies using `uv` or standard `pip`:
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Create a `.env` file at the root directory:
```env
LLM_PROVIDER=groq
LLM_API_KEY=your_api_key_here
LLM_MODEL=llama-3.3-70b-versatile
LLM_TEMPERATURE=0.0
LLM_SEED=42
LLM_TIMEOUT_SECONDS=5.0
```

### 3. Launch Web Server
Start the bot application using Uvicorn:
```bash
uvicorn app.bot:app --host 0.0.0.0 --port 8080 --reload
```

### 4. Run Magicpin Judge Simulator
Run the official simulator to run evaluation scenarios:
```bash
python judge_simulator.py
```

---

## 🧪 Run Tests

Execute the unit and integration test suite to verify code correctness:
```bash
python -m unittest discover -s tests -p "test_*.py"
```
