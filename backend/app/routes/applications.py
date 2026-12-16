from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from backend.app.database import get_db
from backend.app.models import Application
from backend.app.schemas import ApplicationCreate, ApplicationUpdate, ApplicationResponse

router = APIRouter(prefix="/api/applications", tags=["applications"])


@router.get("/", response_model=List[ApplicationResponse])
def list_applications(
    job_type: Optional[str] = Query(None, pattern="^(academic|industry)$"),
    status: Optional[str] = Query(None, pattern="^(saved|applied|interviewing|rejected|accepted)$"),
    db: Session = Depends(get_db)
):
    query = db.query(Application)
    if job_type:
        query = query.filter(Application.job_type == job_type)
    if status:
        query = query.filter(Application.status == status)
    return query.order_by(Application.updated_at.desc()).all()


@router.post("/", response_model=ApplicationResponse)
def create_application(
    app_in: ApplicationCreate,
    db: Session = Depends(get_db)
):
    app = Application(**app_in.model_dump())
    if app.status == "applied" and not app.applied_date:
        app.applied_date = datetime.utcnow()
    db.add(app)
    db.commit()
    db.refresh(app)
    return app


@router.get("/metrics")
def get_metrics(db: Session = Depends(get_db)):
    total = db.query(func.count(Application.id)).scalar() or 0
    academic_count = db.query(func.count(Application.id)).filter(Application.job_type == "academic").scalar() or 0
    industry_count = db.query(func.count(Application.id)).filter(Application.job_type == "industry").scalar() or 0

    status_counts = {}
    for st in ["saved", "applied", "interviewing", "rejected", "accepted"]:
        c = db.query(func.count(Application.id)).filter(Application.status == st).scalar() or 0
        status_counts[st] = c

    interview_rate = 0.0
    if status_counts["applied"] + status_counts["interviewing"] + status_counts["accepted"] > 0:
        applied_total = status_counts["applied"] + status_counts["interviewing"] + status_counts["accepted"]
        interview_rate = round((status_counts["interviewing"] / applied_total) * 100, 1)

    return {
        "total_applications": total,
        "academic_applications": academic_count,
        "industry_applications": industry_count,
        "by_status": status_counts,
        "interview_rate_percent": interview_rate
    }


@router.get("/{app_id}", response_model=ApplicationResponse)
def get_application(app_id: int, db: Session = Depends(get_db)):
    app = db.query(Application).filter(Application.id == app_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    return app


@router.put("/{app_id}", response_model=ApplicationResponse)
def update_application(
    app_id: int,
    app_update: ApplicationUpdate,
    db: Session = Depends(get_db)
):
    app = db.query(Application).filter(Application.id == app_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    update_data = app_update.model_dump(exclude_unset=True)
    if update_data.get("status") == "applied" and not app.applied_date:
        update_data["applied_date"] = datetime.utcnow()

    for key, value in update_data.items():
        setattr(app, key, value)

    db.commit()
    db.refresh(app)
    return app


@router.delete("/{app_id}")
def delete_application(app_id: int, db: Session = Depends(get_db)):
    app = db.query(Application).filter(Application.id == app_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    db.delete(app)
    db.commit()
    return {"message": "Application deleted successfully"}
