from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.agent.tools import log_interaction_tool, edit_interaction_tool

router = APIRouter(prefix="/api/interactions", tags=["Interactions"])


@router.get("", response_model=list[schemas.InteractionOut])
def list_interactions(hcp_id: Optional[str] = None, limit: int = 50, db: Session = Depends(get_db)):
    return crud.list_interactions(db, hcp_id=hcp_id, limit=limit)


@router.get("/{interaction_id}", response_model=schemas.InteractionOut)
def get_interaction(interaction_id: str, db: Session = Depends(get_db)):
    db_interaction = crud.get_interaction(db, interaction_id)
    if not db_interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")
    return db_interaction


@router.post("", response_model=schemas.InteractionOut)
def create_interaction(data: schemas.InteractionCreate, db: Session = Depends(get_db)):
    """
    Structured-form submission path. Routes through the same `log_interaction_tool`
    used by the conversational agent (Tool 1: Log Interaction) so both entry
    points share identical validation, AI summarization, and compliance checks.
    """
    hcp = crud.get_hcp(db, data.hcp_id)
    if not hcp:
        raise HTTPException(status_code=404, detail="HCP not found")

    result = log_interaction_tool(
        db=db,
        hcp_id=data.hcp_id,
        rep_name=data.rep_name,
        source=data.source.value if hasattr(data.source, "value") else data.source,
        structured_fields=data.model_dump(),
        raw_notes=data.raw_notes or "",
    )
    return result


@router.patch("/{interaction_id}", response_model=schemas.InteractionOut)
def update_interaction(interaction_id: str, data: schemas.InteractionUpdate, db: Session = Depends(get_db)):
    """Structured-form edit path (Tool 2: Edit Interaction)."""
    result = edit_interaction_tool(
        db=db,
        interaction_id=interaction_id,
        updates=data.model_dump(exclude_unset=True, exclude={"changed_by", "change_reason"}),
        changed_by=data.changed_by or "Demo Rep",
        change_reason=data.change_reason,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Interaction not found")
    return result


@router.delete("/{interaction_id}")
def delete_interaction(interaction_id: str, db: Session = Depends(get_db)):
    ok = crud.delete_interaction(db, interaction_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Interaction not found")
    return {"deleted": True}
