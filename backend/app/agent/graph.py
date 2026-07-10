"""
LangGraph state graph for the "Log Interaction via Chat" agent.

Flow (per user turn):

  START -> classify_intent -+-> extract_entities -> resolve_hcp -> check_missing_fields
                             |                                        |-> request_clarification (END)
                             |                                        `-> build_confirmation     (END)
                             |
                             +-> apply_edit_flow (END)          [user is editing a past interaction]
                             `-> finalize_log    (END)          [user just confirmed a draft]

Each HTTP request to /chat runs exactly one "turn" of this graph against the
session's persisted `AgentState`. State is round-tripped by the caller
(`app/routers/chat.py`), which keeps a per-session dict -- in production this
would be a LangGraph checkpointer backed by Postgres/Redis.
"""
from datetime import datetime
from typing import Any, Dict, Literal

from langgraph.graph import StateGraph, START, END
from sqlalchemy.orm import Session

from app.agent.state import AgentState
from app.agent.llm import call_llm_json
from app.agent import tools

REQUIRED_FIELDS = ["resolved_hcp_id", "interaction_type", "date"]

CONFIRM_WORDS = ["yes", "confirm", "looks good", "correct", "log it", "save it", "that's right", "go ahead"]
REJECT_WORDS = ["no", "wrong", "change", "actually", "edit", "fix", "not quite"]


# ---------------------------------------------------------------------------
# Node: classify_intent
# ---------------------------------------------------------------------------
def classify_intent(state: AgentState) -> AgentState:
    msg = state["user_message"].strip().lower()
    stage = state.get("stage", "collecting")

    if state.get("editing_interaction_id"):
        state["intent"] = "edit"
    elif stage == "confirming" and any(w in msg for w in CONFIRM_WORDS) and not any(w in msg for w in REJECT_WORDS):
        state["intent"] = "confirm_yes"
    elif stage == "confirming":
        state["intent"] = "correction"
    else:
        state["intent"] = "log"
    return state


def _route_after_classify(state: AgentState) -> Literal["edit", "finalize", "extract"]:
    intent = state["intent"]
    if intent == "edit":
        return "edit"
    if intent == "confirm_yes":
        return "finalize"
    return "extract"  # covers "log" (new) and "correction" (merge into existing draft)


# ---------------------------------------------------------------------------
# Node: extract_entities  (LLM: gemma2-9b-it via Groq)
# ---------------------------------------------------------------------------
def extract_entities(state: AgentState) -> AgentState:
    extracted = tools.extract_entities_from_text(state["user_message"])
    state["extracted"] = extracted

    draft = dict(state.get("draft_interaction") or {})
    for key in ["interaction_type", "date", "duration_minutes", "topics_discussed",
                "products_discussed", "materials_shared", "samples_dropped",
                "sentiment", "follow_up_required", "follow_up_notes", "follow_up_date"]:
        if extracted.get(key) not in (None, [], ""):
            draft[key] = extracted[key]
    if extracted.get("hcp_name"):
        draft["hcp_name_mentioned"] = extracted["hcp_name"]

    state["draft_interaction"] = draft
    return state


# ---------------------------------------------------------------------------
# Node: resolve_hcp
# ---------------------------------------------------------------------------
def resolve_hcp(state: AgentState, db: Session) -> AgentState:
    draft = state["draft_interaction"]
    if state.get("resolved_hcp_id"):
        return state  # already resolved earlier in the conversation

    name = draft.get("hcp_name_mentioned")
    if not name:
        state["hcp_matches"] = []
        return state


    # Always attempt DB resolution based on the extracted/mentioned name.
    # If DB returns exactly one match, we resolve.
    matches = tools.lookup_hcp_tool(db, name)

    state["hcp_matches"] = matches
    if len(matches) == 1:
        state["resolved_hcp_id"] = matches[0]["id"]
        draft["hcp_name_resolved"] = matches[0]["name"]
    return state


# ---------------------------------------------------------------------------
# Node: check_missing_fields
# ---------------------------------------------------------------------------
def check_missing_fields(state: AgentState) -> AgentState:
    draft = state["draft_interaction"]
    missing = []

    user_msg = (state.get("user_message") or "").strip().lower()

    # 1) Always clarify HCP resolution
    if not state.get("resolved_hcp_id"):
        missing.append("hcp_matches" if state.get("hcp_matches") else "hcp_name")

    # 2) Required core fields
    if not draft.get("interaction_type"):
        missing.append("interaction_type")

    # Date: also clarify relative dates so we don't silently assume
    relative_date_triggers = [
        "today",
        "yesterday",
        "tomorrow",
        "last week",
        "this week",
        "next week",
        "last month",
        "this month",
        "next month",
    ]
    date_is_relative = any(t in user_msg for t in relative_date_triggers)

    if not draft.get("date") or (draft.get("date") and date_is_relative):
        missing.append("date")

    # Ensure we have a resolved name for user-facing confirmation
    if draft.get("hcp_name_mentioned") and not draft.get("hcp_name_resolved"):
        if "hcp_name" not in missing:
            missing.append("hcp_name")

    # 3) Step-by-step “every field if not given”
    # Topics / products / materials / samples
    if not draft.get("topics_discussed"):
        missing.append("topics_discussed")
    # products_discussed question removed by request

    if not draft.get("materials_shared"):
        missing.append("materials_shared")
    if not draft.get("samples_dropped"):
        missing.append("samples_dropped")

    # Sentiment
    if not draft.get("sentiment"):
        missing.append("sentiment")

    # Follow-up
    if draft.get("follow_up_required") is None:
        missing.append("follow_up_required")
    # If follow-up required, we need follow up date + notes
    if draft.get("follow_up_required"):
        if not draft.get("follow_up_date"):
            missing.append("follow_up_date")
        if draft.get("follow_up_notes") in (None, "", []):
            missing.append("follow_up_notes")

    state["missing_fields"] = missing
    return state




def _route_after_missing_check(state: AgentState) -> Literal["clarify", "confirm"]:
    route = "clarify" if state["missing_fields"] else "confirm"

    # Debug: helps verify why we are skipping follow-ups.
    # (Printed server-side to terminal running uvicorn.)
    try:
        print(
            "[agent][missing_check]"\
            , "user_message=", (state.get("user_message") or "")[:120],
            "missing_fields=", state.get("missing_fields"),
            "route=", route,
            "stage(before)=", state.get("stage"),
            "draft_interaction.date=", (state.get("draft_interaction") or {}).get("date"),
        )
    except Exception:
        pass

    return route



# ---------------------------------------------------------------------------
# Node: request_clarification (terminal)
# ---------------------------------------------------------------------------
def request_clarification(state: AgentState) -> AgentState:
    missing = state["missing_fields"]

    # Ask one question at a time: pick the first missing field in order.
    # (The order is defined by check_missing_fields.)
    def _first_of(fields):
        for f in fields:
            if f in missing:
                return f
        return None

    # HCP
    field = _first_of(["hcp_matches", "hcp_name"])
    if field == "hcp_matches" and len(state.get("hcp_matches", [])) > 1:
        names = ", ".join(
            f'{m["name"]} ({m.get("institution") or "n/a"})' for m in state["hcp_matches"]
        )
        state["reply"] = f"I found a few HCPs matching that name: {names}. Which one did you mean?"
    elif field == "hcp_name":
        state["reply"] = "Which HCP was this interaction with?"

    # Interaction type / Date
    elif "interaction_type" in missing:
        state["reply"] = "What was the interaction type (visit, call, email, virtual meeting, conference, or sample drop)?"
    elif "date" in missing:
        state["reply"] = "What date did this interaction happen?"

    # Topics / Products / Materials / Samples
    elif "topics_discussed" in missing:
        state["reply"] = "What topics did you discuss (e.g., efficacy, safety, patient selection, guidelines)?"
    elif "products_discussed" in missing:
        state["reply"] = "Which product(s) were discussed?"
    elif "materials_shared" in missing:
        state["reply"] = "What materials were shared (brochure, slides, protocol, etc.)?"
    elif "samples_dropped" in missing:
        state["reply"] = "Were samples dropped? If yes, list product and quantity."

    # Sentiment
    elif "sentiment" in missing:
        state["reply"] = "Overall sentiment: positive, neutral, or negative?"

    # Follow-up
    elif "follow_up_required" in missing:
        state["reply"] = "Was a follow-up required (yes/no)?"
    elif "follow_up_date" in missing:
        state["reply"] = "What is the follow-up date?"
    elif "follow_up_notes" in missing:
        state["reply"] = "Any follow-up notes or details?"

    else:
        state["reply"] = "Could you give me a bit more detail about the interaction?"

    state["stage"] = "collecting"
    state["requires_confirmation"] = False
    return state



# ---------------------------------------------------------------------------
# Node: build_confirmation (terminal)
# ---------------------------------------------------------------------------
def build_confirmation(state: AgentState) -> AgentState:
    draft = state["draft_interaction"]
    lines = [
        f"HCP: {draft.get('hcp_name_resolved', 'Unknown')}",
        f"Type: {draft.get('interaction_type')}",
        f"Date: {draft.get('date')}",
    ]
    if draft.get("topics_discussed"):
        lines.append(f"Topics: {', '.join(draft['topics_discussed'])}")
    if draft.get("products_discussed"):
        lines.append(f"Products: {', '.join(draft['products_discussed'])}")
    if draft.get("samples_dropped"):
        samples = ", ".join(f"{s['product']} x{s['qty']}" for s in draft["samples_dropped"])
        lines.append(f"Samples: {samples}")
    if draft.get("follow_up_required"):
        lines.append(f"Follow-up: {draft.get('follow_up_notes') or 'yes'} ({draft.get('follow_up_date') or 'no date set'})")

    summary = "\n".join(lines)
    state["reply"] = f"Here's what I've got:\n\n{summary}\n\nShall I log this? (yes / tell me what to change)"
    state["stage"] = "confirming"
    state["requires_confirmation"] = True
    return state


# ---------------------------------------------------------------------------
# Node: finalize_log (terminal) -- calls Tool 1: Log Interaction
# ---------------------------------------------------------------------------
def finalize_log(state: AgentState, db: Session) -> AgentState:
    draft = state["draft_interaction"]
    result = tools.log_interaction_tool(
        db=db,
        hcp_id=state["resolved_hcp_id"],
        rep_name=state.get("rep_name", "Demo Rep"),
        source="chat",
        structured_fields=draft,
        raw_notes=_render_transcript(state),
    )
    state["logged_interaction"] = result
    state["stage"] = "logged"
    state["requires_confirmation"] = False
    compliance_note = " Note: this interaction was flagged for compliance review." if result.get("compliance_flag") else ""
    state["reply"] = f"Logged! The interaction with {result['hcp']['name']} has been saved.{compliance_note}"
    return state


# ---------------------------------------------------------------------------
# Node: apply_edit_flow (terminal) -- calls Tool 2: Edit Interaction
# ---------------------------------------------------------------------------
def apply_edit_flow(state: AgentState, db: Session) -> AgentState:
    extracted = tools.extract_entities_from_text(state["user_message"])
    updates: Dict[str, Any] = {}
    for key in ["interaction_type", "date", "duration_minutes", "topics_discussed",
                "products_discussed", "materials_shared", "samples_dropped",
                "sentiment", "follow_up_required", "follow_up_notes", "follow_up_date"]:
        if extracted.get(key) not in (None, [], ""):
            updates[key] = extracted[key]

    result = tools.edit_interaction_tool(
        db=db,
        interaction_id=state["editing_interaction_id"],
        updates=updates,
        changed_by=state.get("rep_name", "Demo Rep"),
        change_reason="Updated via chat",
    )
    if result is None:
        state["reply"] = "I couldn't find that interaction to edit."
    else:
        state["logged_interaction"] = result
        state["reply"] = "Updated. " + ", ".join(f"{k} -> {v}" for k, v in updates.items() if v)
    state["stage"] = "edited"
    return state


def _render_transcript(state: AgentState) -> str:
    history = state.get("history") or []
    lines = [f"{h['role']}: {h['content']}" for h in history]
    lines.append(f"user: {state['user_message']}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------
def build_graph(db: Session):
    """
    Builds (and compiles) the LangGraph StateGraph for one request. `db` is
    closed over so nodes that touch the database (`resolve_hcp`, `finalize_log`,
    `apply_edit_flow`) can use the current request's session.
    """
    graph = StateGraph(AgentState)

    graph.add_node("classify_intent", classify_intent)
    graph.add_node("extract_entities", extract_entities)
    graph.add_node("resolve_hcp", lambda s: resolve_hcp(s, db))
    graph.add_node("check_missing_fields", check_missing_fields)
    graph.add_node("request_clarification", request_clarification)
    graph.add_node("build_confirmation", build_confirmation)
    graph.add_node("finalize_log", lambda s: finalize_log(s, db))
    graph.add_node("apply_edit_flow", lambda s: apply_edit_flow(s, db))

    graph.add_edge(START, "classify_intent")
    graph.add_conditional_edges(
        "classify_intent",
        _route_after_classify,
        {"edit": "apply_edit_flow", "finalize": "finalize_log", "extract": "extract_entities"},
    )
    graph.add_edge("extract_entities", "resolve_hcp")
    graph.add_edge("resolve_hcp", "check_missing_fields")
    graph.add_conditional_edges(
        "check_missing_fields",
        _route_after_missing_check,
        {"clarify": "request_clarification", "confirm": "build_confirmation"},
    )
    graph.add_edge("request_clarification", END)
    graph.add_edge("build_confirmation", END)
    graph.add_edge("finalize_log", END)
    graph.add_edge("apply_edit_flow", END)

    return graph.compile()


def run_turn(db: Session, state: AgentState) -> AgentState:
    """Runs one conversational turn through the compiled graph and returns the updated state."""
    compiled = build_graph(db)
    result: AgentState = compiled.invoke(state)
    return result
