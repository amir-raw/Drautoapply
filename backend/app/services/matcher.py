import re
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.models import FieldMapping, Document
from backend.app.services.llm_client import LLMClient


class FormMatcher:
    def __init__(self, db: Session, llm_client: Optional[LLMClient] = None):
        self.db = db
        self.llm = llm_client or LLMClient()

    def get_user_profile_dict(self) -> Dict[str, str]:
        """Fetch all key-value field mappings from SQLite."""
        mappings = self.db.query(FieldMapping).all()
        profile = {}
        for m in mappings:
            profile[m.field_key.lower()] = m.field_value
        return profile

    def get_documents_dict(self) -> Dict[str, Document]:
        """Fetch all documents from SQLite indexed by document type."""
        docs = self.db.query(Document).all()
        return {doc.type.lower(): doc for doc in docs}

    def match_fields(
        self,
        form_fields: List[Dict[str, Any]],
        job_info: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Map a list of detected form input fields to user profile values,
        extracted document text, or local LLM generated responses.
        """
        profile = self.get_user_profile_dict()
        documents = self.get_documents_dict()
        results = []

        for field in form_fields:
            field_id = field.get("id", "")
            field_name = field.get("name", "")
            field_label = field.get("label", "").strip()
            field_type = field.get("type", "text").lower()
            placeholder = field.get("placeholder", "").strip()

            search_target = f"{field_id} {field_name} {field_label} {placeholder}".lower()

            matched_value = None
            match_source = "heuristic"

            # 1. File Upload Fields Matching
            if field_type == "file":
                if any(k in search_target for k in ["cv", "resume"]):
                    matched_value = documents.get("cv").file_path if "cv" in documents else None
                elif "cover" in search_target or "letter" in search_target:
                    matched_value = documents.get("cover_letter").file_path if "cover_letter" in documents else None
                elif "research" in search_target:
                    matched_value = documents.get("research_statement").file_path if "research_statement" in documents else None
                elif "teaching" in search_target:
                    matched_value = documents.get("teaching_statement").file_path if "teaching_statement" in documents else None
                elif "portfolio" in search_target:
                    matched_value = documents.get("portfolio").file_path if "portfolio" in documents else None

                results.append({
                    **field,
                    "matched_value": matched_value,
                    "match_type": "file_upload",
                    "source": "document_library"
                })
                continue

            # 2. Textarea Inline Document Fallback (e.g. Teaching/Research statement requested in a text area)
            if field_type == "textarea":
                if "teaching" in search_target and "teaching_statement" in documents:
                    matched_value = documents["teaching_statement"].extracted_text
                    match_source = "teaching_statement_text"
                elif "research" in search_target and "research_statement" in documents:
                    matched_value = documents["research_statement"].extracted_text
                    match_source = "research_statement_text"
                elif "cover" in search_target and "cover_letter" in documents:
                    matched_value = documents["cover_letter"].extracted_text
                    match_source = "cover_letter_text"

                if matched_value:
                    results.append({
                        **field,
                        "matched_value": matched_value,
                        "match_type": "textarea",
                        "source": match_source
                    })
                    continue

            # 3. Direct Key-Value Profile Matching
            matched_value = self._find_profile_match(search_target, profile)
            if matched_value:
                results.append({
                    **field,
                    "matched_value": matched_value,
                    "match_type": field_type,
                    "source": "profile"
                })
                continue

            # 4. Open-ended question response generation via Local LLM
            if field_type in ["textarea", "text"] and len(field_label) > 15:
                generated = self._generate_answer_with_llm(
                    question=field_label or placeholder,
                    profile=profile,
                    cv_text=documents.get("cv").extracted_text if "cv" in documents else "",
                    job_info=job_info
                )
                if generated:
                    results.append({
                        **field,
                        "matched_value": generated,
                        "match_type": field_type,
                        "source": "local_llm"
                    })
                    continue

            # Default fallback if unmapped
            results.append({
                **field,
                "matched_value": None,
                "match_type": field_type,
                "source": "unmapped"
            })

        return results

    def _find_profile_match(self, text: str, profile: Dict[str, str]) -> Optional[str]:
        """Match common input field names to stored profile keys."""
        field_rules = {
            "first_name": ["first name", "given name", "firstname", "fname"],
            "last_name": ["last name", "family name", "surname", "lastname", "lname"],
            "full_name": ["full name", "your name", "candidate name"],
            "email": ["email", "e-mail", "email address"],
            "phone": ["phone", "telephone", "mobile", "contact number"],
            "linkedin": ["linkedin", "linkedin url", "linkedin profile"],
            "github": ["github", "github url", "github profile"],
            "website": ["website", "personal website", "portfolio url"],
            "address": ["address", "street address", "city", "location", "zip"],
            "highest_degree": ["highest degree", "degree", "education level", "qualification"],
            "university": ["university", "school", "college", "institution"],
            "major": ["major", "field of study", "discipline", "department"],
            "salary_expectation": ["desired salary", "expected salary", "salary expectation", "compensation"],
            "start_date": ["start date", "available date", "notice period", "when can you start"],
            "relocation": ["willing to relocate", "relocate", "relocation"],
            "eeo_gender": ["gender", "sex"],
            "eeo_ethnicity": ["race", "ethnicity", "hispanic"],
            "eeo_veteran": ["veteran", "military"],
            "eeo_disability": ["disability", "handicap"],
            "work_authorization": ["work authorization", "authorized to work", "visa sponsorship", "require sponsorship"]
        }

        for p_key, keywords in field_rules.items():
            if any(kw in text for kw in keywords):
                if p_key in profile:
                    return profile[p_key]

        return None

    def _generate_answer_with_llm(
        self,
        question: str,
        profile: Dict[str, str],
        cv_text: str,
        job_info: Optional[Dict[str, Any]]
    ) -> str:
        """Use local LLM with strict JSON schema to answer custom application questions."""
        prompt = f"""
System: You are AutoApply AI, a helpful local assistant. Answer the job application question concisely and professionally using the candidate's background.

Candidate Profile:
{profile}

Candidate Resume / Qualifications:
{cv_text[:1000] if cv_text else "Not provided."}

Job Title/Company: {job_info.get('job_title', 'Target Role') if job_info else 'Target Role'}

Question: "{question}"

Respond strictly with a JSON object with a single key "answer" containing your response.
"""
        schema = {
            "type": "object",
            "properties": {
                "answer": {"type": "string"}
            },
            "required": ["answer"]
        }

        res = self.llm.generate_json(prompt, schema=schema)
        if isinstance(res, dict) and "answer" in res and res["answer"]:
            return res["answer"]
        return "Experienced candidate with strong background aligned with the position."
