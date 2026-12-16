import os
import re
import shutil
from typing import List
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.models import Document
from backend.app.schemas import DocumentResponse
from backend.app.config import UPLOAD_DIR
from backend.app.services.doc_parser import extract_text_from_file

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("/", response_model=List[DocumentResponse])
def list_documents(db: Session = Depends(get_db)):
    return db.query(Document).order_by(Document.updated_at.desc()).all()


@router.post("/upload", response_model=DocumentResponse)
def upload_document(
    doc_type: str = Form(..., pattern="^(cv|cover_letter|research_statement|teaching_statement|portfolio)$"),
    version_name: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a filename")

    ext = Path(file.filename).suffix.lower()
    safe_version = re.sub(r"[^a-zA-Z0-9_-]+", "_", version_name.strip().lower()).strip("_") or "default"
    save_filename = f"{doc_type}_{safe_version}{ext}"
    dest_path = (UPLOAD_DIR / save_filename).resolve()
    if not dest_path.is_relative_to(UPLOAD_DIR.resolve()):
        raise HTTPException(status_code=400, detail="Invalid filename")

    # Save file locally
    with open(dest_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Extract raw text
    extracted_text = extract_text_from_file(str(dest_path))

    # Existing document of type check
    existing = db.query(Document).filter(Document.type == doc_type, Document.version_name == version_name).first()
    if existing:
        if existing.file_path and existing.file_path != str(dest_path) and os.path.exists(existing.file_path):
            try:
                os.remove(existing.file_path)
            except OSError:
                pass
        existing.file_path = str(dest_path)
        existing.extracted_text = extracted_text
        doc_record = existing
    else:
        doc_record = Document(
            type=doc_type,
            version_name=version_name,
            file_path=str(dest_path),
            extracted_text=extracted_text
        )
        db.add(doc_record)

    db.commit()
    db.refresh(doc_record)
    return doc_record


@router.delete("/{doc_id}")
def delete_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if os.path.exists(doc.file_path):
        try:
            os.remove(doc.file_path)
        except Exception:
            pass

    db.delete(doc)
    db.commit()
    return {"message": "Document deleted successfully"}
