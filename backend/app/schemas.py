from datetime import datetime
from typing import List, Optional, Dict, Any

from pydantic import BaseModel, ConfigDict

from app.models import InteractionType, InteractionSource, Sentiment


# ---------- HCP ----------

class HCPBase(BaseModel):
    name: str
    specialty: Optional[str] = None
    institution: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    city: Optional[str] = None
    tier: Optional[str] = None


class HCPCreate(HCPBase):
    pass


class HCPOut(HCPBase):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_at: datetime


# ---------- Interaction ----------

class SampleDrop(BaseModel):
    product: str
    qty: int


class InteractionBase(BaseModel):
    hcp_id: str
    rep_name: str = "Demo Rep"
    interaction_type: InteractionType = InteractionType.VISIT
    date: datetime
    duration_minutes: Optional[float] = None
    topics_discussed: Optional[List[str]] = None
    products_discussed: Optional[List[str]] = None
    materials_shared: Optional[List[str]] = None
    samples_dropped: Optional[List[SampleDrop]] = None
    raw_notes: Optional[str] = None
    ai_summary: Optional[str] = None
    sentiment: Optional[Sentiment] = Sentiment.UNKNOWN
    key_outcomes: Optional[str] = None
    follow_up_required: bool = False
    follow_up_notes: Optional[str] = None
    follow_up_date: Optional[datetime] = None
    compliance_flag: bool = False
    compliance_notes: Optional[str] = None


class InteractionCreate(InteractionBase):
    source: InteractionSource = InteractionSource.FORM


class InteractionUpdate(BaseModel):
    """All fields optional -- only provided fields are changed (used by the Edit Interaction tool)."""
    rep_name: Optional[str] = None
    interaction_type: Optional[InteractionType] = None
    date: Optional[datetime] = None
    duration_minutes: Optional[float] = None
    topics_discussed: Optional[List[str]] = None
    products_discussed: Optional[List[str]] = None
    materials_shared: Optional[List[str]] = None
    samples_dropped: Optional[List[SampleDrop]] = None
    raw_notes: Optional[str] = None
    ai_summary: Optional[str] = None
    sentiment: Optional[Sentiment] = None
    key_outcomes: Optional[str] = None
    follow_up_required: Optional[bool] = None
    follow_up_notes: Optional[str] = None
    follow_up_date: Optional[datetime] = None
    compliance_flag: Optional[bool] = None
    compliance_notes: Optional[str] = None
    change_reason: Optional[str] = None
    changed_by: Optional[str] = None


class InteractionOut(InteractionBase):
    model_config = ConfigDict(from_attributes=True)
    id: str
    source: InteractionSource
    created_at: datetime
    updated_at: datetime
    hcp: Optional[HCPOut] = None


# ---------- Chat ----------

class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    session_id: str
    message: str
    history: Optional[List[ChatMessage]] = None
    rep_name: str = "Demo Rep"


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    stage: str                              # e.g. "collecting" | "confirming" | "logged" | "editing"
    draft_interaction: Optional[Dict[str, Any]] = None
    logged_interaction: Optional[InteractionOut] = None
    requires_confirmation: bool = False
