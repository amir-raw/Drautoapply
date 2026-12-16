"""
PeopleAdmin / PageUp Strategy — Academic ATS navigation playbook.
Used extensively by US and global public/private higher education institutions.
Handles multi-section academic forms (Personal Info, Education, References, Document Attachments, EEO).
"""
import asyncio
from typing import List, Dict, Any, Callable, Optional
from playwright.async_api import Page
from .base_strategy import BasePortalStrategy


class PeopleAdminStrategy(BasePortalStrategy):
    portal_name: str = "PeopleAdmin / PageUp"

    async def prepare(self, page: Page, log_cb: Callable) -> Page:
        """Dismiss banners and locate 'Apply for this Job' or 'Begin Application' button."""
        log_cb("PeopleAdmin Init", "in_progress", "Preparing academic portal application page...")
        active_page = await super().prepare(page, log_cb)

        # PeopleAdmin often has an explicit 'Apply for this Job' link/button at the top or bottom of posting
        apply_triggers = [
            "a:has-text('Apply for this Job')",
            "button:has-text('Apply for this Job')",
            "a:has-text('Apply Now')",
            "a:has-text('Apply for this Position')",
            "a[href*='/postings/']",
            "a[href*='/application/']",
            "a.apply-link",
            "input[value*='Apply']"
        ]
        for sel in apply_triggers:
            try:
                el = await active_page.query_selector(sel)
                if el and await el.is_visible():
                    await el.click()
                    await asyncio.sleep(2)
                    log_cb("PeopleAdmin Trigger", "completed", f"Clicked academic apply link ({sel})")
                    break
            except Exception:
                continue

        return active_page

    async def navigate_to_next_step(self, page: Page, log_cb: Callable) -> bool:
        """PeopleAdmin and PageUp multi-page section navigation."""
        next_selectors = [
            "input[value*='Save and Continue']",
            "input[value*='Save & Continue']",
            "button:has-text('Save & Continue')",
            "button:has-text('Save and Continue')",
            "button:has-text('Next Section')",
            "button:has-text('Next Step')",
            "button:has-text('Next')",
            "button:has-text('Continue')",
            "a:has-text('Next Section')",
            "a:has-text('Next')",
            "input[name='commit']",
            "input[type='submit'][value*='Next']",
            "input[type='submit'][value*='Save']"
        ]
        for sel in next_selectors:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    await btn.scroll_into_view_if_needed()
                    await asyncio.sleep(0.3)
                    await btn.click()
                    log_cb("PeopleAdmin Navigation", "in_progress", f"Clicked '{sel}' to advance academic application section.")
                    await asyncio.sleep(2.5)
                    return True
            except Exception:
                pass
        return False

    async def get_current_step_info(self, page: Page) -> Dict[str, Any]:
        """Detect academic wizard sections (e.g. Personal Info, Education, References, Documents)."""
        try:
            step_text = await page.evaluate("""() => {
                const navItems = Array.from(document.querySelectorAll(
                    '.nav-tabs li, .wizard-steps li, .section-nav a, .breadcrumbs li, .form-steps li'
                )).map(el => el.innerText.trim()).filter(Boolean);
                return navItems.join(' -> ');
            }""")
            return {"step_text": step_text, "is_last_step": False}
        except Exception:
            return {"step_text": "", "is_last_step": False}

    async def find_submit_button(self, page: Page) -> Optional[Any]:
        """Locate academic submission / certify button."""
        submit_selectors = [
            "input[value*='Certify and Submit']",
            "input[value*='Submit Application']",
            "button:has-text('Certify and Submit')",
            "button:has-text('Submit Application')",
            "button:has-text('Submit')",
            "input[type='submit'][value*='Submit']"
        ]
        for sel in submit_selectors:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    return btn
            except Exception:
                pass
        return await super().find_submit_button(page)
