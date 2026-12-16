"""
Greenhouse Strategy
===================
Handles Greenhouse ATS (boards.greenhouse.io).

Greenhouse quirks:
- Mostly single-page but has distinct sections: Basic Info, Work Authorization, Custom Questions
- "Additional Questions" block uses fieldsets with varying input types
- EEOC / Voluntary Disclosure section at the bottom (separate radio groups)
- LinkedIn / Resume upload widgets
"""

import asyncio
from typing import Callable, Dict, Any, List, Optional
from playwright.async_api import Page
from .base_strategy import BasePortalStrategy


class GreenhouseStrategy(BasePortalStrategy):
    portal_name = "Greenhouse"

    async def prepare(self, page: Page, log_cb: Callable) -> Page:
        page = await super().prepare(page, log_cb)
        # Wait for Greenhouse form to load
        try:
            await page.wait_for_selector("#application_form, form#application, .application-form", timeout=15000)
        except Exception:
            await asyncio.sleep(2)
        log_cb("Greenhouse", "in_progress", "Greenhouse application form detected and ready.")
        return page


    async def get_current_step_info(self, page: Page) -> Dict[str, Any]:
        """Greenhouse is mostly single-page; no wizard steps."""
        return {"current": "Application Form", "total": 1, "steps": ["Application Form"], "is_last_step": True}

    async def detect_errors(self, page: Page) -> List[str]:
        """Greenhouse highlights required fields in red with error messages."""
        try:
            errors = await page.evaluate("""() => {
                const msgs = [];
                document.querySelectorAll('.error-message, .invalid-feedback, .field_with_errors, span.error').forEach(el => {
                    const txt = el.innerText.trim();
                    if (txt) msgs.push(txt);
                });
                return [...new Set(msgs)];
            }""")
            return errors or []
        except Exception:
            return []

    async def find_submit_button(self, page: Page) -> Optional[Any]:
        """Greenhouse submit button."""
        for sel in [
            "#submit_app",
            "input[type='submit'][value='Submit Application']",
            "button:has-text('Submit Application')",
            "button[type='submit']",
        ]:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    return btn
            except Exception:
                pass
        return None

    async def post_fill_hook(self, page: Page, log_cb: Callable) -> None:
        """Scroll to bottom to ensure all sections are visible/triggered."""
        try:
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(0.5)
        except Exception:
            pass
