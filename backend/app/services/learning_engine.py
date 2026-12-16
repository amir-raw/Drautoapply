"""
Learning Engine Service
========================
Reviews unmapped form fields collected across runs and uses the local LLM
to suggest new profile key mappings. Users approve/reject suggestions in the UI.

Workflow:
1. After each automation run, unmapped fields (source="unmapped", label non-empty)
   are persisted to the `unmapped_fields` table.
2. This service clusters similar labels and generates mapping suggestions.
3. Approved suggestions are injected as new FieldMapping records.
4. The matcher.py `_find_profile_match` benefits automatically on the next run.
"""

from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.models import UnmappedField, FieldMapping
from backend.app.services.llm_client import LLMClient


class LearningEngine:
    def __init__(self, db: Session, llm_client: Optional[LLMClient] = None):
        self.db = db
        self.llm = llm_client or LLMClient()

    def record_unmapped_field(self, label: str, form_url: str, field_type: str) -> None:
        """Persist an unmapped field label for later review."""
        if not label or len(label.strip()) < 3:
            return
        # Avoid duplicates: check by normalised label
        norm = label.strip().lower()
        existing = self.db.query(UnmappedField).filter(
            UnmappedField.label_text == norm
        ).first()
        if not existing:
            self.db.add(UnmappedField(
                label_text=norm,
                form_url=form_url,
                field_type=field_type,
                suggested_key=None,
                approved=False
            ))
            self.db.commit()

    def generate_suggestions(self) -> List[Dict[str, Any]]:
        """
        Use the LLM to suggest profile key mappings for all unapproved unmapped fields.
        Returns list of {id, label_text, suggested_key, suggested_value_hint}.
        """
        unapproved = self.db.query(UnmappedField).filter(
            UnmappedField.approved == False,
            UnmappedField.suggested_key == None
        ).all()

        if not unapproved:
            return []

        labels = [f.label_text for f in unapproved]
        known_keys = [
            "first_name", "last_name", "full_name", "email", "phone",
            "linkedin", "github", "website", "address", "highest_degree",
            "university", "major", "salary_expectation", "start_date",
            "relocation", "eeo_gender", "eeo_ethnicity", "eeo_veteran",
            "eeo_disability", "work_authorization", "current_role",
            "years_experience"
        ]

        prompt = f"""
You are a form field analyser. Map each form field label to the most appropriate profile key.
If no existing key matches, suggest a new snake_case key name.

Existing profile keys: {', '.join(known_keys)}

Field labels to map:
{chr(10).join(f'- "{lbl}"' for lbl in labels[:20])}

Respond with JSON: {{ "mappings": [ {{"label": "...", "key": "...", "confidence": 0.0}} ] }}
Only include labels you can map with confidence > 0.5.
"""
        schema = {
            "type": "object",
            "properties": {
                "mappings": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {"type": "string"},
                            "key": {"type": "string"},
                            "confidence": {"type": "number"}
                        },
                        "required": ["label", "key"]
                    }
                }
            },
            "required": ["mappings"]
        }

        result = self.llm.generate_json(prompt, schema=schema)
        suggestions = []

        if isinstance(result, dict) and "mappings" in result:
            for mapping in result["mappings"]:
                label = mapping.get("label", "").lower()
                key = mapping.get("key", "")
                confidence = float(mapping.get("confidence", 0))
                if key and confidence > 0.5:
                    # Update DB record
                    record = self.db.query(UnmappedField).filter(
                        UnmappedField.label_text == label
                    ).first()
                    if record:
                        record.suggested_key = key
                        suggestions.append({
                            "id": record.id,
                            "label_text": label,
                            "suggested_key": key,
                            "confidence": confidence
                        })
            self.db.commit()

        return suggestions

    def approve_suggestion(self, unmapped_id: int, profile_key: str, profile_value: str, category: str = "custom") -> bool:
        """Approve a suggestion and create a new FieldMapping from it."""
        record = self.db.query(UnmappedField).filter(UnmappedField.id == unmapped_id).first()
        if not record:
            return False

        # Upsert the FieldMapping
        existing = self.db.query(FieldMapping).filter(FieldMapping.field_key == profile_key).first()
        if existing:
            existing.field_value = profile_value
        else:
            self.db.add(FieldMapping(
                field_category=category,
                field_key=profile_key,
                field_value=profile_value
            ))

        record.approved = True
        record.suggested_key = profile_key
        self.db.commit()
        return True

    def get_pending_suggestions(self) -> List[Dict[str, Any]]:
        """Return all unmapped fields that have a suggested key but haven't been approved."""
        pending = self.db.query(UnmappedField).filter(
            UnmappedField.suggested_key != None,
            UnmappedField.approved == False
        ).all()
        return [
            {
                "id": r.id,
                "label_text": r.label_text,
                "suggested_key": r.suggested_key,
                "form_url": r.form_url,
                "field_type": r.field_type
            }
            for r in pending
        ]
