"""
Job Analyzer Service
====================
Uses the local LLM to parse a job description page and extract structured
metadata needed for intelligent form filling and document tailoring.

Extracts:
- Job title, company, location, salary range
- Required skills, preferred skills
- Required degree / experience level
- Application tone (formal/casual)
- Any unusual custom questions detected on the page
- Fit signal keywords for later scoring
"""

from typing import Dict, Any, Optional
from backend.app.services.llm_client import LLMClient


class JobAnalyzer:
    def __init__(self, llm_client: Optional[LLMClient] = None):
        self.llm = llm_client or LLMClient()

    def analyze(self, page_text: str, page_title: str = "") -> Dict[str, Any]:
        """
        Parse job description text and return structured job metadata.

        Args:
            page_text: Raw text content of the job posting page.
            page_title: Page <title> for context.

        Returns:
            dict with structured job metadata.
        """
        if not page_text or len(page_text.strip()) < 50:
            return self._empty_analysis(page_title)

        # Truncate to avoid overloading the LLM context
        truncated = page_text[:4000]

        prompt = f"""
System: You are a job analysis assistant. Extract structured information from the job description below.

Job Page Title: {page_title}

Job Description (truncated):
{truncated}

Respond ONLY with a JSON object matching the schema provided. Be concise and accurate.
"""
        schema = {
            "type": "object",
            "properties": {
                "job_title": {"type": "string"},
                "company": {"type": "string"},
                "location": {"type": "string"},
                "salary_range": {"type": "string"},
                "employment_type": {"type": "string"},
                "required_experience_years": {"type": "string"},
                "required_degree": {"type": "string"},
                "required_skills": {"type": "array", "items": {"type": "string"}},
                "preferred_skills": {"type": "array", "items": {"type": "string"}},
                "tone": {"type": "string", "enum": ["formal", "casual", "startup", "academic"]},
                "is_remote": {"type": "boolean"},
                "application_questions": {"type": "array", "items": {"type": "string"}},
                "keywords": {"type": "array", "items": {"type": "string"}},
                "summary": {"type": "string"}
            },
            "required": ["job_title", "required_skills", "tone", "keywords", "summary"]
        }

        result = self.llm.generate_json(prompt, schema=schema)
        if isinstance(result, dict) and "job_title" in result:
            return result

        return self._empty_analysis(page_title)

    def _empty_analysis(self, page_title: str) -> Dict[str, Any]:
        return {
            "job_title": page_title or "Unknown Position",
            "company": "",
            "location": "",
            "salary_range": "",
            "employment_type": "",
            "required_experience_years": "",
            "required_degree": "",
            "required_skills": [],
            "preferred_skills": [],
            "tone": "formal",
            "is_remote": False,
            "application_questions": [],
            "keywords": [],
            "summary": "Job description could not be parsed."
        }

    def generate_field_fill_plan(
        self,
        job_analysis: Dict[str, Any],
        profile: Dict[str, str],
        detected_fields: list
    ) -> Dict[str, Any]:
        """
        Generate a fill strategy plan for each detected field based on job context.

        Returns a dict mapping selector -> {strategy, suggested_value, confidence}
        """
        field_summaries = [
            f"- Label: '{f.get('label', '')}', Type: {f.get('type', 'text')}, Selector: {f.get('selector', '')}"
            for f in detected_fields[:30]  # cap at 30 fields to avoid token overflow
        ]

        prompt = f"""
System: You are a job application assistant. Given the job details and candidate profile, 
suggest the best value for each detected form field.

Job: {job_analysis.get('job_title', 'N/A')} at {job_analysis.get('company', 'N/A')}
Required Skills: {', '.join(job_analysis.get('required_skills', [])[:10])}
Tone: {job_analysis.get('tone', 'formal')}

Candidate Profile Summary:
Name: {profile.get('full_name', profile.get('first_name', '') + ' ' + profile.get('last_name', ''))}
Degree: {profile.get('highest_degree', 'N/A')}
University: {profile.get('university', 'N/A')}
Experience: {profile.get('years_experience', 'N/A')} years
Current Role: {profile.get('current_role', 'N/A')}

Detected Form Fields:
{chr(10).join(field_summaries)}

Respond with a JSON object: a "plan" array where each item has: 
"selector" (string), "suggested_value" (string), "confidence" (number 0-1), "strategy" (string: "profile"|"generate"|"skip").
"""
        schema = {
            "type": "object",
            "properties": {
                "plan": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "selector": {"type": "string"},
                            "suggested_value": {"type": "string"},
                            "confidence": {"type": "number"},
                            "strategy": {"type": "string"}
                        },
                        "required": ["selector", "suggested_value", "strategy"]
                    }
                }
            },
            "required": ["plan"]
        }

        result = self.llm.generate_json(prompt, schema=schema)
        if isinstance(result, dict) and "plan" in result:
            return {item["selector"]: item for item in result["plan"] if "selector" in item}
        return {}
