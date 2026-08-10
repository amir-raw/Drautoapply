from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.models import PlatformCredential
from backend.app.schemas import CredentialCreate, CredentialResponse

router = APIRouter(prefix="/api/credentials", tags=["credentials"])


@router.get("/", response_model=List[CredentialResponse])
def list_credentials(db: Session = Depends(get_db)):
    return db.query(PlatformCredential).all()


@router.post("/", response_model=CredentialResponse)
def save_credential(
    cred_in: CredentialCreate,
    db: Session = Depends(get_db)
):
    existing = db.query(PlatformCredential).filter(
        PlatformCredential.platform_name == cred_in.platform_name.lower()
    ).first()

    if existing:
        existing.username = cred_in.username
        existing.password = cred_in.password
        db.commit()
        db.refresh(existing)
        return existing
    else:
        cred = PlatformCredential(
            platform_name=cred_in.platform_name.lower(),
            username=cred_in.username,
            password=cred_in.password
        )
        db.add(cred)
        db.commit()
        db.refresh(cred)
        return cred


@router.delete("/{cred_id}")
def delete_credential(cred_id: int, db: Session = Depends(get_db)):
    cred = db.query(PlatformCredential).filter(PlatformCredential.id == cred_id).first()
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")
    db.delete(cred)
    db.commit()
    return {"message": "Credential deleted successfully"}
