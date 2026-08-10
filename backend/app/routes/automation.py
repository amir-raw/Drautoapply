from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.schemas import AutomationTriggerRequest, AutomationStatusResponse
from backend.app.services.playwright_engine import PlaywrightAutomationEngine

router = APIRouter(prefix="/api/automation", tags=["automation"])


@router.post("/trigger", response_model=AutomationStatusResponse)
async def trigger_automation(
    req: AutomationTriggerRequest,
    db: Session = Depends(get_db)
):
    """
    Trigger Playwright browser auto-fill engine for a given Job URL.
    Scans page, matches fields with local LLM & profile, performs auto-fill,
    and pauses before final submission for human review safeguard.
    """
    engine = PlaywrightAutomationEngine(db)
    result = await engine.execute_autofill(
        portal_url=req.portal_url,
        application_id=req.application_id,
        auto_submit=req.auto_submit
    )
    return result
