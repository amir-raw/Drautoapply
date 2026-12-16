"""
Resume Tailor API Routes
========================
POST /api/resume-tailor/analyse         — Phase A+B only (preview diff, no apply)
POST /api/resume-tailor/tailor-and-apply — Full A→B→C→D pipeline
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.services.resume_tailor_agent import ResumeTailorAgent

router = APIRouter(prefix="/api/resume-tailor", tags=["resume-tailor"])


class TailorRequest(BaseModel):
    job_url: str
    application_id: Optional[int] = None
    auto_submit: bool = False


@router.post("/analyse")
async def analyse_job(req: TailorRequest, db: Session = Depends(get_db)):
    """
    Phase A + B only: Scrape job URL, analyse requirements, tailor CV text.
    Returns the tailored CV diff for user review — does NOT apply.
    """
    try:
        agent = ResumeTailorAgent(db)
        return await agent.analyse_only(req.job_url)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Resume Tailor analysis failed: {str(e)}")


@router.post("/tailor-and-apply")
async def tailor_and_apply(req: TailorRequest, db: Session = Depends(get_db)):
    """
    Full pipeline: Analyse → Tailor CV → Save PDF → Apply with tailored CV.
    """
    try:
        agent = ResumeTailorAgent(db)
        return await agent.tailor_and_apply(
            job_url=req.job_url,
            application_id=req.application_id,
            auto_submit=req.auto_submit,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Resume Tailor pipeline failed: {str(e)}")

