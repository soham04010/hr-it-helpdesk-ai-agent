# Architecture & Security Deep Dive

## 1. End-to-End Request Flow

Both `/api/chat` and `/api/voice` converge on `helpdesk.agent.graph.run_helpdesk_turn()`:

1. **Voice Ingress (when `channel="voice"`)**
   - Validates audio payload size (`MAX_AUDIO_MB=10`) and format extension.
   - Calls Groq Whisper (`whisper-large-v3-turbo`, or OpenAI `whisper-1`) to produce a plain-text transcript.
   - Transcript enters the exact same LangGraph pipeline as typed messages — no bypass paths.

2. **Input Guardrails Node (`input_guardrails`)**
   - **Length cap** (`MAX_INPUT_CHARS=2000`) mitigates resource exhaustion / prompt flooding.
   - **Layer 1a (Regex + Base64 Smuggling)**: Blocks instruction overrides, system prompt extraction, persona jailbreaks (`DAN`), delimiter spoofing (`<|system|>`, `### SYSTEM`), SQL injection (`DROP TABLE`, `UNION SELECT`, `OR 1=1`), bulk PII dumps, and base64-encoded injection blobs.
   - **Layer 1b (Semantic LLM Classifier)**: Optional second pass (`openai/gpt-oss-20b` via Groq by default, or `gpt-4o-mini` when `LLM_PROVIDER=openai`, in strict JSON mode) catches paraphrased adversarial prompts.
   - **HR/IT Scope Gate**: Refuses off-topic domains (recipes, sports, crypto, coding tutorials) while keeping in-scope workplace questions — including topics missing from our docs (e.g., pet policy) — routed to RAG so the agent honestly reports "I don't have information on that."
   - Blocked or refused inputs jump directly to `audit_log` with **zero RAG or MCP calls**.

3. **Agent Reasoning & Bounded Tool Loop (`agent_reasoning` ↔ `execute_tools`)**
   - Uses LangGraph `StateGraph` capped at `MAX_AGENT_STEPS=6` to prevent runaway loops.
   - Tools available:
     - `search_hr_it_policies` → **Hybrid RAG** (`pgvector` cosine distance + PostgreSQL `tsvector` FTS merged with Reciprocal Rank Fusion, `k=60`). Low-confidence threshold (`RAG_MIN_SIMILARITY=0.35`) triggers `unanswerable` instead of hallucinating.
     - 7 **FastMCP** tools over `streamable-http` → parameterized SQL queries only, zero raw SQL tool, explicit column allowlist excluding Restricted PII.
   - **Defense-in-depth**: Tool outputs pass through `redact_pii()` **before** being fed back into the LLM context.

4. **Output Guardrails Node (`output_guardrails`)**
   - Enforces `unanswerable` state when RAG returns low confidence and no MCP data answered the query.
   - Runs `redact_pii()` over final text (API keys, SSN, Aadhaar, PAN, Luhn-checked credit cards, bank accounts, labeled salaries, DOB, home addresses, personal emails, phone numbers) while preserving corporate `@goaified.io` directory emails and internal IDs (`E102`, `TKT-1001`, `AST-1002`).

5. **Voice Egress & Audit Log**
   - Only **PII-redacted** final text is passed through `sanitize_for_speech()` (strips Markdown tables, pipes, dashes, and `.md` filenames) and synthesized with **`edge-tts`** (`en-IN-NeerjaNeural` MP3) by default, or OpenAI TTS (`tts-1`) when `TTS_PROVIDER=openai`.
   - Every turn — text or voice, allowed or blocked — is persisted in Postgres `audit_logs` (with query text redacted before logging).

## 2. Database Design (`db/init.sql`)
- `employees`: Organizational directory + deliberately populated synthetic Restricted PII columns.
- `leave_balances` & `leave_requests`: Normalized 2026 leave tracking.
- `it_assets`: Hardware inventory with assigned dates & warranty expiry (enabling cross-domain RAG+MCP reasoning, e.g., E108 refresh eligibility).
- `tickets`: Local ticket queue with optional `external_ref` for monday.com sync.
- `policy_chunks`: `vector(384)` (`BAAI/bge-small-en-v1.5` local ONNX embeddings) with HNSW cosine index + generated `tsvector` with GIN index for hybrid search.
- `audit_logs`: Full security & latency telemetry.
