# Conceptual Design — LangGraph AI Agent for the HCP Log Interaction Screen

## 1. Objective recap

The Log Interaction Screen lets a pharma field rep record an interaction with a
Healthcare Professional (HCP) two ways:

- **Structured form** — dropdowns, chip inputs, date pickers.
- **Conversational chat** — the rep types (or eventually speaks) what happened
  in plain language, and an LLM-backed LangGraph agent turns that into the same
  structured record.

Both paths write to the same `interactions` table through the same two core
tools (`log_interaction_tool`, `edit_interaction_tool`), so a manager reviewing
data later can't tell — and doesn't need to know — whether a record came from
a form or a conversation.

## 2. Role of the LangGraph agent

Think of the agent as a **field-savvy CRM analyst sitting next to the rep**,
not a generic chatbot. Its job is narrow and specific:

1. **Listen** to a free-text description of an interaction (or an edit request).
2. **Extract** structured entities from it — who, what, when, which products,
   samples, sentiment, follow-ups — using an LLM (Groq `gemma2-9b-it`) as an
   information-extraction engine rather than a free-roaming conversationalist.
3. **Resolve ambiguity** against real CRM data (e.g. "Dr. Mehta" might match
   two HCPs — the agent asks which one instead of guessing).
4. **Never write to the database silently.** Every new interaction is shown
   back to the rep as a draft ("chart note") for a one-word confirmation
   before it's persisted — this matters in a regulated industry where an
   incorrect or hallucinated CRM entry has compliance consequences.
5. **Keep a full audit trail** on every edit: field, old value, new value, who
   changed it, and why — so an AI-assisted edit is exactly as traceable as a
   manual one.
6. **Flag, not block.** If notes contain language that could be an MLR/
   compliance concern (e.g. off-label claims), the agent flags the record for
   human review rather than silently dropping or altering the rep's words.

Architecturally, the agent is implemented as a **LangGraph `StateGraph`**
(see `backend/app/agent/graph.py`) rather than a single prompt-and-hope loop,
because a CRM conversation is a multi-step, stateful process (collect → 
resolve → confirm → commit) where each step has a clear, auditable
responsibility. The graph is re-entered once per HTTP request with the
session's persisted state, so it naturally supports **human-in-the-loop**
confirmation: the graph always stops at a "terminal" node (clarification
question, confirmation summary, or final result) and hands control back to
the rep — it never chains multiple side-effecting actions in a row without
the human seeing the intermediate result.

```
 START
   │
   ▼
 classify_intent ───────────────┬───────────────┐
   │ (new/continuing log)       │ (edit request) │ (rep said "yes")
   ▼                            ▼                 ▼
 extract_entities          apply_edit_flow    finalize_log
   │  (LLM: gemma2-9b-it)   (Tool 2: Edit)     (Tool 1: Log)
   ▼                            │                 │
 resolve_hcp                    ▼                 ▼
   │ (Tool 3: Lookup HCP)      END               END
   ▼
 check_missing_fields
   │
   ├─ missing → request_clarification → END
   └─ complete → build_confirmation → END
```

## 3. The five (+) tools

Each tool is a small, single-purpose function with a clear input/output
contract — the same design LangChain/LangGraph expects for tool-calling, and
(not coincidentally) the same discipline a real CRM API needs regardless of
whether an LLM is involved.

### Tool 1 — `log_interaction_tool` (required)

**Purpose:** create a new interaction record, from either the form or the chat
agent.

**How it captures data:**
- Accepts a `structured_fields` dict — already-parsed fields such as
  `interaction_type`, `date`, `topics_discussed`, `products_discussed`,
  `samples_dropped`, `sentiment`, `follow_up_required/notes/date`.
- In the **chat** path, those structured fields come from a dedicated LLM
  extraction call (`extract_entities_from_text`, Groq `gemma2-9b-it`) run over
  the rep's free text with a strict JSON-only system prompt — the model's only
  job is entity/attribute extraction, not conversation, which keeps outputs
  parseable and low-latency/cheap (hence a small, fast model like `gemma2-9b-it`
  rather than the 70B model for this step).
- It also takes `raw_notes` (the free-text note or full chat transcript) and:
  - calls the LLM again to produce a 1–2 sentence **AI summary** for quick
    scanning by the rep's manager;
  - runs a **compliance keyword scan** (`compliance_check_tool`) over the raw
    text and sets `compliance_flag` / `compliance_notes` if red-flag terms
    (e.g. "off-label", "guaranteed outcome") are present.
- Persists everything via SQLAlchemy to the `interactions` table, linked to
  the resolved `hcp_id`.
- Returns the full serialized interaction (including the joined HCP record) so
  the UI can render a confirmation immediately.

### Tool 2 — `edit_interaction_tool` (required)

**Purpose:** modify an already-logged interaction — via the form ("edit"
button on a past record) or via chat ("actually we talked about pricing, not
dosing").

**How it allows modification:**
- Takes an `interaction_id` and a dict of only the fields that changed
  (`InteractionUpdate` — every field optional, so a partial correction doesn't
  require resending the whole record).
- In the chat path, the same LLM extraction function is reused on the rep's
  correction message, but only non-null fields are treated as updates —
  everything the rep didn't mention is left untouched.
- Before applying the update, the current value of every changed field is
  captured; after applying it, an `InteractionAuditLog` row is written with
  `{field: {old, new}}`, `changed_by`, `change_reason`, and a timestamp. This
  is the traceability layer a compliance/MLR reviewer would need to answer
  "who changed this record, and from what, to what, and why?"
- Returns the updated, serialized interaction.

### Tool 3 — `lookup_hcp_tool`

**Purpose:** entity resolution — turn a name mentioned in chat into a real HCP
record (or a short list of candidates to disambiguate).

- Fuzzy/partial name search against the `hcps` master table.
- If exactly one match → auto-resolved, conversation continues.
- If multiple matches → the agent asks the rep to pick one (by institution,
  in the demo UI), rather than guessing and mis-attributing an interaction to
  the wrong doctor — a mistake with real compliance weight in this domain.
- If zero matches → the agent asks for clarification / offers to create a new
  HCP record (extension point, not wired into the demo's happy path).

### Tool 4 — `fetch_interaction_history_tool`

**Purpose:** give the agent (and the rep) context before logging a new
interaction — "what did we already discuss with this HCP, and what did we
promise them?"

- Returns the N most recent interactions for a given `hcp_id`.
- Powers the "Recent Interactions" panel in the UI, and could be used by the
  agent to proactively surface an open follow-up ("Last visit you promised a
  Phase III reprint — did you send it?") in a fuller implementation.

### Tool 5 — `schedule_followup_tool`

**Purpose:** a sales-activity tool distinct from logging the interaction
itself — turning a spoken commitment ("I'll send the study data next week")
into a structured follow-up the CRM's task/reminder layer can surface later.

- Sets `follow_up_required=True`, `follow_up_date`, `follow_up_notes` on an
  interaction.
- Kept as its own tool (rather than folded silently into `log_interaction_tool`)
  because a follow-up can also be added or changed independently, after the
  interaction is already logged — e.g. a manager or rep updating just the
  follow-up plan.

### Tool 6 (supporting) — `compliance_check_tool`

**Purpose:** a lightweight, deterministic guardrail used inside both Log and
Edit — keyword-scans notes for common regulatory red flags (off-label
promotion language, inducements, guaranteed-outcome claims) and flags the
record for MLR/compliance review. Implemented as a fast keyword pass in the
demo; a production system would pair this with a dedicated LLM policy
classifier and a real MLR review queue.

## 4. Why this division of labor

- **LLM (gemma2-9b-it)** does exactly two things: (a) turn free text into
  structured JSON, (b) summarize free text into 1–2 sentences. Both are
  narrow, low-temperature, JSON-constrained tasks — a good fit for a small,
  fast, cheap model. `llama-3.3-70b-versatile` is wired in as an automatic
  fallback (`app/agent/llm.py`) if the smaller model errors or returns
  malformed JSON, trading latency for reliability only when needed.
- **LangGraph** owns the *process*: routing between logging/editing/
  confirming, resolving ambiguity, and — critically — always stopping at a
  human checkpoint before anything is written to the database.
- **Deterministic Python tools** own the *side effects*: nothing touches the
  database except through `log_interaction_tool` / `edit_interaction_tool`,
  so the same validation, summarization, and compliance-scanning logic
  applies no matter which UI path (form or chat) triggered it.
