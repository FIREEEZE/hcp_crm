"""
Conversational entry point for the Log Interaction Screen's "Chat" mode.

Each call runs ONE turn of the LangGraph agent (`app/agent/graph.py`) against
the session's persisted `AgentState`. State is kept in a simple in-memory dict
here for demo purposes; swap `SESSIONS` for a LangGraph checkpointer
(e.g. `langgraph.checkpoint.postgres.PostgresSaver`) backed by the same
Postgres/MySQL instance for production/multi-worker deployments.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.agent.graph import run_turn
from app.agent.state import AgentState

router = APIRouter(prefix="/api/chat", tags=["Chat"])

SESSIONS: dict[str, AgentState] = {}


def _get_or_create_state(session_id: str, rep_name: str) -> AgentState:
    if session_id not in SESSIONS:
        SESSIONS[session_id] = AgentState(
            session_id=session_id,
            rep_name=rep_name,
            history=[],
            draft_interaction={},
            hcp_matches=[],
            resolved_hcp_id=None,
            editing_interaction_id=None,
            stage="collecting",
            requires_confirmation=False,
        )
    return SESSIONS[session_id]


@router.post("", response_model=schemas.ChatResponse)
def chat(req: schemas.ChatRequest, db: Session = Depends(get_db)):
    state = _get_or_create_state(req.session_id, req.rep_name)
    state["user_message"] = req.message

    # A fresh "logged" turn resets the draft so the rep can log a new interaction
    if state.get("stage") == "logged":
        state["draft_interaction"] = {}
        state["resolved_hcp_id"] = None
        state["hcp_matches"] = []
        state["stage"] = "collecting"

    result_state = run_turn(db, state)
    SESSIONS[req.session_id] = result_state

    result_state.setdefault("history", []).extend([
        {"role": "user", "content": req.message},
        {"role": "assistant", "content": result_state.get("reply", "")},
    ])

    logged = result_state.get("logged_interaction")
    return schemas.ChatResponse(
        session_id=req.session_id,
        reply=result_state.get("reply", ""),
        stage=result_state.get("stage", "collecting"),
        draft_interaction=result_state.get("draft_interaction"),
        logged_interaction=logged,
        requires_confirmation=result_state.get("requires_confirmation", False),
    )


@router.post("/{session_id}/edit/{interaction_id}", response_model=schemas.ChatResponse)
def start_edit_session(session_id: str, interaction_id: str, rep_name: str = "Demo Rep"):
    """Puts a chat session into 'editing' mode targeting a specific past interaction."""
    state = _get_or_create_state(session_id, rep_name)
    state["editing_interaction_id"] = interaction_id
    state["stage"] = "editing"
    SESSIONS[session_id] = state
    return schemas.ChatResponse(
        session_id=session_id,
        reply="Sure — what would you like to change about that interaction?",
        stage="editing",
        requires_confirmation=False,
    )


@router.post("/{session_id}/reset")
def reset_session(session_id: str):
    SESSIONS.pop(session_id, None)
    return {"reset": True}
