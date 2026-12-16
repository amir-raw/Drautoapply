"""
Agent Loop — 5-Phase Autonomous Application Orchestrator
=========================================================
Orchestrates the full autonomous application process:

Phase 1 — Understand: LLM parses job description for structured metadata
Phase 2 — Plan: LLM generates field fill strategy based on job + profile
Phase 3 — Execute: Playwright fills form using portal strategy + recovery engine
Phase 4 — Verify: Detect validation errors; re-fill if needed
Phase 5 — Report: Persist outcome, update application record, record unmapped fields

This is the central intelligence loop that replaces the simple execute_autofill() call.
"""

import asyncio
import json
import os
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from playwright.async_api import async_playwright, Page, Browser, BrowserContext

from backend.app.config import HEADED_BROWSER, PAUSE_BEFORE_SUBMIT, BASE_DIR
from backend.app.models import Application, AutomationLog
from backend.app.services.matcher import FormMatcher
from backend.app.services.recovery_engine import RecoveryEngine
from backend.app.services.job_analyzer import JobAnalyzer
from backend.app.services.document_tailor import DocumentTailor
from backend.app.services.learning_engine import LearningEngine
from backend.app.services.portal_strategies import get_strategy
from backend.app.services.playwright_engine import PlaywrightAutomationEngine

SESSION_STATE_DIR = BASE_DIR / ".browser_state"
SESSION_STATE_DIR.mkdir(parents=True, exist_ok=True)

REVIEW_PAUSE_SECONDS = int(os.getenv("REVIEW_PAUSE_SECONDS", "240"))

# ──────────────────────────────────────────────────────────────────────────
# Persistent Browser Singleton
# A single browser instance is shared across all agent runs so that:
#   - Each new application opens in a NEW TAB (not a new browser window)
#   - The browser is NEVER automatically closed in human-in-the-loop mode
#   - The user can review, cross-check, and close tabs themselves
# ──────────────────────────────────────────────────────────────────────────
_shared_playwright = None
_shared_browser: Optional[Browser] = None
_shared_context: Optional[BrowserContext] = None

# ── Cancellation Token ───────────────────────────────────────────────────
# A single asyncio.Event shared across the running agent.
# Set it to immediately stop the agent at the next checkpoint.
# Cleared automatically when a new run starts.
_cancel_event: asyncio.Event = asyncio.Event()


def request_cancel():
    """Signal the running agent to stop at the next checkpoint."""
    _cancel_event.set()


def _check_cancel():
    """Raise CancelledError if the cancel flag is set."""
    if _cancel_event.is_set():
        raise asyncio.CancelledError("User requested stop")


async def get_shared_browser() -> tuple:
    """Return (playwright, browser, context), reusing existing instance if alive."""
    global _shared_playwright, _shared_browser, _shared_context

    # Re-create if browser was closed or never started
    browser_alive = False
    if _shared_browser:
        try:
            # Playwright raises if browser is disconnected
            _ = _shared_browser.contexts
            browser_alive = True
        except Exception:
            browser_alive = False

    if not browser_alive:
        _shared_playwright = await async_playwright().start()
        _shared_browser = await _shared_playwright.chromium.launch(
            headless=not HEADED_BROWSER,
            args=["--start-maximized"]
        )
        _shared_context = await _shared_browser.new_context(viewport=None)

    return _shared_playwright, _shared_browser, _shared_context


class AgentLoop:
    """
    5-phase autonomous job application agent.
    Each phase feeds into the next, building an increasingly rich context.
    """

    def __init__(self, db: Session):
        self.db = db
        self.matcher = FormMatcher(db)
        self.recovery = RecoveryEngine()
        self.analyzer = JobAnalyzer()
        self.tailor = DocumentTailor()
        self.pw_engine = PlaywrightAutomationEngine(db)

    async def run(
        self,
        portal_url: str,
        application_id: Optional[int] = None,
        auto_submit: bool = False
    ) -> Dict[str, Any]:
        """Main entry point for the 5-phase agent loop."""
        logs = []
        app_record = None
        filled_count = 0

        def log_step(step: str, status: str, msg: str, recovery_level: int = None, attempt_count: int = 1):
            logs.append({"step": step, "status": status, "message": msg})
            if application_id:
                audit = AutomationLog(
                    application_id=application_id,
                    step_name=step,
                    status=status,
                    log_message=msg,
                    recovery_level_used=recovery_level,
                    fill_attempt_count=attempt_count
                )
                self.db.add(audit)
                self.db.commit()

        log_step("Agent Start", "in_progress", f"Autonomous agent starting for: {portal_url}")

        # ─ Clear any leftover cancel signal from a previous run ─
        _cancel_event.clear()

        if application_id:
            app_record = self.db.query(Application).filter(Application.id == application_id).first()

        storage_path = self.pw_engine._get_storage_path(portal_url)

        # ── Use persistent shared browser: open a NEW TAB for this application ──
        _, browser, context = await get_shared_browser()

        # Restore session cookies if saved
        if storage_path and storage_path.exists():
            try:
                state = json.loads(storage_path.read_text(encoding="utf-8"))
                await context.add_cookies(state.get("cookies", []))
                log_step("Session Restore", "completed",
                         f"Restored session cookies from {storage_path.name}")
            except Exception:
                pass

        # Open a new tab — NOT a new browser window
        page: Page = await context.new_page()

        try:
            # ══════════════════════════════════════════════════════════════
            # PHASE 1 — UNDERSTAND
            # ══════════════════════════════════════════════════════════════
            _check_cancel()  # Stop here if user cancelled before browser even loaded
            log_step("Phase 1: Understand", "in_progress", "Loading page and analysing job description...")

            await page.goto(portal_url, timeout=45000, wait_until="domcontentloaded")
            try:
                await page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                await asyncio.sleep(2)
            await asyncio.sleep(2)

            # Detect CAPTCHA
            has_challenge = await self.pw_engine._detect_security_challenge(page, log_step)
            if has_challenge:
                await asyncio.sleep(15)

            # Dismiss popups/modals (LinkedIn sign-in overlay, cookie banners, etc.)
            await self.pw_engine.dismiss_popups(page, log_step)

            # Auto-login if credentials saved
            await self.pw_engine._handle_auto_login(page, portal_url, log_step)

            # Dismiss any popups that appeared after login
            await self.pw_engine.dismiss_popups(page, log_step)

            # Save session
            if storage_path:
                try:
                    await context.storage_state(path=str(storage_path))
                except Exception:
                    pass

            page_text = await page.evaluate("() => document.body.innerText")
            page_title = await page.title()

            job_analysis = self.analyzer.analyze(page_text, page_title)
            log_step("Phase 1: Understand", "completed",
                     f"Job analysed: '{job_analysis.get('job_title')}' | "
                     f"Skills: {', '.join(job_analysis.get('required_skills', [])[:4])} | "
                     f"Tone: {job_analysis.get('tone', 'formal')}")

            # Persist job analysis to DB record
            if app_record:
                app_record.job_description = page_text[:5000]
                app_record.job_analysis_json = json.dumps(job_analysis)
                app_record.job_type = self.pw_engine.classify_portal(portal_url, page_text)
                self.db.commit()

            # ══════════════════════════════════════════════════════════════
            # PHASE 2 — PLAN
            # ══════════════════════════════════════════════════════════════
            _check_cancel()  # Cancel before document tailoring
            strategy = get_strategy(portal_url)
            log_step("Phase 2: Plan", "in_progress", f"Initial strategy: {strategy.get_portal_name()}")

            # Prepare the portal (dismiss banners, wait for form, click Apply if needed)
            prep_res = await strategy.prepare(page, log_step)

            if hasattr(prep_res, "goto"):
                page = prep_res
                # If target URL shifted to another portal (e.g. Lever, Greenhouse, Workday), refresh strategy
                current_url = page.url
                if current_url and current_url != portal_url:
                    strategy = get_strategy(current_url)
                    log_step("Phase 2: Plan", "completed", f"Target form active at: {current_url} | Portal Strategy: {strategy.get_portal_name()}")


            profile = self.matcher.get_user_profile_dict()
            documents = self.matcher.get_documents_dict()
            cv_text = documents["cv"].extracted_text if "cv" in documents else ""

            # Generate tailored documents
            if application_id:
                tailored_cl_path = self.tailor.generate_tailored_cover_letter(
                    job_analysis, profile, cv_text, application_id
                )
                tailored_summary = self.tailor.generate_professional_summary(
                    job_analysis, profile, cv_text
                )
                if app_record and tailored_cl_path:
                    app_record.tailored_cover_letter_path = tailored_cl_path
                    app_record.tailored_summary = tailored_summary
                    self.db.commit()
                log_step("Phase 2: Plan", "completed",
                         f"Tailored cover letter generated. Summary: '{tailored_summary[:80]}…'")
            else:
                tailored_cl_path = None
                tailored_summary = None

            # ══════════════════════════════════════════════════════════════
            # PHASE 3 — EXECUTE (multi-step aware)
            # ══════════════════════════════════════════════════════════════
            log_step("Phase 3: Execute", "in_progress", "Beginning multi-step form execution...")

            step_number = 0
            max_steps = 10  # Safety cap to prevent infinite loops
            learning_engine = LearningEngine(self.db)

            while step_number < max_steps:
                step_number += 1
                _check_cancel()  # Cancel between form steps
                step_info = await strategy.get_current_step_info(page)
                log_step("Phase 3: Execute", "in_progress",
                         f"Processing step {step_number}: {step_info.get('step_text', 'Form Step')}")

                # Scan fields on current step/page
                fields = await self.pw_engine._scan_page_fields(page)
                log_step("Scan Fields", "in_progress",
                         f"Step {step_number}: Detected {len(fields)} fields")

                # Build fill plan using LLM + profile matching
                matched = self.matcher.match_fields(fields, job_info=job_analysis)

                # Inject tailored documents if available
                matched = self._inject_tailored_docs(matched, tailored_cl_path, tailored_summary, documents)

                # Fill each field with recovery engine
                for item in matched:
                    val = item.get("matched_value")
                    selector = item.get("selector")
                    m_type = item.get("match_type")
                    label = item.get("label", "")

                    if val is None or not selector:
                        # Record unmapped fields for learning engine
                        if label and item.get("source") == "unmapped":
                            learning_engine.record_unmapped_field(label, portal_url, m_type)
                        continue
                    if val == "" and m_type != "checkbox":
                        continue

                    result = await self.recovery.fill_with_recovery(
                        page, selector, val, m_type or "text",
                        log_cb=log_step,
                        label=label,
                        name=item.get("name", "")
                    )

                    if result["success"]:
                        filled_count += 1
                        # Log recovery level in audit
                        if result["recovery_level"] > 1:
                            log_step("Field Recovery", "completed",
                                     f"Field '{label}' required recovery level {result['recovery_level']}",
                                     recovery_level=result["recovery_level"])
                    else:
                        # Record as unmapped for learning
                        learning_engine.record_unmapped_field(label, portal_url, m_type)

                await strategy.post_fill_hook(page, log_step)
                await asyncio.sleep(0.5)

                # Check for validation errors before navigating
                errors = await strategy.detect_errors(page)
                if errors:
                    log_step("Validation Errors", "in_progress",
                             f"Detected {len(errors)} validation error(s): {'; '.join(errors[:3])}")

                # Navigate to next step or exit loop if last step
                if step_info.get("is_last_step"):
                    log_step("Phase 3: Execute", "completed",
                             f"All steps completed. Total fields filled: {filled_count}")
                    break

                navigated = await strategy.navigate_to_next_step(page, log_step)
                if not navigated:
                    # No next button found → assume single-page form complete
                    log_step("Phase 3: Execute", "completed",
                             f"No further steps detected. Fields filled: {filled_count}")
                    break

            # ══════════════════════════════════════════════════════════════
            # PHASE 4 — VERIFY
            # ══════════════════════════════════════════════════════════════
            _check_cancel()  # Cancel before final verification
            log_step("Phase 4: Verify", "in_progress", "Verifying form state and checking for final errors...")

            final_errors = await strategy.detect_errors(page)
            if final_errors:
                log_step("Phase 4: Verify", "in_progress",
                         f"⚠️ Final error check: {len(final_errors)} error(s) remain: {'; '.join(final_errors[:5])}")
            else:
                log_step("Phase 4: Verify", "completed", "✅ No validation errors detected on final form state.")

            # ══════════════════════════════════════════════════════════════
            # PHASE 5 — REPORT & SUBMIT
            # ══════════════════════════════════════════════════════════════
            log_step("Phase 5: Report", "in_progress", f"Auto-filled {filled_count} fields across all steps.")

            submit_button = await strategy.find_submit_button(page)

            if submit_button:
                if auto_submit and not final_errors:
                    log_step("Autonomous Submission", "completed",
                             "AUTONOMOUS MODE: Submitting application...")
                    await submit_button.click()
                    await asyncio.sleep(3)
                    log_step("Submitted", "completed", "Application submitted successfully!")
                    if app_record:
                        app_record.status = "applied"
                        from datetime import datetime
                        app_record.applied_date = datetime.utcnow()
                        self.db.commit()
                    # Autonomous only: close this tab (browser stays open)
                    try:
                        await page.close()
                    except Exception:
                        pass
                elif auto_submit and final_errors:
                    log_step("Submit Blocked", "paused_for_review",
                             f"Submission blocked: {len(final_errors)} error(s). "
                             "Tab left open - review and submit manually.")
                    await page.bring_to_front()
                    # Do NOT close - user reviews themselves
                else:
                    log_step("Submit Guard", "paused_for_review",
                             "Human-in-the-loop: form filled. "
                             "Tab is open for your review - check every field, then submit or close yourself.")
                    await page.bring_to_front()
                    # Do NOT close - user reviews themselves
            else:
                log_step("Submit", "in_progress",
                         "No submit button found. Tab is open - please submit manually.")
                await page.bring_to_front()
                # Do NOT close

            return {
                "status": "success",
                "message": f"Agent completed. {filled_count} fields filled. Tab left open for review.",
                "application_id": application_id,
                "job_analysis": job_analysis,
                "portal_strategy": strategy.get_portal_name(),
                "filled_fields_count": filled_count,
                "logs": logs
                }

        except asyncio.CancelledError:
            log_step("Cancelled", "failed", "Agent stopped by user request.")
            try:
                await page.close()
            except Exception:
                pass
            return {
                "status": "cancelled",
                "message": "Automation stopped by user. Browser tab closed.",
                "application_id": application_id,
                "filled_fields_count": filled_count,
                "logs": logs
            }

        except Exception as e:
            log_step("Agent Error", "failed", f"Agent loop failed: {str(e)}")
            try:
                await page.bring_to_front()
            except Exception:
                pass
            # Do NOT close - leave tab open so user can see what went wrong
            return {
                "status": "error",
                "message": str(e),
                "application_id": application_id,
                "filled_fields_count": filled_count,
                "logs": logs
            }

    def _inject_tailored_docs(
        self,
        matched: List[Dict],
        tailored_cl_path: Optional[str],
        tailored_summary: Optional[str],
        documents: Dict
    ) -> List[Dict]:
        """
        Override generic cover letter with tailored version when available.
        Override summary/objective text fields with tailored summary.
        """
        for item in matched:
            m_type = item.get("match_type", "")
            source = item.get("source", "")
            label = item.get("label", "").lower()

            # Prefer tailored cover letter file over generic
            if m_type == "file_upload" and source == "document_library":
                if ("cover" in label or "letter" in label) and tailored_cl_path:
                    item["matched_value"] = tailored_cl_path
                    item["source"] = "tailored_document"

            # Inject tailored summary into "summary", "objective", "about me" text fields
            if tailored_summary and m_type in ["text", "textarea"]:
                if any(kw in label for kw in ["summary", "objective", "about you", "about me", "profile summary"]):
                    item["matched_value"] = tailored_summary
                    item["source"] = "tailored_summary"

        return matched
