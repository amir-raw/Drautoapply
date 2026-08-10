import asyncio
import os
import re
from pathlib import Path
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from playwright.async_api import async_playwright, Page, Browser, BrowserContext
from backend.app.config import HEADED_BROWSER, PAUSE_BEFORE_SUBMIT, BASE_DIR
from backend.app.services.matcher import FormMatcher
from backend.app.models import Application, AutomationLog, PlatformCredential

# Session state directory for persistent logins
SESSION_STATE_DIR = BASE_DIR / ".browser_state"
SESSION_STATE_DIR.mkdir(parents=True, exist_ok=True)


class PlaywrightAutomationEngine:
    def __init__(self, db: Session):
        self.db = db
        self.matcher = FormMatcher(db)

    def classify_portal(self, url: str, page_content: str = "") -> str:
        """Classify job portal into 'academic' or 'industry'."""
        url_lower = url.lower()
        academic_keywords = [
            "interfolio", "academicjobsonline", "higheredjobs", "chronicle",
            "facultyjobs", "university", "college", ".edu", "academic"
        ]
        if any(kw in url_lower for kw in academic_keywords):
            return "academic"

        content_lower = page_content.lower()
        if any(kw in content_lower for kw in ["research statement", "teaching philosophy", "tenure", "faculty"]):
            return "academic"

        return "industry"

    def _get_storage_path(self, portal_url: str) -> Optional[Path]:
        """Get domain-specific Playwright storage_state JSON path for persistent cookies/sessions."""
        url_lower = portal_url.lower()
        if "linkedin.com" in url_lower:
            return SESSION_STATE_DIR / "linkedin_state.json"
        elif "workday" in url_lower:
            return SESSION_STATE_DIR / "workday_state.json"
        elif "indeed.com" in url_lower:
            return SESSION_STATE_DIR / "indeed_state.json"
        return SESSION_STATE_DIR / "default_state.json"

    async def _handle_auto_login(self, page: Page, portal_url: str, log_cb) -> bool:
        """
        Check if stored platform credentials exist for this portal (e.g. LinkedIn, Workday),
        and perform automated sign-in if a login page or sign-in prompt is present.
        """
        url_lower = portal_url.lower()
        platform = None
        if "linkedin" in url_lower:
            platform = "linkedin"
        elif "workday" in url_lower or "myworkdayjobs" in url_lower:
            platform = "workday"
        elif "indeed" in url_lower:
            platform = "indeed"

        if not platform:
            return False

        cred = self.db.query(PlatformCredential).filter(PlatformCredential.platform_name == platform).first()
        if not cred:
            log_cb("Auto-Login", "in_progress", f"No saved credentials found for platform '{platform}'. Continuing as guest/applicant.")
            return False

        log_cb("Auto-Login", "in_progress", f"Found credentials for '{platform}'. Attempting automated sign-in as '{cred.username}'...")

        try:
            # Check for standard username/email inputs
            user_input = await page.query_selector("input[type='email'], input[name='username'], input[name='session_key'], input[id='input-4']")
            pass_input = await page.query_selector("input[type='password'], input[name='password'], input[name='session_password'], input[id='input-5']")

            if user_input and pass_input and await user_input.is_visible():
                await user_input.fill(cred.username)
                await pass_input.fill(cred.password)

                sign_in_btn = await page.query_selector("button[type='submit'], input[type='submit'], button:has-text('Sign In'), button:has-text('Log In')")
                if sign_in_btn and await sign_in_btn.is_visible():
                    await sign_in_btn.click()
                    await asyncio.sleep(3)
                    log_cb("Auto-Login", "completed", f"Sign-in submitted for '{platform}'.")
                    return True
        except Exception as e:
            log_cb("Auto-Login Warning", "in_progress", f"Login attempt warning: {e}")

        return False

    async def _detect_security_challenge(self, page: Page, log_cb) -> bool:
        """Detect CAPTCHA or 2FA verification prompts and pause for user interaction."""
        challenge_selectors = [
            "iframe[src*='captcha']",
            "iframe[src*='recaptcha']",
            "div.g-recaptcha",
            "#captcha",
            "input[name='pin']",
            "input[name='verification_code']",
            "input[name='2fa']",
            "text='Verification Code'",
            "text='Security Check'",
            "text='Enter code'"
        ]
        for sel in challenge_selectors:
            try:
                elem = await page.query_selector(sel)
                if elem and await elem.is_visible():
                    log_cb("Security Challenge", "paused_for_review", f"🚨 CAPTCHA/2FA Prompt detected ('{sel}'). Pausing for user to solve challenge on screen...")
                    return True
            except Exception:
                pass
        return False

    async def execute_autofill(
        self,
        portal_url: str,
        application_id: Optional[int] = None,
        auto_submit: bool = False
    ) -> Dict[str, Any]:
        """
        Execute Playwright browser automation on portal_url.
        Fills fields, handles platform login, attaches documents,
        and either pauses for review or automatically submits in autonomous mode.
        """
        logs = []

        def log_step(step: str, status: str, msg: str):
            logs.append({"step": step, "status": status, "message": msg})
            if application_id:
                audit = AutomationLog(
                    application_id=application_id,
                    step_name=step,
                    status=status,
                    log_message=msg
                )
                self.db.add(audit)
                self.db.commit()

        log_step("Initialize", "in_progress", f"Launching browser for URL: {portal_url}")

        storage_path = self._get_storage_path(portal_url)

        async with async_playwright() as p:
            # Launch in headed mode with storage_state session persistence if available
            context_kwargs = {"viewport": None}
            if storage_path and storage_path.exists():
                context_kwargs["storage_state"] = str(storage_path)
                log_step("Session Restore", "completed", f"Restored previous browser session from {storage_path.name}")

            browser: Browser = await p.chromium.launch(
                headless=not HEADED_BROWSER,
                args=["--start-maximized"]
            )
            context: BrowserContext = await browser.new_context(**context_kwargs)
            page: Page = await context.new_page()

            try:
                await page.goto(portal_url, timeout=45000, wait_until="domcontentloaded")
                await asyncio.sleep(2)  # Allow dynamic JS content to hydrate

                # Detect CAPTCHA or 2FA challenges
                has_challenge = await self._detect_security_challenge(page, log_step)
                if has_challenge:
                    await asyncio.sleep(15)  # Give user time to solve CAPTCHA/2FA on screen

                # Attempt automated login if login fields present & credentials saved
                await self._handle_auto_login(page, portal_url, log_step)

                # Save session state for future automatic logins
                if storage_path:
                    try:
                        await context.storage_state(path=str(storage_path))
                    except Exception:
                        pass

                page_title = await page.title()
                page_content = await page.content()
                portal_type = self.classify_portal(portal_url, page_content)

                log_step("Classify Portal", "completed", f"Detected portal type: '{portal_type}'. Page Title: '{page_title}'")

                # Update application record if ID provided
                if application_id:
                    app = self.db.query(Application).filter(Application.id == application_id).first()
                    if app:
                        app.job_type = portal_type
                        self.db.commit()

                # Extract interactive input elements from page DOM (Enhanced Iteration 1 Scanner)
                fields_to_fill = await self._scan_page_fields(page)
                log_step("Scan Form", "completed", f"Detected {len(fields_to_fill)} input fields, selectors, and uploads.")

                # Match detected fields against local profile and document library
                matched_fields = self.matcher.match_fields(fields_to_fill, job_info={"job_title": page_title})

                filled_count = 0
                for item in matched_fields:
                    val = item.get("matched_value")
                    selector = item.get("selector")
                    m_type = item.get("match_type")

                    if not val or not selector:
                        continue

                    try:
                        if m_type == "file_upload" and os.path.exists(str(val)):
                            await page.set_input_files(selector, str(val))
                            filled_count += 1
                            log_step("Upload File", "completed", f"Uploaded file '{val}' to {item.get('label') or selector}")
                        elif m_type == "select":
                            await page.select_option(selector, label=str(val))
                            filled_count += 1
                            log_step("Fill Dropdown", "completed", f"Selected '{val}' in {item.get('label') or selector}")
                        elif m_type == "radio":
                            # Check radio option corresponding to value
                            radio_elem = await page.query_selector(f"{selector}[value='{val}']")
                            if radio_elem:
                                await radio_elem.check()
                                filled_count += 1
                                log_step("Select Radio", "completed", f"Checked radio '{val}' for {item.get('label') or selector}")
                        elif m_type in ["text", "textarea", "email", "tel", "url"]:
                            await page.fill(selector, str(val))
                            filled_count += 1
                            log_step("Fill Text Field", "completed", f"Filled '{item.get('label') or selector}' with value from {item.get('source')}")
                    except Exception as fe:
                        log_step("Fill Warning", "in_progress", f"Could not fill selector '{selector}': {fe}")

                log_step("Auto-Fill Done", "completed", f"Successfully auto-filled {filled_count} fields.")

                # Detect final Submit / Apply button
                submit_button = await self._find_submit_button(page)

                if submit_button:
                    if auto_submit:
                        log_step("Autonomous Submission", "completed", "AUTONOMOUS MODE ACTIVE: Automatically submitting job application...")
                        await submit_button.click()
                        await asyncio.sleep(3)
                        log_step("Final Submission", "completed", "Application submitted successfully.")
                        if application_id:
                            app = self.db.query(Application).filter(Application.id == application_id).first()
                            if app:
                                app.status = "applied"
                                self.db.commit()
                    else:
                        log_step("Submit Guard", "paused_for_review", "PAUSED BEFORE SUBMISSION: Human-in-the-loop safeguard active. Please review form on screen.")
                        log_step("Human Review", "paused_for_review", "Waiting 10 seconds for user manual confirmation on browser window.")
                        await asyncio.sleep(10)
                else:
                    log_step("Form Review", "completed", "Form filled. No direct submit button auto-clicked.")

                await browser.close()

                return {
                    "status": "success",
                    "message": "Form auto-fill complete." if auto_submit else "Form auto-fill complete. Paused for review.",
                    "application_id": application_id,
                    "detected_portal_type": portal_type,
                    "filled_fields_count": filled_count,
                    "logs": logs
                }

            except Exception as e:
                log_step("Error", "failed", f"Automation execution failed: {str(e)}")
                try:
                    await browser.close()
                except Exception:
                    pass
                return {
                    "status": "error",
                    "message": str(e),
                    "application_id": application_id,
                    "detected_portal_type": "unknown",
                    "filled_fields_count": 0,
                    "logs": logs
                }

    async def _scan_page_fields(self, page: Page) -> List[Dict[str, Any]]:
        """
        Enhanced Form Element Scanner (Iteration 1 & 2 Upgrade).
        Scans inputs, textareas, selects, radio buttons, comboboxes, and file inputs,
        extracting labels from aria-label, aria-labelledby, placeholder, title, and parent elements.
        """
        fields = []
        elements = await page.query_selector_all("input, select, textarea, [role='combobox']")

        for elem in elements:
            try:
                is_visible = await elem.is_visible()
                if not is_visible:
                    continue

                tag_name = await page.evaluate("el => el.tagName.toLowerCase()", elem)
                input_type = await page.evaluate("el => el.getAttribute('type') || 'text'", elem)
                input_id = await page.evaluate("el => el.getAttribute('id') || ''", elem)
                input_name = await page.evaluate("el => el.getAttribute('name') || ''", elem)
                placeholder = await page.evaluate("el => el.getAttribute('placeholder') || ''", elem)
                aria_label = await page.evaluate("el => el.getAttribute('aria-label') || ''", elem)
                title_attr = await page.evaluate("el => el.getAttribute('title') || ''", elem)

                if input_type in ["hidden", "submit", "button"]:
                    continue

                # Comprehensive Label Resolution
                label_text = aria_label or title_attr or placeholder
                if not label_text and input_id:
                    lbl = await page.query_selector(f"label[for='{input_id}']")
                    if lbl:
                        label_text = await lbl.inner_text()

                if not label_text:
                    label_text = await page.evaluate("""el => {
                        let parent = el.closest('label') || el.parentElement;
                        return parent ? parent.innerText : '';
                    }""", elem)

                selector = ""
                if input_id:
                    selector = f"#{input_id}"
                elif input_name:
                    selector = f"[name='{input_name}']"
                else:
                    continue

                fields.append({
                    "tag": tag_name,
                    "type": input_type if tag_name not in ["textarea", "select"] else tag_name,
                    "id": input_id,
                    "name": input_name,
                    "placeholder": placeholder,
                    "label": label_text.strip(),
                    "selector": selector
                })
            except Exception:
                continue

        return fields

    async def _find_submit_button(self, page: Page):
        """Locate potential submit / application send buttons on the page."""
        submit_selectors = [
            "button[type='submit']",
            "input[type='submit']",
            "button:has-text('Submit')",
            "button:has-text('Apply')",
            "button:has-text('Send')",
            "a:has-text('Submit Application')"
        ]
        for sel in submit_selectors:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    return btn
            except Exception:
                pass
        return None
