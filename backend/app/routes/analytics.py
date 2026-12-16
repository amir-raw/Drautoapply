"""
Analytics API
=============
Provides aggregated metrics about automation performance.
Used by the frontend analytics dashboard.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from backend.app.database import get_db
from backend.app.models import Application, AutomationLog, UnmappedField
from backend.app.services.learning_engine import LearningEngine

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/summary")
def get_analytics_summary(db: Session = Depends(get_db)):
    """Return high-level performance metrics."""
    total_apps = db.query(Application).count()
    applied = db.query(Application).filter(Application.status == "applied").count()
    interviewing = db.query(Application).filter(Application.status == "interviewing").count()
    rejected = db.query(Application).filter(Application.status == "rejected").count()
    accepted = db.query(Application).filter(Application.status == "accepted").count()

    # Fill success rate: completed vs warning logs
    total_fills = db.query(AutomationLog).filter(
        AutomationLog.step_name.in_(["Fill Text Field", "Fill Dropdown", "Toggle Checkbox",
                                      "Select Radio", "Fill Combobox", "Upload File",
                                      "Field Recovery"])
    ).count()
    fill_warnings = db.query(AutomationLog).filter(
        AutomationLog.step_name.in_(["Fill Warning", "Manual Required"])
    ).count()

    fill_success_rate = round(
        (total_fills / (total_fills + fill_warnings) * 100) if (total_fills + fill_warnings) > 0 else 0, 1
    )

    # Average fit score
    avg_fit = db.query(func.avg(Application.fit_score)).filter(
        Application.fit_score != None
    ).scalar()

    # Most common portals
    portal_counts = db.query(
        Application.source_platform,
        func.count(Application.id).label("count")
    ).group_by(Application.source_platform).order_by(func.count(Application.id).desc()).limit(5).all()

    # Recovery level distribution
    recovery_dist = db.query(
        AutomationLog.recovery_level_used,
        func.count(AutomationLog.id).label("count")
    ).filter(
        AutomationLog.recovery_level_used != None
    ).group_by(AutomationLog.recovery_level_used).all()

    # Most failed field labels (for self-learning)
    top_unmapped = db.query(UnmappedField).filter(
        UnmappedField.approved == False
    ).order_by(UnmappedField.created_at.desc()).limit(10).all()

    applied_denominator = applied + interviewing + accepted
    return {
        "totals": {
            "applications": total_apps,
            "applied": applied,
            "interviewing": interviewing,
            "rejected": rejected,
            "accepted": accepted,
        },
        "rates": {
            "fill_success_rate_pct": fill_success_rate,
            "interview_rate_pct": round((interviewing / applied_denominator * 100) if applied_denominator > 0 else 0, 1),
            "avg_fit_score": round(float(avg_fit), 1) if avg_fit is not None else None,
        },
        "portals": [{"platform": r[0] or "manual", "count": r[1]} for r in portal_counts],
        "recovery_distribution": [{"level": r[0], "count": r[1]} for r in recovery_dist],
        "top_unmapped_fields": [
            {"id": f.id, "label": f.label_text, "suggested_key": f.suggested_key}
            for f in top_unmapped
        ]
    }


@router.get("/field-miss-report")
def get_field_miss_report(db: Session = Depends(get_db)):
    """Return all unmapped fields with LLM-suggested keys for user review."""
    engine = LearningEngine(db)
    pending = engine.get_pending_suggestions()
    return {"pending_suggestions": pending, "total": len(pending)}


@router.post("/approve-suggestion/{unmapped_id}")
def approve_field_suggestion(
    unmapped_id: int,
    profile_key: str,
    profile_value: str,
    category: str = "custom",
    db: Session = Depends(get_db)
):
    """Approve a learning engine suggestion and add it to the profile."""
    engine = LearningEngine(db)
    success = engine.approve_suggestion(unmapped_id, profile_key, profile_value, category)
    if not success:
        raise HTTPException(status_code=404, detail="Unmapped field not found")
    return {"message": f"Approved. Profile key '{profile_key}' added."}


@router.post("/generate-learning-suggestions")
def generate_suggestions(db: Session = Depends(get_db)):
    """Trigger LLM to generate mapping suggestions for all unmapped fields."""
    engine = LearningEngine(db)
    suggestions = engine.generate_suggestions()
    return {"generated": len(suggestions), "suggestions": suggestions}
