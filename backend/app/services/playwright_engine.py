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

# Keep the browser visible for manual review so users can inspect the form before it closes.
REVIEW_PAUSE_SECONDS = int(os.getenv("REVIEW_PAUSE_SECONDS", "60"))


def should_pause_for_review(auto_submit: bool, pause_before_submit: bool) -> bool:
    """Return True when the automation should pause for human review before closing."""
    return not auto_submit and pause_before_submit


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

    async def dismiss_popups(self, page: Page, log_cb=None) -> bool:
        """
        Dismiss common modal overlays, cookie consent banners, and sign-in
        prompts that block interaction with the actual page content.

        Handles:
        - LinkedIn "Sign In" / "Join Now" overlay modal
        - Cookie consent / GDPR banners
        - Newsletter signup modals
        - Generic close/dismiss buttons on overlay modals
        """
        dismissed_any = False

        # ── LinkedIn-specific dismiss selectors ──
        linkedin_dismiss_selectors = [
            # LinkedIn sign-in modal close/dismiss button
            'button[data-tracking-control-name="public_jobs_contextual-sign-in-modal_modal_dismiss"]',
            'button.modal__dismiss',
            'button[aria-label="Dismiss"]',
            'button.contextual-sign-in-modal__modal-dismiss-btn',
            'button.contextual-sign-in-modal__modal-dismiss',
            # "X" close buttons on LinkedIn overlays
            'button.artdeco-modal__dismiss',
            'button[data-test-modal-close-btn]',
            # LinkedIn "Not now" / "Skip" links
            'button:has-text("Not now")',
            'a:has-text("Not now")',
            'button:has-text("Dismiss")',
        ]

        # ── Generic popup/modal dismiss selectors (works across sites) ──
        generic_dismiss_selectors = [
            # Cookie consent / GDPR banners
            'button#onetrust-accept-btn-handler',
            'button[id*="cookie-accept"]',
            'button[id*="cookieAccept"]',
            'button:has-text("Accept All")',
            'button:has-text("Accept Cookies")',
            'button:has-text("Accept all cookies")',
            'button:has-text("I Accept")',
            'button:has-text("Got it")',
            'button:has-text("OK")',
            # Generic modal close patterns
            'button[aria-label="Close"]',
            'button[aria-label="close"]',
            'button.modal-close',
            'button.close-modal',
            '[data-dismiss="modal"]',
            # Newsletter / signup popups
            'button:has-text("No thanks")',
            'button:has-text("No, thanks")',
            'button:has-text("Maybe later")',
            'a:has-text("No thanks")',
        ]

        all_selectors = linkedin_dismiss_selectors + generic_dismiss_selectors

        for sel in all_selectors:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    await btn.click()
                    dismissed_any = True
                    if log_cb:
                        log_cb("Dismiss Popup", "completed",
                               f"Closed overlay/popup via: {sel}")
                    await asyncio.sleep(0.5)  # Small delay to let modal animation finish
            except Exception:
                continue

        # ── Fallback: click overlay backdrop (LinkedIn uses a semi-transparent div) ──
        if not dismissed_any:
            try:
                overlay = await page.query_selector(
                    'div.modal-overlay--visible, '
                    'div.contextual-sign-in-modal__overlay, '
                    'div.artdeco-modal-overlay--visible'
                )
                if overlay and await overlay.is_visible():
                    # Press Escape to close the modal
                    await page.keyboard.press("Escape")
                    dismissed_any = True
                    if log_cb:
                        log_cb("Dismiss Popup", "completed",
                               "Closed overlay via Escape key")
                    await asyncio.sleep(0.5)
            except Exception:
                pass

        return dismissed_any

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
        filled_count = 0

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
                try:
                    await page.wait_for_load_state("networkidle", timeout=15000)
                except Exception:
                    await asyncio.sleep(2)
                await asyncio.sleep(2)  # Allow dynamic JS content to hydrate

                # Detect CAPTCHA or 2FA challenges
                has_challenge = await self._detect_security_challenge(page, log_step)
                if has_challenge:
                    await asyncio.sleep(15)  # Give user time to solve CAPTCHA/2FA on screen

                # Dismiss popups/modals (LinkedIn sign-in overlay, cookie banners, etc.)
                await self.dismiss_popups(page, log_step)

                # Attempt automated login if login fields present & credentials saved
                await self._handle_auto_login(page, portal_url, log_step)

                # Dismiss any popups that appeared after login
                await self.dismiss_popups(page, log_step)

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

                from backend.app.services.agent_loop import _check_cancel

                filled_count = 0
                for item in matched_fields:
                    _check_cancel()
                    val = item.get("matched_value")

                    selector = item.get("selector")
                    m_type = item.get("match_type")
                    label_hint = item.get("label") or selector

                    # Skip fields with no selector or no value (except checkboxes which can be False)
                    if val is None or not selector:
                        continue
                    if val == "" and m_type != "checkbox":
                        continue

                    try:
                        # ── Scroll element into view and wait for it to be ready ──
                        try:
                            elem_handle = await page.query_selector(selector)
                            if elem_handle:
                                await elem_handle.scroll_into_view_if_needed()
                                await asyncio.sleep(0.3)
                        except Exception:
                            pass

                        # ── File upload ──
                        if m_type == "file_upload":
                            if os.path.exists(str(val)):
                                await page.set_input_files(selector, str(val))
                                filled_count += 1
                                log_step("Upload File", "completed", f"Uploaded file '{val}' to {label_hint}")
                            else:
                                log_step("Upload Warning", "in_progress", f"File not found: '{val}' for {label_hint}")

                        # ── Standard <select> dropdown — label → value → partial text fallback ──
                        elif m_type == "select":
                            filled = False
                            str_val = str(val)
                            # Try by display label first
                            try:
                                await page.select_option(selector, label=str_val)
                                filled = True
                            except Exception:
                                pass
                            # Fallback: try by value= attribute
                            if not filled:
                                try:
                                    await page.select_option(selector, value=str_val)
                                    filled = True
                                except Exception:
                                    pass
                            # Fallback: case-insensitive partial label match via JS
                            if not filled:
                                try:
                                    matched_option = await page.evaluate("""
                                        ([sel, target]) => {
                                            const el = document.querySelector(sel);
                                            if (!el) return null;
                                            const lc = target.toLowerCase();
                                            for (const opt of el.options) {
                                                if (opt.text.toLowerCase().includes(lc) ||
                                                    opt.value.toLowerCase().includes(lc)) {
                                                    return opt.value;
                                                }
                                            }
                                            return null;
                                        }
                                    """, [selector, str_val])
                                    if matched_option is not None:
                                        await page.select_option(selector, value=matched_option)
                                        filled = True
                                except Exception:
                                    pass
                            if filled:
                                filled_count += 1
                                log_step("Fill Dropdown", "completed", f"Selected '{val}' in {label_hint}")
                            else:
                                log_step("Fill Warning", "in_progress", f"Could not match dropdown option '{val}' in {label_hint}")

                        # ── Checkbox — convert truthy profile values to check/uncheck ──
                        elif m_type == "checkbox":
                            should_check = val if isinstance(val, bool) else str(val).lower() in ["yes", "true", "1", "on"]
                            cb = await page.query_selector(selector)
                            if cb:
                                if should_check:
                                    await cb.check()
                                else:
                                    await cb.uncheck()
                                filled_count += 1
                                action = "Checked" if should_check else "Unchecked"
                                log_step("Toggle Checkbox", "completed", f"{action} checkbox for {label_hint}")
                            else:
                                log_step("Fill Warning", "in_progress", f"Checkbox not found: {selector}")

                        # ── Radio button — value= attr → adjacent label text fallback ──
                        elif m_type == "radio":
                            str_val = str(val)
                            filled = False
                            # Try exact value= match
                            radio_exact = await page.query_selector(f"{selector}[value='{str_val}']")
                            if radio_exact and await radio_exact.is_visible():
                                await radio_exact.check()
                                filled = True
                            # Fallback: case-insensitive match among all radios sharing the same name
                            if not filled:
                                try:
                                    radio_name = item.get("name", "")
                                    if radio_name:
                                        all_radios = await page.query_selector_all(f"input[type='radio'][name='{radio_name}']")
                                        for r in all_radios:
                                            r_val = await page.evaluate("el => el.value || ''", r)
                                            # Also try to get the adjacent label text
                                            r_label = await page.evaluate("""
                                                el => {
                                                    let lbl = el.parentElement ? el.parentElement.innerText : '';
                                                    const id = el.getAttribute('id');
                                                    if (id) {
                                                        const lblEl = document.querySelector(`label[for='${id}']`);
                                                        if (lblEl) lbl = lblEl.innerText;
                                                    }
                                                    return lbl.trim();
                                                }
                                            """, r)
                                            if (r_val.lower() == str_val.lower() or
                                                    r_label.lower() == str_val.lower()):
                                                await r.check()
                                                filled = True
                                                break
                                except Exception:
                                    pass
                            if filled:
                                filled_count += 1
                                log_step("Select Radio", "completed", f"Checked radio '{val}' for {label_hint}")
                            else:
                                log_step("Fill Warning", "in_progress", f"No radio option matching '{val}' found for {label_hint}")

                        # ── Custom combobox (React-Select, Material-UI, Workday, etc.) ──
                        elif m_type == "combobox":
                            str_val = str(val)
                            filled = False
                            try:
                                cb_elem = await page.query_selector(selector)
                                if cb_elem and await cb_elem.is_visible():
                                    await cb_elem.click()
                                    await asyncio.sleep(0.5)
                                    await cb_elem.fill(str_val)
                                    await asyncio.sleep(0.8)  # Wait for options list to render
                                    # Try pressing the first matching option
                                    option = await page.query_selector(
                                        f"[role='option']:has-text('{str_val}'), "
                                        f"li:has-text('{str_val}'), "
                                        f".dropdown-item:has-text('{str_val}')"
                                    )
                                    if option and await option.is_visible():
                                        await option.click()
                                        filled = True
                                    else:
                                        # Press Enter to accept typed value
                                        await page.keyboard.press("Enter")
                                        filled = True
                            except Exception as ce:
                                log_step("Fill Warning", "in_progress", f"Combobox fill issue for {label_hint}: {ce}")
                            if filled:
                                filled_count += 1
                                log_step("Fill Combobox", "completed", f"Typed '{val}' into combobox {label_hint}")

                        # ── Plain text / textarea / email / tel / url / number / date ──
                        elif m_type in ["text", "textarea", "email", "tel", "url", "number", "date", "search"]:
                            await page.fill(selector, str(val))
                            filled_count += 1
                            log_step("Fill Text Field", "completed", f"Filled '{label_hint}' with value from {item.get('source')}")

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
                    elif should_pause_for_review(auto_submit, PAUSE_BEFORE_SUBMIT):
                        review_pause = REVIEW_PAUSE_SECONDS
                        log_step("Submit Guard", "paused_for_review", f"PAUSED BEFORE SUBMISSION: Human-in-the-loop safeguard active. Please review the form on screen for {review_pause} seconds.")
                        log_step("Human Review", "paused_for_review", f"Keeping the browser open for {review_pause} seconds for manual review.")
                        await page.bring_to_front()
                        await asyncio.sleep(review_pause)
                    else:
                        log_step("Submit Guard", "completed", "Submit guard disabled; closing browser after automation.")
                else:
                    if should_pause_for_review(auto_submit, PAUSE_BEFORE_SUBMIT):
                        log_step("Form Review", "paused_for_review", f"Form filled. No direct submit button found; keeping browser open for {REVIEW_PAUSE_SECONDS} seconds for manual review.")
                        await page.bring_to_front()
                        await asyncio.sleep(REVIEW_PAUSE_SECONDS)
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

            except asyncio.CancelledError:
                log_step("Cancelled", "failed", "Automation stopped by user request.")
                try:
                    await page.close()
                except Exception:
                    pass
                try:
                    await browser.close()
                except Exception:
                    pass
                return {
                    "status": "cancelled",
                    "message": "Automation stopped by user.",
                    "application_id": application_id,
                    "detected_portal_type": portal_type if 'portal_type' in locals() else "unknown",
                    "filled_fields_count": filled_count,
                    "logs": logs
                }

            except Exception as e:

                log_step("Error", "failed", f"Automation execution failed: {str(e)}")
                if should_pause_for_review(False, PAUSE_BEFORE_SUBMIT):
                    try:
                        await page.bring_to_front()
                        await asyncio.sleep(REVIEW_PAUSE_SECONDS)
                    except Exception:
                        pass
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
        Deep Shadow DOM Form Element Scanner.
        Recursively pierces Shadow DOM trees and Light DOM to extract all interactive input fields.
        Extracts labels, placeholders, ids, names, group questions, and CSS selectors.
        """
        try:
            raw_fields = await page.evaluate("""() => {
                const EXCLUDED_TYPES = new Set(['hidden', 'submit', 'button', 'reset', 'image']);

                function scanNodes(root) {
                    let items = [];
                    const nodes = root.querySelectorAll('*');

                    nodes.forEach(node => {
                        const tag = node.tagName.toLowerCase();
                        const type = (node.getAttribute('type') || 'text').toLowerCase();
                        const role = node.getAttribute('role') || '';

                        if (['input', 'select', 'textarea'].includes(tag) || role === 'combobox' || role === 'listbox') {
                            if (!EXCLUDED_TYPES.has(type)) {
                                const rect = node.getBoundingClientRect();
                                if (rect.width > 0 && rect.height > 0 && getComputedStyle(node).visibility !== 'hidden') {
                                    const id = node.id || '';
                                    const name = node.name || node.getAttribute('name') || '';
                                    const placeholder = node.placeholder || node.getAttribute('placeholder') || '';
                                    const ariaLabel = node.getAttribute('aria-label') || '';
                                    const titleAttr = node.getAttribute('title') || '';
                                    const valueAttr = node.getAttribute('value') || '';

                                    // Effective type
                                    let effectiveType = type;
                                    if (role === 'combobox' || role === 'listbox') effectiveType = 'combobox';
                                    else if (tag === 'textarea' || tag === 'select') effectiveType = tag;

                                    // Label resolution
                                    let labelText = ariaLabel || placeholder || titleAttr;
                                    if (!labelText && id) {
                                        const lbl = document.querySelector(`label[for="${id}"]`);
                                        if (lbl) labelText = lbl.innerText.trim();
                                    }
                                    if (!labelText && node.parentElement) {
                                        labelText = node.parentElement.innerText.trim().slice(0, 120);
                                    }

                                    // Selector builder
                                    let selector = '';
                                    if (id) selector = `#${id}`;
                                    else if (name) selector = `[name="${name}"]`;
                                    else if (ariaLabel) selector = `[aria-label="${ariaLabel}"]`;
                                    else if (placeholder) selector = `[placeholder="${placeholder}"]`;

                                    // Group question resolution
                                    let groupQuestion = '';
                                    if (effectiveType === 'checkbox' || effectiveType === 'radio') {
                                        const fs = node.closest('fieldset');
                                        if (fs) {
                                            const lg = fs.querySelector('legend');
                                            if (lg) groupQuestion = lg.innerText.trim();
                                        }
                                        if (!groupQuestion) {
                                            const grp = node.closest('[role="group"]');
                                            if (grp) {
                                                const al = grp.getAttribute('aria-label');
                                                if (al) groupQuestion = al.trim();
                                            }
                                        }
                                    }

                                    items.push({
                                        tag,
                                        type: effectiveType,
                                        id,
                                        name,
                                        placeholder,
                                        label: labelText ? labelText.trim() : '',
                                        group_question: groupQuestion,
                                        option_value: valueAttr,
                                        selector,
                                        is_checked: node.checked || false,
                                    });
                                }
                            }
                        }

                        if (node.shadowRoot) {
                            items = items.concat(scanNodes(node.shadowRoot));
                        }
                    });

                    return items;
                }

                return scanNodes(document);
            }""")

            return raw_fields or []
        except Exception:
            return []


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
