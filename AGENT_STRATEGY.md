# Agent Strategy: Validation, Better Tools, and Model-Driven Chaining

## Goals
- Natural, reliable agent that validates inputs, chains tools autonomously, and streams meaningful progress to the end user.
- Tools enriched with OpenAPI-derived descriptions, examples, and parameter hints to improve selection + argument quality.
- Keep latency low and UX transparent.

---

## 1) Preflight Validation (Server-Side)

Purpose: prevent bad tool calls (e.g., strings in numeric IDs), reduce 4xx churn, and guide LLM to clarification.

Implementation
- Add input normalizers and validators per tool in `tools/executors.py`.
- For required-but-unknown identifiers (e.g., `employee_id`), accept alternate keys like `search|name|email`, auto-resolve via list/search tool; if multiple matches → return a structured choices list and a short clarifying message (LLM formats it).
- Ensure every outbound request uses typed parameters (cast to int/float where needed). Guard `min/max` against string inputs.

Return Shapes
- success=True: `{"message": string, "data": <domain-json>}`
- success=False (clarification): `{"message": string, "data": [choices...], "needs": {"field": "employee_id"}}`
- success=False (hard error): `{"message": string, "error": string}`

---

## 2) Tool Schema Quality (Model-Facing)

Purpose: Make the LLM smarter at picking and parameterizing tools.

Actions
- Expand `llm/tools.py` tool schemas with:
  - Purpose-driven descriptions (what/when, pitfalls, required fields)
  - Parameter help and examples
  - Notes about ID resolution ("If you don't know employee_id, set 'search' with name or email. Do not guess IDs.")
- Map OpenAPI (see `db/factorial_openapinew.yml`) to generate consistent descriptions + examples. Keep names stable.

Re-Embedding
- Re-embed tool registry whenever schema/description/examples change (`python scripts/embed_tools.py`).
- Store examples + descriptions in `TOOL_DESCRIPTIONS`, `TOOL_EXAMPLES` (and optionally in DB), then embed.

---

## 3) System Prompt Upgrades

Add clear operating rules:
- Always validate tool arguments. Never place names into numeric ID fields.
- If an ID is unknown, first call a resolver tool (e.g., `list_employees` with `search`) to get a unique match, then call the detail tool using the numeric `employee_id`.
- If multiple candidates are returned, ask one concise clarification question listing IDs and minimal attributes.
- Prefer the shortest chain that achieves the goal.
- Format final answers in the user’s language.

---

## 4) Model-Driven Chaining (Planner Loop)

Purpose: allow the LLM to plan and chain multiple tools in a single turn.

High-Level Loop (in `app.py`)
1. Build messages = [system, history, user]. Provide selected tools (or all).
2. Call LLM (streaming). Interleave tokens to user.
3. When `tool_call` arrives:
   - Execute tool server-side (with preflight validation + auto-resolution)
   - Append a `tool` message containing normalized tool result to the messages array
   - Stream SSE event: `{ event: 'tool_call' }` then `{ event: 'tool_result' }`
   - Re-call the LLM with updated messages (keep `tools` enabled)
4. Repeat until `final`. No hard cap on tool calls, but add a safety breaker (e.g., 8) to prevent loops.

Streaming Events (SSE)
- `connected` → stream is alive
- `token` → incremental model text
- `tool_call` → name + args summary (redact sensitive)
- `tool_progress` (optional) → long-running hints
- `tool_result` → success + small summary (full data not always necessary)
- `tool_error` → failure text
- `final` → final message

---

## 5) Frontend UX Alignment

- Show tool events inline (Nuxt UI): display a compact card with tool name and short status while streaming.
- If clarification needed (executor returns multiple matches), render selectable options (chip buttons) and send the chosen ID back.
- Keep the token stream flowing even during tool execution by showing interim progress cards.

---

## 6) OpenAPI-Informed Tools

- Parse `db/factorial_openapinew.yml` to:
  - Generate/refresh tool schemas (names, descriptions, parameter hints)
  - Pull sample payloads for TOOL_EXAMPLES
  - Provide response shapes to the LLM (for better reasoning)

Optional: small script `scripts/sync_tools_from_openapi.py` that updates `llm/tools.py` and persists to DB `tool_registry`, then calls embedding.

---

## 7) Observability & Safeguards

- Persist tool calls with: name, args (redacted), status, http_status, latency, error.
- Metrics: `tool_calls_total{tool,status}`, `tool_latency_ms`, `sse_tokens_total`, `turn_tool_depth`.
- Safeguards: max chaining depth (soft), per-user rate limits, idempotency key for write ops.

---

## 8) Testing Plan

- Unit tests for validators and auto-resolution (name → ID → details).
- Chaining tests: "Get Dave’s details" → list → pick unique → details.
- Clarification tests: multiple matches → ask user to choose by ID.
- E2E streaming tests verifying event order and final response formatting.

---

## 9) Phased Implementation Plan

Phase A (foundations)
- [ ] Add preflight/auto-resolve logic to `get_employee_details`, keep prior behavior as fallback
- [ ] Harden types in all executors (int/float casts, string trims)
- [ ] Improve tool schemas (descriptions + examples). Re-embed
- [ ] Upgrade system prompt rules

Phase B (chaining)
- [ ] Implement planner loop (LLM → tool → append tool result → LLM …)
- [ ] Stream tool progress events
- [ ] Add clarification handling path and FE UI hooks

Phase C (OpenAPI & Observability)
- [ ] Script to ingest OpenAPI and refresh tool schemas/examples
- [ ] Metrics + richer audit in DB
- [ ] E2E tests for chaining & clarifications

---

## Notes
- Keep tokens streaming during tool execution via small heartbeat/tool_progress events to avoid user uncertainty.
- Start with a conservative max chain depth (e.g., 6–8) with soft warning; you can remove it later once loop stability is verified.
- Re-embed tools any time their descriptions/examples change.
