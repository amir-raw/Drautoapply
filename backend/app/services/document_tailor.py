"""
Document Tailor Service
=======================
Generates per-job-application tailored documents using the local LLM:
  - Tailored cover letter (job-specific language, skills, tone)
  - 3-sentence professional summary for application "About Me" fields
  - ATS-optimised keyword list

All output is saved to uploads/tailored/<application_id>/ as text files.
The matcher.py will prefer these over generic documents when available.
"""

import os
from pathlib import Path
from typing import Dict, Any, Optional
from backend.app.services.llm_client import LLMClient
from backend.app.config import UPLOAD_DIR


TAILORED_DIR = UPLOAD_DIR / "tailored"
TAILORED_DIR.mkdir(parents=True, exist_ok=True)


class DocumentTailor:
    def __init__(self, llm_client: Optional[LLMClient] = None):
        self.llm = llm_client or LLMClient()

    def generate_tailored_cover_letter(
        self,
        job_analysis: Dict[str, Any],
        profile: Dict[str, str],
        cv_text: str,
        application_id: int
    ) -> Optional[str]:
        """
        Generate a tailored cover letter and save to disk.
        Returns the file path on success, None on failure.
        """
        prompt = f"""
System: You are a professional career coach writing a tailored job application cover letter.

Job Details:
- Position: {job_analysis.get('job_title', 'Target Role')}
- Company: {job_analysis.get('company', 'Target Company')}
- Required Skills: {', '.join(job_analysis.get('required_skills', [])[:8])}
- Tone: {job_analysis.get('tone', 'formal')}
- Job Summary: {job_analysis.get('summary', '')}

Candidate:
- Name: {profile.get('full_name', 'Candidate')}
- Degree: {profile.get('highest_degree', '')}
- University: {profile.get('university', '')}
- Current Role: {profile.get('current_role', '')}
- Years Experience: {profile.get('years_experience', '')}

Candidate CV Excerpt (first 800 chars):
{cv_text[:800] if cv_text else "Not provided."}

Write a compelling, professional cover letter (3–4 paragraphs, ~300 words).
Match the company's tone. Naturally embed the required skills from the job description.
Do NOT include any placeholder text like [Your Name] or [Date].
Respond with JSON: {{ "cover_letter": "<full letter text>" }}
"""
        schema = {
            "type": "object",
            "properties": {"cover_letter": {"type": "string"}},
            "required": ["cover_letter"]
        }
        result = self.llm.generate_json(prompt, schema=schema)
        if isinstance(result, dict) and result.get("cover_letter"):
            return self._save_text(application_id, "cover_letter.txt", result["cover_letter"])
        return None

    def generate_professional_summary(
        self,
        job_analysis: Dict[str, Any],
        profile: Dict[str, str],
        cv_text: str
    ) -> str:
        """
        Generate a 3-sentence tailored professional summary for form text fields.
        Returns the summary string directly (not saved to disk).
        """
        prompt = f"""
Write a 3-sentence professional summary for a job application.

Role: {job_analysis.get('job_title', 'Target Role')}
Company: {job_analysis.get('company', '')}
Key required skills: {', '.join(job_analysis.get('required_skills', [])[:5])}
Candidate experience: {profile.get('years_experience', 'several')} years, {profile.get('current_role', '')}
Candidate degree: {profile.get('highest_degree', '')} from {profile.get('university', '')}

Keep it under 100 words. Professional and direct. No filler phrases.
Respond with JSON: {{ "summary": "<3-sentence summary>" }}
"""
        schema = {
            "type": "object",
            "properties": {"summary": {"type": "string"}},
            "required": ["summary"]
        }
        result = self.llm.generate_json(prompt, schema=schema)
        if isinstance(result, dict) and result.get("summary"):
            return result["summary"]
        return (
            f"{profile.get('full_name', 'The candidate')} brings {profile.get('years_experience', 'several')} years "
            f"of experience in {profile.get('major', 'the field')}, holding a {profile.get('highest_degree', 'degree')} "
            f"from {profile.get('university', 'a leading institution')}."
        )

    def _save_text(self, application_id: int, filename: str, content: str) -> str:
        """Save text content to the tailored directory and return the path."""
        app_dir = TAILORED_DIR / str(application_id)
        app_dir.mkdir(parents=True, exist_ok=True)
        file_path = app_dir / filename
        file_path.write_text(content, encoding="utf-8")
        return str(file_path)

    def get_tailored_cover_letter_path(self, application_id: int) -> Optional[str]:
        """Return path to tailored cover letter if it exists."""
        path = TAILORED_DIR / str(application_id) / "cover_letter.txt"
        return str(path) if path.exists() else None
