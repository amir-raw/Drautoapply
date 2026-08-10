from typing import List, Dict
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.models import FieldMapping
from backend.app.schemas import FieldMappingResponse, UserProfileUpdate

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("/", response_model=List[FieldMappingResponse])
def get_profile_fields(db: Session = Depends(get_db)):
    return db.query(FieldMapping).all()


@router.get("/dictionary")
def get_profile_dictionary(db: Session = Depends(get_db)) -> Dict[str, str]:
    mappings = db.query(FieldMapping).all()
    return {m.field_key: m.field_value for m in mappings}


@router.put("/batch")
def update_profile_batch(
    payload: UserProfileUpdate,
    db: Session = Depends(get_db)
):
    for item in payload.mappings:
        existing = db.query(FieldMapping).filter(FieldMapping.field_key == item.field_key).first()
        if existing:
            existing.field_category = item.field_category
            existing.field_value = item.field_value
        else:
            new_map = FieldMapping(
                field_category=item.field_category,
                field_key=item.field_key,
                field_value=item.field_value
            )
            db.add(new_map)

    db.commit()
    return {"message": "Profile updated successfully"}


@router.post("/seed")
def seed_default_profile(db: Session = Depends(get_db)):
    """Seed initial sample profile for standard auto-fill fields."""
    defaults = [
        ("personal", "first_name", "Alex"),
        ("personal", "last_name", "Morgan"),
        ("personal", "full_name", "Dr. Alex Morgan"),
        ("personal", "email", "alex.morgan@university.edu"),
        ("personal", "phone", "+1 (555) 234-5678"),
        ("personal", "linkedin", "https://linkedin.com/in/alexmorgan-phd"),
        ("personal", "github", "https://github.com/alexmorgan-research"),
        ("personal", "website", "https://alexmorgan.academic.site"),
        ("personal", "address", "100 University Ave, Cambridge, MA 02138"),
        ("education", "highest_degree", "Ph.D. in Computer Science"),
        ("education", "university", "Massachusetts Institute of Technology"),
        ("education", "major", "Computer Science & Artificial Intelligence"),
        ("experience", "current_role", "Postdoctoral Research Fellow"),
        ("experience", "years_experience", "5"),
        ("experience", "salary_expectation", "$140,000 - $180,000 USD"),
        ("experience", "start_date", "Immediately / 2 weeks notice"),
        ("experience", "relocation", "Yes, willing to relocate"),
        ("eeo", "eeo_gender", "Decline to Self-Identify"),
        ("eeo", "eeo_ethnicity", "Decline to Self-Identify"),
        ("eeo", "eeo_veteran", "I am not a protected veteran"),
        ("eeo", "eeo_disability", "No, I do not have a disability"),
        ("custom", "work_authorization", "Authorized to work in the United States without sponsorship")
    ]

    for cat, key, val in defaults:
        existing = db.query(FieldMapping).filter(FieldMapping.field_key == key).first()
        if not existing:
            db.add(FieldMapping(field_category=cat, field_key=key, field_value=val))

    db.commit()
    return {"message": "Default profile seeded successfully"}
