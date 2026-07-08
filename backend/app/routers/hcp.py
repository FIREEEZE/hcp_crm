from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/api/hcps", tags=["HCPs"])


@router.get("", response_model=list[schemas.HCPOut])
def list_hcps(search: Optional[str] = None, db: Session = Depends(get_db)):
    return crud.list_hcps(db, search=search)


@router.post("", response_model=schemas.HCPOut)
def create_hcp(hcp: schemas.HCPCreate, db: Session = Depends(get_db)):
    return crud.create_hcp(db, hcp)


@router.get("/{hcp_id}", response_model=schemas.HCPOut)
def get_hcp(hcp_id: str, db: Session = Depends(get_db)):
    return crud.get_hcp(db, hcp_id)
