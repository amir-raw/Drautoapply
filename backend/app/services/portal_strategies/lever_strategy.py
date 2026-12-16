"""Lever Strategy — jobs.lever.co"""
import asyncio
from typing import Any, Callable, Optional
from playwright.async_api import Page
from .base_strategy import BasePortalStrategy


class LeverStrategy(BasePortalStrategy):
    portal_name = "Lever"

    async def prepare(self, page: Page, log_cb: Callable) -> Page:
        page = await super().prepare(page, log_cb)
        try:
            await page.wait_for_selector(".application-form, form[data-qa='lever-apply']", timeout=12000)
        except Exception:
            await asyncio.sleep(2)
        log_cb("Lever", "in_progress", "Lever application form ready.")
        return page


    async def find_submit_button(self, page: Page) -> Optional[Any]:
        for sel in [
            "button[type='submit']:has-text('Submit Application')",
            "button[data-qa='btn-submit']",
            "button[type='submit']",
        ]:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    return btn
            except Exception:
                pass
        return None


class ICIMSStrategy(BasePortalStrategy):
    portal_name = "iCIMS"

    async def prepare(self, page: Page, log_cb: Callable) -> Page:
        page = await super().prepare(page, log_cb)
        # iCIMS uses iframes extensively — wait for the main app iframe
        try:
            await page.wait_for_selector("iframe[src*='icims'], #iframeBody, .iCIMS_MainContent", timeout=15000)
            await asyncio.sleep(2)
        except Exception:
            await asyncio.sleep(3)
        log_cb("iCIMS", "in_progress", "iCIMS portal detected. Checking for iframe context.")
        return page

    async def navigate_to_next_step(self, page: Page, log_cb: Callable) -> bool:
        for sel in ["#next_button", "input[value='Next >']", "button:has-text('Next')"]:
            try:
                # Try in main frame first, then iframes
                for ctx in [page, *page.frames]:
                    btn = await ctx.query_selector(sel)
                    if btn and await btn.is_visible():
                        await btn.click()
                        await asyncio.sleep(2)
                        log_cb("iCIMS Step", "in_progress", "Navigated to next iCIMS step")
                        return True
            except Exception:
                continue
        return False
