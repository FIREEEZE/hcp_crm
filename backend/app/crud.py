from datetime import datetime
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app import models, schemas


# ---------- HCP ----------

def create_hcp(db: Session, hcp: schemas.HCPCreate) -> models.HCP:
    db_hcp = models.HCP(**hcp.model_dump())
    db.add(db_hcp)
    db.commit()
    db.refresh(db_hcp)
    return db_hcp


def list_hcps(db: Session, search: Optional[str] = None) -> list[models.HCP]:
    q = db.query(models.HCP)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(models.HCP.name.ilike(like), models.HCP.institution.ilike(like)))
    return q.order_by(models.HCP.name).all()


def get_hcp(db: Session, hcp_id: str) -> Optional[models.HCP]:
    return db.query(models.HCP).filter(models.HCP.id == hcp_id).first()


def find_hcp_by_name(db: Session, name: str) -> list[models.HCP]:
    like = f"%{name.strip()}%"
    return db.query(models.HCP).filter(models.HCP.name.ilike(like)).all()


# ---------- Interaction ----------

def create_interaction(db: Session, data: schemas.InteractionCreate) -> models.Interaction:
    payload = data.model_dump()
    samples = payload.get("samples_dropped")
    if samples:
        payload["samples_dropped"] = [s if isinstance(s, dict) else s for s in samples]
    db_interaction = models.Interaction(**payload)
    db.add(db_interaction)
    db.commit()
    db.refresh(db_interaction)
    return db_interaction


def list_interactions(
    db: Session, hcp_id: Optional[str] = None, limit: int = 50
) -> list[models.Interaction]:
    q = db.query(models.Interaction)
    if hcp_id:
        q = q.filter(models.Interaction.hcp_id == hcp_id)
    return q.order_by(models.Interaction.date.desc()).limit(limit).all()


def get_interaction(db: Session, interaction_id: str) -> Optional[models.Interaction]:
    return db.query(models.Interaction).filter(models.Interaction.id == interaction_id).first()


def update_interaction(
    db: Session, interaction_id: str, data: schemas.InteractionUpdate
) -> Optional[models.Interaction]:
    db_interaction = get_interaction(db, interaction_id)
    if not db_interaction:
        return None

    update_fields = data.model_dump(exclude_unset=True, exclude={"change_reason", "changed_by"})
    changed = {}
    for field, new_value in update_fields.items():
        old_value = getattr(db_interaction, field)
        if str(old_value) != str(new_value):
            changed[field] = {"old": str(old_value), "new": str(new_value)}
        setattr(db_interaction, field, new_value)

    db_interaction.updated_at = datetime.utcnow()

    if changed:
        audit = models.InteractionAuditLog(
            interaction_id=interaction_id,
            changed_fields=changed,
            changed_by=data.changed_by or "Demo Rep",
            change_reason=data.change_reason,
        )
        db.add(audit)

    db.commit()
    db.refresh(db_interaction)
    return db_interaction


def delete_interaction(db: Session, interaction_id: str) -> bool:
    db_interaction = get_interaction(db, interaction_id)
    if not db_interaction:
        return False
    db.delete(db_interaction)
    db.commit()
    return True
