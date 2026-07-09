import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Column, String, DateTime, Text, ForeignKey, Enum, JSON, Float, Boolean
)
from sqlalchemy.orm import relationship

from app.database import Base


def gen_uuid() -> str:
    return str(uuid.uuid4())


class InteractionType(str, enum.Enum):
    VISIT = "visit"
    CALL = "call"
    EMAIL = "email"
    VIRTUAL_MEETING = "virtual_meeting"
    CONFERENCE = "conference"
    SAMPLE_DROP = "sample_drop"


class InteractionSource(str, enum.Enum):
    FORM = "form"
    CHAT = "chat"


class Sentiment(str, enum.Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    UNKNOWN = "unknown"


class HCP(Base):
    """Healthcare Professional master record."""
    __tablename__ = "hcps"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    name = Column(String(255), nullable=False, index=True)
    specialty = Column(String(255), nullable=True)
    institution = Column(String(255), nullable=True)
    email = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    city = Column(String(120), nullable=True)
    tier = Column(String(20), nullable=True)  # e.g. A/B/C KOL tiering
    created_at = Column(DateTime, default=datetime.utcnow)

    interactions = relationship("Interaction", back_populates="hcp", cascade="all, delete-orphan")


class Interaction(Base):
    """A single logged interaction between a field rep and an HCP."""
    __tablename__ = "interactions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    hcp_id = Column(String(36), ForeignKey("hcps.id"), nullable=False)

    rep_name = Column(String(255), nullable=False, default="Demo Rep")
    interaction_type = Column(Enum(InteractionType), nullable=False, default=InteractionType.VISIT)
    source = Column(Enum(InteractionSource), nullable=False, default=InteractionSource.FORM)

    date = Column(DateTime, nullable=False, default=datetime.utcnow)
    duration_minutes = Column(Float, nullable=True)

    topics_discussed = Column(JSON, nullable=True)      # list[str]
    products_discussed = Column(JSON, nullable=True)    # list[str]
    materials_shared = Column(JSON, nullable=True)       # list[str]
    samples_dropped = Column(JSON, nullable=True)        # list[{product, qty}]

    raw_notes = Column(Text, nullable=True)              # original free text / chat transcript
    ai_summary = Column(Text, nullable=True)              # LLM-generated summary
    sentiment = Column(Enum(Sentiment), nullable=True, default=Sentiment.UNKNOWN)
    key_outcomes = Column(Text, nullable=True)            # key outcomes / agreements from the discussion

    follow_up_required = Column(Boolean, default=False)
    follow_up_notes = Column(Text, nullable=True)
    follow_up_date = Column(DateTime, nullable=True)

    compliance_flag = Column(Boolean, default=False)
    compliance_notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    hcp = relationship("HCP", back_populates="interactions")
    audit_logs = relationship("InteractionAuditLog", back_populates="interaction", cascade="all, delete-orphan")


class InteractionAuditLog(Base):
    """Tracks edits to an interaction for compliance/traceability (who changed what, when)."""
    __tablename__ = "interaction_audit_logs"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    interaction_id = Column(String(36), ForeignKey("interactions.id"), nullable=False)
    changed_fields = Column(JSON, nullable=True)   # {"field": {"old": ..., "new": ...}}
    changed_by = Column(String(255), nullable=True)
    change_reason = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    interaction = relationship("Interaction", back_populates="audit_logs")
