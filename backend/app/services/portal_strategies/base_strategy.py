"""
Base Portal Strategy
====================
Abstract base class for all ATS portal strategies.
Provides default implementations for single-page generic forms.
Subclasses override specific methods for their portal's quirks.
"""

import asyncio
from typing import List, Dict, Any, Callable, Optional
from playwright.async_api import Page


class BasePortalStrategy:
    """Generic strategy — works on simple single-page forms."""

    portal_name: str = "Generic"

    async def prepare(self, page: Page, log_cb: Callable) -> Page:
        """
        Called once after page load, before field scanning.
        Dismisses cookie banners, checks for embedded form fields,
        and automatically locates/clicks 'Apply Now' / 'Apply' trigger buttons/links if needed.
        Returns the active Page instance (which may be a newly opened tab or navigated page).
        """
        # 1. Dismiss common cookie/consent banners
        dismiss_selectors = [
            "button:has-text('Accept')",
            "button:has-text('Accept All')",
            "button:has-text('I Agree')",
            "button:has-text('Got it')",
            "button:has-text('Close')",
            "[aria-label='Close']",
            "#onetrust-accept-btn-handler",
        ]
        for sel in dismiss_selectors:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    await btn.click()
                    await asyncio.sleep(0.5)
                    break
            except Exception:
                pass

        active_page = page

        # 2. Check if form fields are already present on current page
        fields_count = await self._count_form_inputs(active_page)
        if fields_count >= 2:
            log_cb("Form Detector", "completed", f"Detected {fields_count} active form field(s) on current page.")
            return active_page

        # 3. If no form fields are visible, look for 'Apply' / 'Apply Now' buttons or links (Light DOM + Shadow DOM)
        log_cb("Form Detector", "in_progress", f"Only {fields_count} form field(s) visible. Searching for 'Apply' button or application link...")

        apply_selectors = [
            "a:has-text('Apply for this job')",
            "button:has-text('Apply for this job')",
            "a:has-text('Apply for this position')",
            "button:has-text('Apply for this position')",
            "a:has-text('Apply for this role')",
            "button:has-text('Apply for this role')",
            "a:has-text('Apply Now')",
            "button:has-text('Apply Now')",
            "[role='button']:has-text('Apply Now')",
            "a:has-text('Start Application')",
            "button:has-text('Start Application')",
            "a:has-text('Apply Online')",
            "button:has-text('Apply Online')",
            "a:has-text('Apply')",
            "button:has-text('Apply')",
            "[role='button']:has-text('Apply')",
            "a[href*='#apply']",
            "a[href*='/apply']",
            "a[href*='lever.co']",
            "a[href*='greenhouse.io']",
            "a[href*='ashbyhq.com']",
            "a[href*='workday']",
            ".apply-btn",
            "#apply-button",
            "[data-qa*='apply']",
            "[class*='apply']",
        ]

        apply_btn = None
        for sel in apply_selectors:
            try:
                elem = await active_page.query_selector(sel)
                if elem and await elem.is_visible():
                    apply_btn = elem
                    log_cb("Form Detector", "in_progress", f"Found application trigger using selector '{sel}'.")
                    break
            except Exception:
                continue

        initial_pages_count = len(active_page.context.pages)

        if apply_btn:
            href = ""
            try:
                href = await active_page.evaluate("el => el.getAttribute('href') || ''", apply_btn)
            except Exception:
                pass

            try:
                await apply_btn.scroll_into_view_if_needed()
                await asyncio.sleep(0.3)
                await apply_btn.click()
                log_cb("Form Detector", "completed", f"Clicked 'Apply' trigger button/link (href: '{href or 'N/A'}').")
                await asyncio.sleep(2.5)
            except Exception as ce:
                log_cb("Form Detector", "in_progress", f"Click trigger notice: {ce}")

        else:
            # Fallback: Recursive Shadow DOM Piercing search for Apply trigger
            shadow_clicked = await active_page.evaluate("""() => {
                function findAndClickShadowApply(root) {
                    const nodes = root.querySelectorAll('*');
                    for (const node of nodes) {
                        const txt = node.innerText ? node.innerText.trim() : '';
                        const tag = node.tagName.toLowerCase();
                        const cls = typeof node.className === 'string' ? node.className : '';
                        const href = node.getAttribute('href') || node.getAttribute('data-href') || '';

                        const isMatch = (
                            (tag === 'button' || tag === 'a' || tag === 'div' || tag === 'span' || cls.includes('apply') || cls.includes('btn')) &&
                            (txt.toLowerCase().includes('apply') || txt.toLowerCase().includes('start application') || href.includes('apply'))
                        );

                        if (isMatch && txt.length > 0 && txt.length < 150) {
                            try {
                                node.scrollIntoView({ behavior: 'smooth', block: 'center' });
                                node.click();
                                return { success: true, text: txt, tag, cls, href };
                            } catch (e) {
                                return { success: false, error: String(e) };
                            }
                        }

                        if (node.shadowRoot) {
                            const res = findAndClickShadowApply(node.shadowRoot);
                            if (res && res.success) return res;
                        }
                    }
                    return null;
                }
                return findAndClickShadowApply(document);
            }""")

            if shadow_clicked and shadow_clicked.get("success"):
                log_cb("Form Detector", "completed",
                       f"Clicked Apply button inside Shadow DOM: '{shadow_clicked.get('text')}' (<{shadow_clicked.get('tag')}> class='{shadow_clicked.get('cls')}')")
                await asyncio.sleep(2.5)

        # Check if a new tab was opened
        if len(active_page.context.pages) > initial_pages_count:
            new_tab = active_page.context.pages[-1]
            await new_tab.bring_to_front()
            try:
                await new_tab.wait_for_load_state("domcontentloaded", timeout=10000)
            except Exception:
                pass
            log_cb("Form Detector", "completed", f"Switched to newly opened application tab: {new_tab.url}")
            active_page = new_tab

        # Wait for dynamic form elements or modal hydration
        try:
            await active_page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            await asyncio.sleep(2)

        new_count = await self._count_form_inputs(active_page)
        log_cb("Form Ready", "completed", f"Application page ready. Detected {new_count} field(s) on target form.")

        return active_page

    async def _count_form_inputs(self, page: Page) -> int:
        """Helper to count visible interactive form input elements (Light DOM + Shadow DOM)."""
        try:
            count = await page.evaluate("""() => {
                function countShadowInputs(root) {
                    let total = 0;
                    const nodes = root.querySelectorAll('*');
                    nodes.forEach(node => {
                        const tag = node.tagName.toLowerCase();
                        const type = node.getAttribute('type') || '';
                        if (['input', 'select', 'textarea'].includes(tag) || node.getAttribute('role') === 'combobox') {
                            if (type !== 'hidden') {
                                const rect = node.getBoundingClientRect();
                                if (rect.width > 0 && rect.height > 0 && getComputedStyle(node).visibility !== 'hidden') {
                                    total++;
                                }
                            }
                        }
                        if (node.shadowRoot) {
                            total += countShadowInputs(node.shadowRoot);
                        }
                    });
                    return total;
                }
                return countShadowInputs(document);
            }""")
            return int(count)
        except Exception:
            return 0



    async def navigate_to_next_step(self, page: Page, log_cb: Callable) -> bool:
        """
        For multi-step forms: click the 'Next'/'Continue' button.
        Returns True if navigation succeeded, False if no next step found.
        """
        next_selectors = [
            "button:has-text('Next')",
            "button:has-text('Continue')",
            "button:has-text('Save & Continue')",
            "button:has-text('Next Step')",
            "[data-automation-id='bottom-navigation-next-button']",
        ]
        for sel in next_selectors:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    await btn.click()
                    await asyncio.sleep(2)
                    log_cb("Step Navigation", "in_progress", f"Clicked Next/Continue ({sel})")
                    return True
            except Exception:
                pass
        return False

    async def get_current_step_info(self, page: Page) -> Dict[str, Any]:
        """Return current step number and total steps (if detectable)."""
        try:
            step_text = await page.evaluate("""() => {
                const indicators = document.querySelectorAll(
                    '.step-indicator, .progress-step, [data-step], .wizard-step, ' +
                    '[aria-label*="Step"], .stepper__step'
                );
                return Array.from(indicators).map(el => el.innerText.trim()).join(' | ');
            }""")
            return {"step_text": step_text, "is_last_step": False}
        except Exception:
            return {"step_text": "", "is_last_step": False}

    async def detect_errors(self, page: Page) -> List[str]:
        """Scan the page for validation error messages after a fill attempt."""
        try:
            errors = await page.evaluate("""() => {
                const errorSelectors = [
                    '.error-message', '.field-error', '[role="alert"]',
                    '.validation-error', '.has-error .help-block',
                    '[aria-invalid="true"] + *', '.alert-danger'
                ];
                const msgs = [];
                for (const sel of errorSelectors) {
                    document.querySelectorAll(sel).forEach(el => {
                        const txt = el.innerText.trim();
                        if (txt) msgs.push(txt);
                    });
                }
                return [...new Set(msgs)];
            }""")
            return errors or []
        except Exception:
            return []

    async def find_submit_button(self, page: Page) -> Optional[Any]:
        """Locate the final submission button."""
        submit_selectors = [
            "button[type='submit']",
            "input[type='submit']",
            "button:has-text('Submit')",
            "button:has-text('Submit Application')",
            "button:has-text('Apply')",
            "button:has-text('Apply Now')",
            "button:has-text('Send')",
            "a:has-text('Submit Application')",
        ]
        for sel in submit_selectors:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    return btn
            except Exception:
                pass
        return None

    async def post_fill_hook(self, page: Page, log_cb: Callable) -> None:
        """Called after all fields on a step are filled. Override for portal-specific actions."""
        pass

    def get_portal_name(self) -> str:
        return self.portal_name
