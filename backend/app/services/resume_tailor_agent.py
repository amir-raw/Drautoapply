"""
Resume Tailor Agent
===================
Specialist agent that:

  Phase A — Analyse : Scrapes job page → LLM extracts requirements, skills, keywords
  Phase B — Tailor  : LLM rewrites CV sections to maximise ATS fit for this specific job
                       (rephrase + reorder existing content AND add plausible missing skills)
  Phase C — Persist : Saves tailored CV as both plain text and a formatted PDF
  Phase D — Apply   : (Optional) Hands tailored CV to AgentLoop for automated submission

All modifications are per-job — the master CV is NEVER altered.
"""

import asyncio
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

from sqlalchemy.orm import Session
from playwright.async_api import async_playwright

from backend.app.config import HEADED_BROWSER, UPLOAD_DIR
from backend.app.models import Application, Document, AutomationLog
from backend.app.services.job_analyzer import JobAnalyzer
from backend.app.services.llm_client import LLMClient
from backend.app.services.matcher import FormMatcher

TAILORED_DIR = UPLOAD_DIR / "tailored"
TAILORED_DIR.mkdir(parents=True, exist_ok=True)


# ─────────────────────────────────────────────────────────────────────────────
# PDF Generator (reportlab — installed separately if needed)
# ─────────────────────────────────────────────────────────────────────────────

def _generate_pdf(text: str, output_path: Path) -> bool:
    """Render plain text CV into a clean PDF. Returns True on success."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.lib.enums import TA_LEFT

        doc = SimpleDocTemplate(
            str(output_path),
            pagesize=letter,
            leftMargin=0.9 * inch,
            rightMargin=0.9 * inch,
            topMargin=0.9 * inch,
            bottomMargin=0.9 * inch,
        )
        styles = getSampleStyleSheet()
        body_style = ParagraphStyle(
            "body",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            alignment=TA_LEFT,
        )
        heading_style = ParagraphStyle(
            "heading",
            parent=styles["Heading2"],
            fontSize=12,
            spaceAfter=4,
            spaceBefore=10,
        )

        story = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                story.append(Spacer(1, 6))
                continue
            safe = stripped.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            # Heuristic: ALL-CAPS lines or lines ending with ':' → treat as section heading
            if stripped.isupper() or (stripped.endswith(":") and len(stripped) < 60):
                story.append(Paragraph(safe, heading_style))
            else:
                story.append(Paragraph(safe, body_style))

        doc.build(story)
        return True
    except ImportError:
        return False  # reportlab not installed
    except Exception:
        return False


# ─────────────────────────────────────────────────────────────────────────────
# Resume Tailor Agent
# ─────────────────────────────────────────────────────────────────────────────

class ResumeTailorAgent:
    """
    Specialist agent: analyse job → tailor CV → (optionally) apply.
    """

    def __init__(self, db: Session):
        self.db = db
        self.llm = LLMClient()
        self.analyzer = JobAnalyzer(self.llm)
        self.matcher = FormMatcher(db, self.llm)

    # ─────────────────────────────────── PUBLIC ENTRY POINTS ─────────────────

    async def analyse_only(self, job_url: str) -> Dict[str, Any]:
        """
        Phase A + B only: scrape job, tailor CV text, return diff.
        Does NOT apply. Used for the 'Preview' mode.
        """
        logs = []

        def log(step, status, msg):
            logs.append({"step": step, "status": status, "message": msg})

        log("Start", "in_progress", f"Analysing job at: {job_url}")

        # Phase A — Analyse job page
        job_analysis, page_text = await self._phase_a_analyse(job_url, log)

        # Phase B — Tailor CV (run in thread to avoid blocking async event loop)
        original_cv, tailored_cv, changes = await asyncio.to_thread(
            self._phase_b_tailor, job_analysis, log
        )

        return {
            "status": "preview",
            "job_analysis": job_analysis,
            "original_cv_excerpt": original_cv[:1200] if original_cv else "",
            "tailored_cv_excerpt": tailored_cv[:1200] if tailored_cv else "",
            "tailored_cv_full": tailored_cv,
            "changes": changes,
            "logs": logs,
        }

    async def tailor_and_apply(
        self,
        job_url: str,
        application_id: Optional[int] = None,
        auto_submit: bool = False,
    ) -> Dict[str, Any]:
        """
        Full flow: Phase A → B → C (persist) → D (apply via AgentLoop).
        """
        logs = []

        def log(step, status, msg):
            logs.append({"step": step, "status": status, "message": msg})
            if application_id:
                self.db.add(AutomationLog(
                    application_id=application_id,
                    step_name=step,
                    status=status,
                    log_message=msg,
                ))
                self.db.commit()

        log("Start", "in_progress", f"Resume Tailor Agent starting for: {job_url}")

        # Phase A — Analyse
        job_analysis, _ = await self._phase_a_analyse(job_url, log)

        # Phase B — Tailor (run in thread to avoid blocking async event loop)
        original_cv, tailored_cv, changes = await asyncio.to_thread(
            self._phase_b_tailor, job_analysis, log
        )

        # Phase C — Persist (text + PDF)
        app_id_str = str(application_id or "preview")
        text_path, pdf_path = self._phase_c_persist(tailored_cv, app_id_str, log)

        # Phase D — Apply with tailored CV
        apply_result = None
        if tailored_cv:
            apply_result = await self._phase_d_apply(
                job_url, application_id, auto_submit,
                tailored_cv_path=pdf_path or text_path,
                job_analysis=job_analysis,
                log=log
            )

        return {
            "status": "success" if apply_result else "tailored_only",
            "job_analysis": job_analysis,
            "changes": changes,
            "tailored_cv_text_path": text_path,
            "tailored_cv_pdf_path": pdf_path,
            "tailored_cv_excerpt": tailored_cv[:800] if tailored_cv else "",
            "apply_result": apply_result,
            "logs": logs,
        }

    # ─────────────────────────────────── PHASE A ─────────────────────────────

    async def _phase_a_analyse(self, job_url: str, log) -> tuple:
        """Scrape job page and run LLM analysis. Returns (job_analysis, page_text)."""
        log("Phase A: Analyse", "in_progress", "Scraping job posting page...")

        page_text = ""
        page_title = ""
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=not HEADED_BROWSER)
                context = await browser.new_context()
                page = await context.new_page()
                await page.goto(job_url, timeout=45000, wait_until="domcontentloaded")
                try:
                    await page.wait_for_load_state("networkidle", timeout=12000)
                except Exception:
                    await asyncio.sleep(2)

                # Extract text — pierce Shadow DOM for sites like Mindfort / WaaS
                page_text = await page.evaluate("""() => {
                    function getText(root) {
                        let text = '';
                        if (root.shadowRoot) text += getText(root.shadowRoot);
                        for (const child of (root.children || [])) {
                            text += getText(child);
                        }
                        if (!root.children || root.children.length === 0) {
                            text += (root.textContent || '') + '\\n';
                        }
                        return text;
                    }
                    // Try regular body text first
                    const bodyText = document.body.innerText || '';
                    // Then check for Shadow DOM content
                    const shadowText = getText(document.body);
                    return shadowText.length > bodyText.length ? shadowText : bodyText;
                }""")
                page_title = await page.title()
                await browser.close()

            log("Phase A: Analyse", "in_progress",
                f"Page scraped ({len(page_text)} chars). Running LLM analysis...")

        except Exception as e:
            log("Phase A: Analyse", "in_progress",
                f"Could not scrape page ({e}). Proceeding with empty text.")

        # Run LLM analysis in thread to avoid blocking event loop
        job_analysis = await asyncio.to_thread(self.analyzer.analyze, page_text, page_title)
        log("Phase A: Analyse", "completed",
            f"Job: '{job_analysis.get('job_title')}' at '{job_analysis.get('company', 'Unknown')}' | "
            f"Skills: {', '.join(job_analysis.get('required_skills', [])[:5])}")

        return job_analysis, page_text

    # ─────────────────────────────────── PHASE B ─────────────────────────────

    def _phase_b_tailor(self, job_analysis: Dict, log) -> tuple:
        """
        LLM-rewrites each CV section to maximise ATS fit.
        Returns (original_text, tailored_text, list_of_changes).
        """
        log("Phase B: Tailor", "in_progress", "Reading current CV from database...")

        docs = self.matcher.get_documents_dict()
        cv_doc = docs.get("cv")
        original_cv = cv_doc.extracted_text if cv_doc else ""

        if not original_cv:
            log("Phase B: Tailor", "in_progress",
                "No CV text found. Please upload a CV in the Documents tab first.")
            return "", "", []

        profile = self.matcher.get_user_profile_dict()

        log("Phase B: Tailor", "in_progress",
            f"Tailoring CV for '{job_analysis.get('job_title')}' — using LLM rewrite...")

        prompt = f"""You are an elite career coach and ATS optimization expert.

TASK: Rewrite the candidate's CV to maximise fit for the job below.
      - Rephrase and strengthen existing content with job-relevant language
      - Reorder skills to front-load those matching the job
      - Add ONLY plausible skills the candidate likely has but did not explicitly list
        (based on their experience level, field, and tools mentioned)
      - Never fabricate employers, roles, dates, or degrees
      - Keep the same overall structure (sections in same order)
      - Embed high-value keywords naturally — do NOT keyword-stuff

JOB DETAILS:
  Title: {job_analysis.get('job_title', 'N/A')}
  Company: {job_analysis.get('company', 'N/A')}
  Required Skills: {', '.join(job_analysis.get('required_skills', [])[:12])}
  Preferred Skills: {', '.join(job_analysis.get('preferred_skills', [])[:8])}
  ATS Keywords: {', '.join(job_analysis.get('keywords', [])[:15])}
  Tone: {job_analysis.get('tone', 'formal')}
  Summary: {job_analysis.get('summary', '')[:400]}

CANDIDATE PROFILE:
  Name: {profile.get('full_name', '')}
  Degree: {profile.get('highest_degree', '')} — {profile.get('university', '')}
  Current Role: {profile.get('current_role', '')}
  Years Experience: {profile.get('years_experience', '')}

CURRENT CV TEXT:
{original_cv[:3000]}

Respond with a JSON object with two keys:
  "tailored_cv": the full rewritten CV as a plain-text string
  "changes": an array of strings briefly describing each meaningful change made (max 10)
"""
        schema = {
            "type": "object",
            "properties": {
                "tailored_cv": {"type": "string"},
                "changes": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["tailored_cv", "changes"]
        }

        result = self.llm.generate_json(prompt, schema=schema)

        if isinstance(result, dict) and result.get("tailored_cv"):
            tailored = result["tailored_cv"]
            changes = result.get("changes", [])
            log("Phase B: Tailor", "completed",
                f"CV tailored. {len(changes)} changes applied. "
                f"Original: {len(original_cv)} chars → Tailored: {len(tailored)} chars")
            return original_cv, tailored, changes

        log("Phase B: Tailor", "in_progress",
            "LLM tailoring failed — using original CV unchanged.")
        return original_cv, original_cv, []

    # ─────────────────────────────────── PHASE C ─────────────────────────────

    def _phase_c_persist(self, tailored_cv: str, app_id: str, log) -> tuple:
        """Save tailored CV as text + PDF. Returns (text_path, pdf_path)."""
        log("Phase C: Persist", "in_progress", "Saving tailored CV to disk...")

        app_dir = TAILORED_DIR / app_id
        app_dir.mkdir(parents=True, exist_ok=True)

        # Save plain text
        text_path = str(app_dir / "cv_tailored.txt")
        Path(text_path).write_text(tailored_cv, encoding="utf-8")

        # Save PDF
        pdf_path_obj = app_dir / "cv_tailored.pdf"
        pdf_ok = _generate_pdf(tailored_cv, pdf_path_obj)
        pdf_path = str(pdf_path_obj) if pdf_ok else None

        if pdf_ok:
            log("Phase C: Persist", "completed",
                f"Tailored CV saved: {text_path} + PDF: {pdf_path_obj.name}")
        else:
            log("Phase C: Persist", "completed",
                f"Tailored CV saved as text (reportlab not installed — PDF skipped): {text_path}")

        return text_path, pdf_path

    # ─────────────────────────────────── PHASE D ─────────────────────────────

    async def _phase_d_apply(
        self,
        job_url: str,
        application_id: Optional[int],
        auto_submit: bool,
        tailored_cv_path: Optional[str],
        job_analysis: Dict,
        log,
    ) -> Dict[str, Any]:
        """Hand off to AgentLoop with the tailored CV injected."""
        from backend.app.services.agent_loop import AgentLoop

        log("Phase D: Apply", "in_progress",
            f"Launching AgentLoop with tailored CV: {tailored_cv_path}")

        # Temporarily point the CV document to the tailored path for this run
        # We do this by monkey-patching the matcher's document lookup in-process
        agent = AgentLoop(self.db)

        # Override the CV path for this session only
        _orig_get_docs = agent.matcher.get_documents_dict

        def _patched_docs():
            docs = _orig_get_docs()
            if tailored_cv_path and "cv" in docs:
                # Swap file path to tailored version, keep extracted_text
                docs["cv"] = _PatchedDoc(
                    file_path=tailored_cv_path,
                    extracted_text=Path(tailored_cv_path).read_text(encoding="utf-8")
                    if tailored_cv_path.endswith(".txt") else docs["cv"].extracted_text,
                    type="cv"
                )
            return docs

        agent.matcher.get_documents_dict = _patched_docs

        result = await agent.run(
            portal_url=job_url,
            application_id=application_id,
            auto_submit=auto_submit,
        )

        log("Phase D: Apply", "completed" if result.get("status") == "success" else "failed",
            f"AgentLoop finished: {result.get('message', '')}")

        return result


class _PatchedDoc:
    """Lightweight stand-in for a Document ORM object with a swapped file path."""
    def __init__(self, file_path: str, extracted_text: str, type: str):
        self.file_path = file_path
        self.extracted_text = extracted_text
        self.type = type
