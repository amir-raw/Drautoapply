from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.schemas import AutomationTriggerRequest, AutomationStatusResponse
from backend.app.services.playwright_engine import PlaywrightAutomationEngine
from backend.app.services.agent_loop import AgentLoop, request_cancel

router = APIRouter(prefix="/api/automation", tags=["automation"])


@router.post("/cancel")
async def cancel_automation():
    """
    Immediately signals the running agent to stop at the next checkpoint.
    The agent will close the active browser tab and return a 'cancelled' status.
    """
    request_cancel()
    return {"status": "cancelled", "message": "Stop signal sent to running agent."}



@router.post("/trigger", response_model=AutomationStatusResponse)
async def trigger_automation(
    req: AutomationTriggerRequest,
    db: Session = Depends(get_db)
):
    """
    Legacy single-pass auto-fill endpoint.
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


@router.post("/run-agent", response_model=AutomationStatusResponse)
async def run_agent(
    req: AutomationTriggerRequest,
    db: Session = Depends(get_db)
):
    """
    🤖 Full 5-phase autonomous agent endpoint.
    Phase 1: Understand (LLM parses job description)
    Phase 2: Plan (portal strategy + document tailoring)
    Phase 3: Execute (multi-step form fill with recovery engine)
    Phase 4: Verify (error detection + re-fill)
    Phase 5: Report (persist outcome, record unmapped fields for learning)
    """
    agent = AgentLoop(db)
    result = await agent.run(
        portal_url=req.portal_url,
        application_id=req.application_id,
        auto_submit=req.auto_submit
    )
    return result
