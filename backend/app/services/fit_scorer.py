"""
Fit Scorer Service
==================
Scores a crawled job against the user's profile using the local LLM.
Score range: 0–100.
Jobs scoring >= 70 are recommended for auto-apply queuing.
"""

import hashlib
from typing import Dict, Any, Optional
from backend.app.services.llm_client import LLMClient


FIT_THRESHOLD = 70


class FitScorer:
    def __init__(self, llm_client: Optional[LLMClient] = None):
        self.llm = llm_client or LLMClient()

    def score_job(
        self,
        job: Dict[str, Any],
        profile: Dict[str, str],
        cv_text: str = ""
    ) -> int:
        """
        Score a job listing against the candidate's profile.
        Returns integer 0-100.
        """
        prompt = f"""
You are an expert career advisor. Rate how well the candidate fits this job posting.

Job:
- Title: {job.get('title', 'N/A')}
- Company: {job.get('company', 'N/A')}
- Description snippet: {job.get('description', '')[:500]}
- Required Skills (if known): {', '.join(job.get('required_skills', []))}

Candidate:
- Current Role: {profile.get('current_role', 'N/A')}
- Degree: {profile.get('highest_degree', 'N/A')}
- University: {profile.get('university', 'N/A')}
- Years Experience: {profile.get('years_experience', 'N/A')}
- Major: {profile.get('major', 'N/A')}
- CV Excerpt: {cv_text[:400] if cv_text else 'Not provided.'}

Rate the fit from 0-100. Consider: skill match, experience level, degree, location (if specified).
Respond with JSON: {{ "score": <integer 0-100>, "reason": "<1 sentence>" }}
"""
        schema = {
            "type": "object",
            "properties": {
                "score": {"type": "integer"},
                "reason": {"type": "string"}
            },
            "required": ["score"]
        }
        result = self.llm.generate_json(prompt, schema=schema)
        if isinstance(result, dict) and "score" in result:
            try:
                score = int(result["score"])
                return max(0, min(100, score))
            except (TypeError, ValueError):
                pass

        # Fallback: heuristic keyword overlap
        return self._heuristic_score(job, profile)

    def _heuristic_score(self, job: Dict[str, Any], profile: Dict[str, str]) -> int:
        """Simple keyword overlap scoring when LLM is offline."""
        title = (job.get("title", "") + " " + job.get("description", "")).lower()
        keywords = [
            profile.get("major", ""),
            profile.get("highest_degree", ""),
            profile.get("current_role", ""),
        ]
        hits = sum(1 for kw in keywords if kw and kw.lower() in title)
        return min(90, 40 + hits * 15)  # Base 40, +15 per keyword hit

    def is_recommended(self, score: int) -> bool:
        return score >= FIT_THRESHOLD

    @staticmethod
    def compute_url_hash(title: str, company: str) -> str:
        """Deduplicate jobs by normalised title+company hash."""
        normalised = f"{title.lower().strip()}|{company.lower().strip()}"
        return hashlib.md5(normalised.encode()).hexdigest()
