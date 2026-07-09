"""
Tools available to the LangGraph HCP-interaction agent.

Design note: each tool below is implemented as a plain Python function that takes
a SQLAlchemy `Session` plus its business arguments. The LangGraph nodes in
`graph.py` call these deterministically (reliable + fully traceable, which
matters in a regulated pharma context, where "the agent decided to log
something on its own" is not acceptable without an audit trail).

`build_langchain_tools(db)` additionally wraps each function as a proper
LangChain `Tool` with the DB session bound via closure (so it is *not* part of
the JSON schema shown to the LLM). This lets the same tool set be handed to an
LLM for native tool-calling (e.g. via `langgraph.prebuilt.create_react_agent`)
if a more autonomous agent loop is desired, without leaking a non-serializable
`Session` object into the tool schema.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import crud, schemas
from app.agent.llm import call_llm_json

COMPLIANCE_KEYWORDS = [
    "off-label", "off label", "guaranteed outcome", "unapproved use",
    "cure", "bribe", "kickback", "free trip", "cash payment",
]


# ---------------------------------------------------------------------------
# Helper tool: Compliance Check (used inside Log/Edit)
# ---------------------------------------------------------------------------
def compliance_check_tool(text: str) -> Tuple[bool, Optional[str]]:
    """
    Scans interaction notes for common regulatory red flags (off-label promotion,
    inducements, guaranteed-outcome claims) and flags the interaction for MLR/
    compliance review if any are found. Lightweight keyword pass; a production
    system would pair this with an LLM-based policy classifier.
    """
    lowered = (text or "").lower()
    hits = [kw for kw in COMPLIANCE_KEYWORDS if kw in lowered]
    if hits:
        return True, f"Flagged for review - potential compliance terms detected: {', '.join(hits)}"
    return False, None


# ---------------------------------------------------------------------------
# Tool 1: Log Interaction
# ---------------------------------------------------------------------------
def log_interaction_tool(db: Session, hcp_id: str, rep_name: str, source: str,
                          structured_fields: Dict[str, Any], raw_notes: str = "") -> Dict[str, Any]:
    """
    Persists a new HCP interaction. Structured fields (interaction_type, date,
    topics_discussed, products_discussed, materials_shared, samples_dropped,
    sentiment, follow_up_required) are produced upstream by `extract_entities_from_text`
    (LLM-powered entity extraction over free text / chat transcript). This tool
    additionally: (1) runs a compliance keyword scan on raw_notes, and
    (2) generates a short AI summary via the LLM for quick rep/manager review.
    """
    ai_summary = None
    if raw_notes:
        ai_summary = call_llm_json(
            system_prompt=(
                "You are a pharma CRM assistant. Summarize the following HCP interaction "
                "note in 1-2 concise, professional sentences suitable for a CRM record. "
                'Respond ONLY as JSON: {"summary": "..."}'
            ),
            user_prompt=raw_notes,
        ).get("summary")

    compliance_flag, compliance_notes = compliance_check_tool(raw_notes or "")

    payload = schemas.InteractionCreate(
        hcp_id=hcp_id,
        rep_name=rep_name,
        source=source,
        raw_notes=raw_notes,
        ai_summary=ai_summary,
        compliance_flag=compliance_flag,
        compliance_notes=compliance_notes,
        date=structured_fields.get("date") or datetime.utcnow(),
        interaction_type=structured_fields.get("interaction_type", "visit"),
        duration_minutes=structured_fields.get("duration_minutes"),
        topics_discussed=structured_fields.get("topics_discussed"),
        products_discussed=structured_fields.get("products_discussed"),
        materials_shared=structured_fields.get("materials_shared"),
        samples_dropped=structured_fields.get("samples_dropped"),
        sentiment=structured_fields.get("sentiment", "unknown"),
        key_outcomes=structured_fields.get("key_outcomes"),
        follow_up_required=structured_fields.get("follow_up_required", False),
        follow_up_notes=structured_fields.get("follow_up_notes"),
        follow_up_date=structured_fields.get("follow_up_date"),
    )
    db_interaction = crud.create_interaction(db, payload)
    return schemas.InteractionOut.model_validate(db_interaction).model_dump(mode="json")


# ---------------------------------------------------------------------------
# Tool 2: Edit Interaction
# ---------------------------------------------------------------------------
def edit_interaction_tool(db: Session, interaction_id: str, updates: Dict[str, Any],
                           changed_by: str = "Demo Rep", change_reason: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Modifies an already-logged interaction (e.g. "actually we discussed the new
    dosing study, not pricing" or "change the date to yesterday"). Every change
    is written to `InteractionAuditLog` (field, old value, new value, who, when,
    why) so the edit stays fully traceable for compliance review.
    """
    update_schema = schemas.InteractionUpdate(
        changed_by=changed_by, change_reason=change_reason, **updates
    )
    db_interaction = crud.update_interaction(db, interaction_id, update_schema)
    if not db_interaction:
        return None
    return schemas.InteractionOut.model_validate(db_interaction).model_dump(mode="json")


# ---------------------------------------------------------------------------
# Tool 3: Lookup HCP (entity resolution)
# ---------------------------------------------------------------------------
def lookup_hcp_tool(db: Session, name: str) -> List[Dict[str, Any]]:
    """
    Resolves a free-text HCP name mentioned in chat (e.g. "Dr. Mehta") to one or
    more candidate records in the HCP master data, including specialty and
    institution, so the agent can disambiguate when there are multiple matches.
    """
    matches = crud.find_hcp_by_name(db, name)
    return [schemas.HCPOut.model_validate(m).model_dump(mode="json") for m in matches]


# ---------------------------------------------------------------------------
# Tool 4: Fetch Interaction History (context for next-best-action)
# ---------------------------------------------------------------------------
def fetch_interaction_history_tool(db: Session, hcp_id: str, limit: int = 5) -> List[Dict[str, Any]]:
    """
    Retrieves recent past interactions with a given HCP so the agent can give the
    rep context (e.g. "last time you discussed samples of Drug X and promised a
    follow-up study reprint") before/while logging a new one.
    """
    rows = crud.list_interactions(db, hcp_id=hcp_id, limit=limit)
    return [schemas.InteractionOut.model_validate(r).model_dump(mode="json") for r in rows]


# ---------------------------------------------------------------------------
# Tool 5: Schedule Follow-up
# ---------------------------------------------------------------------------
def schedule_followup_tool(db: Session, interaction_id: str, follow_up_date: str,
                            follow_up_notes: str) -> Optional[Dict[str, Any]]:
    """
    Sets/updates the follow-up reminder fields on an interaction (e.g. "send the
    Phase III data reprint in 2 weeks"), so the CRM's task/reminder layer can
    surface it back to the rep at the right time.
    """
    update_schema = schemas.InteractionUpdate(
        follow_up_required=True,
        follow_up_date=follow_up_date,
        follow_up_notes=follow_up_notes,
        changed_by="agent",
        change_reason="Follow-up scheduled via chat",
    )
    db_interaction = crud.update_interaction(db, interaction_id, update_schema)
    if not db_interaction:
        return None
    return schemas.InteractionOut.model_validate(db_interaction).model_dump(mode="json")


# ---------------------------------------------------------------------------
# Extraction helper (LLM-powered entity/summary extraction from free text/chat)
# ---------------------------------------------------------------------------
EXTRACTION_SYSTEM_PROMPT = """You are an information-extraction engine for a pharmaceutical CRM.

You will be given the recent conversation between a field rep and a CRM
assistant, ending with the rep's most recent message. Extract structured
fields describing the HCP interaction being logged, using ALL turns of the
conversation for context -- not just the last line.

IMPORTANT: the rep's latest message is often a short, direct answer to a
clarifying question the assistant just asked (e.g. just an HCP's first name,
just the word "call", just "today", just "yes it was positive"). When that is
the case, treat the short reply as the value for whatever field the
assistant's previous message was asking about, rather than returning null
just because the reply alone doesn't look like a full interaction summary.

Return ONLY valid JSON (no markdown fences, no commentary) matching exactly this shape:
{
  "hcp_name": string or null,
  "interaction_type": one of ["visit","call","email","virtual_meeting","conference","sample_drop"] or null,
  "date": ISO-8601 date string or null (assume the date mentioned is 2026 if year is omitted),
  "duration_minutes": number or null,
  "topics_discussed": array of short strings or null,
  "products_discussed": array of short strings or null,
  "materials_shared": array of short strings or null,
  "samples_dropped": array of {"product": string, "qty": number} or null,
  "sentiment": one of ["positive","neutral","negative"] or null,
  "key_outcomes": string or null (key outcomes / agreements / commitments made during the interaction),
  "follow_up_required": boolean,
  "follow_up_notes": string or null,
  "follow_up_date": ISO-8601 date string or null
}
If a field truly cannot be determined from the conversation, use null (or false for booleans, empty array where natural).
Never invent an HCP name, product, or date that is not implied by the conversation.
"""


def extract_entities_from_text(conversation_text: str) -> Dict[str, Any]:
    return call_llm_json(EXTRACTION_SYSTEM_PROMPT, conversation_text)


# ---------------------------------------------------------------------------
# Optional: expose these as native LangChain Tools (DB bound via closure, so
# `Session` never appears in the schema shown to the LLM). Useful if you want
# to swap the deterministic graph below for an LLM-tool-calling ReAct agent.
# ---------------------------------------------------------------------------

class LookupHCPArgs(BaseModel):
    name: str = Field(description="HCP name or partial name mentioned by the rep")


class FetchHistoryArgs(BaseModel):
    hcp_id: str = Field(description="Internal HCP id")
    limit: int = Field(default=5, description="Max number of past interactions to return")


class ScheduleFollowupArgs(BaseModel):
    interaction_id: str
    follow_up_date: str = Field(description="ISO-8601 date for the follow-up")
    follow_up_notes: str


def build_langchain_tools(db: Session) -> List[StructuredTool]:
    """Bind a request-scoped DB session to each tool and return LangChain Tool objects."""
    return [
        StructuredTool.from_function(
            name="lookup_hcp",
            description=lookup_hcp_tool.__doc__,
            func=lambda name: lookup_hcp_tool(db, name),
            args_schema=LookupHCPArgs,
        ),
        StructuredTool.from_function(
            name="fetch_interaction_history",
            description=fetch_interaction_history_tool.__doc__,
            func=lambda hcp_id, limit=5: fetch_interaction_history_tool(db, hcp_id, limit),
            args_schema=FetchHistoryArgs,
        ),
        StructuredTool.from_function(
            name="schedule_followup",
            description=schedule_followup_tool.__doc__,
            func=lambda interaction_id, follow_up_date, follow_up_notes: schedule_followup_tool(
                db, interaction_id, follow_up_date, follow_up_notes
            ),
            args_schema=ScheduleFollowupArgs,
        ),
    ]
