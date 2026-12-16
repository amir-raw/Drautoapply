"""
Tailoring API
=============
Endpoints to trigger and retrieve per-job tailored documents.
"""

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.models import Application
from backend.app.services.document_tailor import DocumentTailor
from backend.app.services.matcher import FormMatcher
import json

router = APIRouter(prefix="/api/tailoring", tags=["tailoring"])


@router.post("/generate/{application_id}")
def generate_tailored_docs(application_id: int, db: Session = Depends(get_db)):
    """
    Generate tailored cover letter and professional summary for a specific application.
    Uses the stored job_analysis_json and user profile.
    """
    app = db.query(Application).filter(Application.id == application_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    matcher = FormMatcher(db)
    profile = matcher.get_user_profile_dict()
    documents = matcher.get_documents_dict()
    cv_text = documents["cv"].extracted_text if "cv" in documents else ""

    # Parse stored job analysis or create a basic one from available fields
    job_analysis = {}
    if app.job_analysis_json:
        try:
            job_analysis = json.loads(app.job_analysis_json)
        except Exception:
            pass

    if not job_analysis:
        job_analysis = {
            "job_title": app.job_title,
            "company": app.institution_or_company,
            "required_skills": [],
            "tone": "formal",
            "summary": app.notes or ""
        }

    tailor = DocumentTailor()
    cl_path = tailor.generate_tailored_cover_letter(job_analysis, profile, cv_text, application_id)
    summary = tailor.generate_professional_summary(job_analysis, profile, cv_text)

    # Persist to app record (preserve existing cover letter if generation failed)
    if cl_path:
        app.tailored_cover_letter_path = cl_path
    app.tailored_summary = summary
    db.commit()

    return {
        "application_id": application_id,
        "tailored_cover_letter_path": cl_path,
        "tailored_summary": summary,
        "job_title": app.job_title,
        "company": app.institution_or_company
    }


@router.get("/preview/{application_id}")
def preview_tailored_docs(application_id: int, db: Session = Depends(get_db)):
    """Return the tailored document content for preview in the UI."""
    app = db.query(Application).filter(Application.id == application_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    cover_letter_text = None
    if app.tailored_cover_letter_path:
        try:
            cover_letter_text = Path(app.tailored_cover_letter_path).read_text(encoding="utf-8")
        except Exception:
            pass

    return {
        "application_id": application_id,
        "cover_letter": cover_letter_text,
        "summary": app.tailored_summary,
        "has_tailored_docs": cover_letter_text is not None or app.tailored_summary is not None
    }
