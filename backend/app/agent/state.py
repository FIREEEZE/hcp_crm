from typing import Any, Dict, List, Optional, TypedDict


class AgentState(TypedDict, total=False):
    # --- conversation context ---
    session_id: str
    rep_name: str
    user_message: str
    history: List[Dict[str, str]]          # [{"role": "user"/"assistant", "content": "..."}]

    # --- intent routing ---
    intent: str                             # "log" | "edit" | "query" | "chitchat"
    editing_interaction_id: Optional[str]

    # --- extraction ---
    extracted: Dict[str, Any]               # raw entities pulled from free text by the LLM
    hcp_matches: List[Dict[str, Any]]       # candidate HCPs found in DB
    resolved_hcp_id: Optional[str]

    # --- draft / confirmation ---
    draft_interaction: Dict[str, Any]
    missing_fields: List[str]
    requires_confirmation: bool
    confirmed: bool

    # --- outputs ---
    reply: str
    stage: str                              # "collecting" | "confirming" | "logged" | "edited" | "clarifying"
    logged_interaction: Optional[Dict[str, Any]]
