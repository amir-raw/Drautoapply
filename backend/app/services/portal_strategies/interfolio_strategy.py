"""
Interfolio Strategy — Academic Dossier and Faculty Application Playbook.
Handles apply.interfolio.com job postings, dossier attachment steps, and reference letter configurations.
"""
import asyncio
from typing import List, Dict, Any, Callable, Optional
from playwright.async_api import Page
from .base_strategy import BasePortalStrategy


class InterfolioStrategy(BasePortalStrategy):
    portal_name: str = "Interfolio"

    async def prepare(self, page: Page, log_cb: Callable) -> Page:
        """Locate 'Apply Now' button on Interfolio position description."""
        log_cb("Interfolio Init", "in_progress", "Preparing Interfolio academic dossier portal...")
        active_page = await super().prepare(page, log_cb)

        # Interfolio main action trigger
        interfolio_triggers = [
            "button:has-text('Apply Now')",
            "a:has-text('Apply Now')",
            "button:has-text('Submit Application')",
            "a:has-text('Apply to Position')",
            "[data-qa='apply-now-button']"
        ]
        for sel in interfolio_triggers:
            try:
                el = await active_page.query_selector(sel)
                if el and await el.is_visible():
                    await el.click()
                    await asyncio.sleep(2)
                    log_cb("Interfolio Trigger", "completed", f"Clicked Interfolio apply trigger ({sel})")
                    break
            except Exception:
                continue

        return active_page

    async def navigate_to_next_step(self, page: Page, log_cb: Callable) -> bool:
        """Interfolio multi-step progression."""
        next_selectors = [
            "button:has-text('Save & Continue')",
            "button:has-text('Continue')",
            "button:has-text('Next')",
            "button:has-text('Save & Next')",
            "[data-qa='continue-button']",
            "[data-qa='save-and-continue']"
        ]
        for sel in next_selectors:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    await btn.scroll_into_view_if_needed()
                    await asyncio.sleep(0.3)
                    await btn.click()
                    log_cb("Interfolio Navigation", "in_progress", f"Clicked '{sel}' to progress application.")
                    await asyncio.sleep(2)
                    return True
            except Exception:
                pass
        return False

    async def find_submit_button(self, page: Page) -> Optional[Any]:
        """Locate Interfolio submission review button."""
        submit_selectors = [
            "button:has-text('Submit Application')",
            "button:has-text('Submit Deliverables')",
            "button:has-text('Confirm & Submit')",
            "button[type='submit']"
        ]
        for sel in submit_selectors:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    return btn
            except Exception:
                pass
        return await super().find_submit_button(page)
