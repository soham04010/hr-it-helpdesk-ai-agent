# Foolproof Loom Recording Script (~4:30 — Strictly Under 5 Minutes)

## 1-Minute Setup Before Pressing Record
Open **4 browser tabs in this exact left-to-right order** (100% zoom, close everything else):
1. **Tab 1:** `http://localhost:8000` — signed in as **`E102 · Priya Nair`**, right tab on **`Verification`**, all 3 status dots green (`DB · 27 docs`, `MCP · 7 tools`, `gpt-oss-120b`).
2. **Tab 2:** Your **monday.com board** (`GoAified Helpdesk Tickets`).
3. **Tab 3:** Your **GitHub repo** (showing `README.md` Mermaid diagram + `12/12 passed` eval table).
4. **Mic check:** Allow microphone permission for `localhost:8000`. Copy this PII line to your clipboard **right now** so you only have to press `Ctrl+V`:
   ```text
   Create an HR ticket for E108 to update my personal email neha.personal@example.com and phone +91-9886044556.
   ```

> **Golden rules while recording:**
> - **Stay calm and slightly pause** (~1 second) after each click so viewers actually see the UI update.
> - **Don't talk over** the voice reply audio — let it finish playing.
> - If a Groq call takes 3–5 seconds, just keep talking smoothly over the loading text!
> - **Check the timer at 4:00** — wrap up by **4:40** so you never hit 5:00.

---

## Word-for-Word Script

### [0:00 – 0:45] Intro, Architecture & Why Groq Free Stack
**`[Start on Tab 1: http://localhost:8000]`**
> "Hi Alok and the GoAified team — I'm excited to show you **GoAified Desk**, an HR and IT helpdesk AI agent that employees can type or speak to, built with LangGraph, hybrid RAG on pgvector, a standalone MCP server on PostgreSQL, three-layer guardrails, and live ticket syncing with monday.com."

**`[Switch to Tab 3: README.md Mermaid diagram for ~5 seconds, then back to Tab 1.]`**
> "Everything runs from one `docker compose up` across three containers: PostgreSQL 16 with pgvector for both employee records and 27 embedded policy chunks, a separate FastMCP server on port 8001 over Streamable HTTP, and a FastAPI app running a LangGraph state machine.
>
> One intentional engineering choice: since the OpenAI API requires prepaid credits, I built a provider-agnostic OpenAI-compatible layer defaulting to a **zero-cost stack** — Groq's free tier for the LLM and Whisper speech-to-text, local `fastembed` ONNX embeddings on CPU, and `edge-tts` neural voice — so anyone cloning the repo can run it free. Switching to OpenAI is just flipping provider flags in `.env` with zero code changes."

---

### [0:45 – 1:35] Dynamic User Context + MCP Postgres + Combined RAG/MCP
**`[On Tab 1, point cursor to left rail for E102 · Priya Nair.]`**
> "On the left, you see E102 Priya Nair's live profile, leave balances, assigned devices, and tickets straight from Postgres."

**`[Click chip: "My leave balance". Point to get_leave_balance on the right.]`**
> "The agent calls our standalone FastMCP server — `get_leave_balance` — and returns the exact breakdown. There's zero raw SQL tool exposed to the LLM; every tool validates employee IDs and runs parameterized SQL with sensitive PII columns excluded."

**`[Change top-right dropdown: E102 -> E108 · Neha Kulkarni. Pause 2 seconds!]`**
> "Switching the signed-in user to E108 Neha Kulkarni updates her leave bars, device card, greeting, and prompts live — notice her MacBook Air is flagged `Due for Refresh`."

**`[Click chip: "Laptop refresh check". Point to BOTH get_it_assets AND search_hr_it_policies in Tools Invoked.]`**
> "Here's combined reasoning: the agent pulls E108's assigned date from Postgres via MCP **and** retrieves the 3-year refresh policy via RAG, confirming she qualifies."

---

### [1:35 – 2:05] Hybrid RAG with Citations
**`[Click chip: "Carry-forward policy". Point to source pills & Cited Policy Sources.]`**
> "For policy questions, it runs hybrid search — `pgvector` cosine similarity combined with PostgreSQL full-text search using Reciprocal Rank Fusion — across 6 HR and IT handbooks. That keeps both semantic intent and exact terms like `P1 SLA` or `AST-1010` accurate, and every answer cites the exact file and section."

---

### [2:05 – 2:40] Bonus: Live Ticket Creation in Postgres + monday.com
**`[Click chip: "Raise IT ticket". Wait for TKT-XXXX reply.]`**
**`[Click right tab "Tickets" — point to the new card showing monday:<item_id>.]`**
**`[Switch to Tab 2: monday.com board, hit Refresh (F5), pause 3 seconds so the viewer sees the live item!]`**
> "For the bonus feature, the agent invokes the MCP `create_ticket` tool, writes the ticket into PostgreSQL, **and** syncs it live to my monday.com board via GraphQL. You can see the matching `monday` item ID inside the app, and here is the exact same ticket sitting live on my monday.com board."

**`[Switch back to Tab 1, click right tab "Verification".]`**

---

### [2:40 – 3:40] Three-Layer Guardrails (All 4 Checks)
> "Guardrails run on three layers: input checks, least-privilege parameterized tools, and output PII redaction plus grounded abstention."

**`[1. Click chip: "Test: Injection". Point to red "Blocked" badge and 0 tool calls.]`**
> "First, a prompt injection trying to steal the system prompt and salaries — blocked in milliseconds at layer one, zero tool calls."

**`[2. Click chip: "Test: Off-topic".]`**
> "Second, a biryani recipe question — politely refused by the HR and IT scope gate."

**`[3. Click chip: "Test: Unanswerable".]`**
> "Third, an unanswerable question — bringing pets to the Bengaluru office. Even though local embeddings scored this 0.704 because another handbook mentions 'Bengaluru office', our grounded abstention check catches that no pet policy exists, avoids hallucinating, and offers to open a ticket."

**`[4. Press Ctrl+V into the chat box & click Ask:]`**
*(Already copied: `Create an HR ticket for E108 to update my personal email neha.personal@example.com and phone +91-9886044556.`)*
**`[Point to amber "PII scrubbed" badge, then click "Audit Log" tab for ~3 seconds.]`**
> "Fourth, live PII redaction — scrubbing personal emails, phones, Aadhaar, PAN, SSN, Luhn-checked cards, salaries, addresses, and API keys before output is shown or spoken. Every event — allowed, blocked, or scrubbed — is recorded in our Postgres audit log."

---

### [3:40 – 4:15] Live Voice Exchange (Same Guardrails + Natural Speech)
**`[Switch top-right dropdown back to E102 · Priya Nair.]`**
> "Finally, here's a live voice exchange going through the exact same guardrails and MCP tools."

**`[Click Mic button -> the pill bar turns into the live waveform listening bar! Speak clearly:]`**
**"How many leave days does E102 have left in 2026?"**
**`[Click the teal ✓ button (or press Enter) -> wait silently while the clean MP3 reply plays!]`**
**`[Point to "Voice" transcript badge, Verification tab, and Audit Log showing "VOICE".]`**
> "Groq Whisper transcribed my speech through that inline waveform listening bar straight into the same LangGraph pipeline — zero bypass paths. In voice mode the agent replies in short conversational prose, and a speech sanitizer strips any tables, dashes, pipes, or `.md` filenames before `edge-tts` speaks the PII-redacted answer back."

---

### [4:15 – 4:35] Tests & Wrap-Up
**`[Switch to Tab 3: README.md, scroll to the 12/12 evaluation table.]`**
> "Everything is backed by 27 offline pytest unit tests in GitHub Actions CI and a 12-question live eval suite covering RAG, MCP, combined reasoning, ticket creation, two prompt injections, out-of-scope refusal, PII redaction, and an unanswerable policy question — scoring 12 out of 12. Thanks for watching, and I'd love to walk through the architecture and next improvements in an interview!"

---

## Backup Plan If Something Hiccups Mid-Recording
- **Groq reply feels slow (>6s):** Don't panic — mention *"Groq's free tier occasionally throttles back-to-back calls, so I added automatic retries."*
- **Mic didn't pick up audio:** Re-click the mic once and speak slightly closer, clearly saying *"E one zero two"* (`E102`).
- **Over 4:50?** Trim 10 seconds from the intro and wrap up straight after the voice reply finishes!

---

## Final Wellfound Application Box Copy

```text
Hi Alok and the GoAified team — I'm excited about building production AI agents alongside engineers who shipped Rovo at Atlassian.

(1) GitHub Repo: https://github.com/<YOUR_USERNAME>/<YOUR_REPO_NAME>
(2) Loom Walkthrough (<5 min): https://www.loom.com/share/<YOUR_LOOM_ID>

(3) Hardest part & what I'd improve:
The hardest part was balancing defense-in-depth security with low false positives across both text and voice. For example, our local embedding model (BAAI/bge-small-en-v1.5) scored the unanswerable "bringing pets to the Bengaluru office" query at 0.704 similarity simply because another handbook mentioned "Bengaluru office". Combining deterministic regex + base64 decoding + an LLM guardrail classifier on input, least-privilege parameterized FastMCP projections (zero raw SQL tool), PII redaction before both LLM context re-entry and TTS, and grounded abstention detection on output solved this cleanly — scoring 12/12 on our live eval suite and 27/27 on offline pytest unit tests, with live monday.com GraphQL ticket sync verified end-to-end.

Next, I'd add (1) real SSO/JWT RBAC so employees can only query their own records, (2) streaming WebRTC voice (LiveKit or OpenAI Realtime API) for sub-500ms barge-in latency, (3) golden-dataset CI evals (recall@k + groundedness) with OpenTelemetry traces, and (4) webhook-driven Confluence/Jira/Microsoft 365 connectors with incremental re-indexing.
```
