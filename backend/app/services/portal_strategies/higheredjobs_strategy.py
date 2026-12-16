"""
HigherEdJobs Bridge Strategy — Navigates from HigherEdJobs posting through external redirects into university ATS.
"""
import asyncio
from typing import Callable
from playwright.async_api import Page
from .base_strategy import BasePortalStrategy


class HigherEdJobsStrategy(BasePortalStrategy):
    portal_name: str = "HigherEdJobs Bridge"

    async def prepare(self, page: Page, log_cb: Callable) -> Page:
        """
        Extracts and follows the 'Apply on Institution's Site' or 'Apply through HigherEdJobs'
        redirect button on HigherEdJobs.com.
        """
        log_cb("HigherEdJobs Bridge", "in_progress", "Analyzing HigherEdJobs listing and resolving target institution portal...")
        active_page = page

        # Dismiss cookie modal if present
        try:
            banner_btn = await active_page.query_selector("#onetrust-accept-btn-handler, button:has-text('I understand'), button:has-text('Accept')")
            if banner_btn and await banner_btn.is_visible():
                await banner_btn.click()
                await asyncio.sleep(1)
        except Exception:
            pass

        # Look for the apply action button
        apply_selectors = [
            "a:has-text('Apply through HigherEdJobs')",
            "a:has-text('Apply on Institution')",
            "a:has-text('Apply Online')",
            "a.btn-green",
            "a[href*='chooseNextStep']",
            "a[href*='click.cfm']",
            "a.btn:has-text('Apply')",
            "button:has-text('Apply')"
        ]

        apply_btn = None
        for sel in apply_selectors:
            try:
                el = await active_page.query_selector(sel)
                if el and await el.is_visible():
                    apply_btn = el
                    log_cb("HigherEdJobs Bridge", "in_progress", f"Found application button via selector '{sel}'")
                    break
            except Exception:
                continue

        if apply_btn:
            initial_count = len(active_page.context.pages)
            try:
                await apply_btn.scroll_into_view_if_needed()
                await asyncio.sleep(0.3)
                await apply_btn.click()
                log_cb("HigherEdJobs Bridge", "completed", "Clicked HigherEdJobs apply button, resolving destination portal...")
                await asyncio.sleep(3)
            except Exception as ce:
                log_cb("HigherEdJobs Notice", "in_progress", f"Apply button click notice: {ce}")

            # Check if opened a new tab
            if len(active_page.context.pages) > initial_count:
                new_tab = active_page.context.pages[-1]
                await new_tab.bring_to_front()
                try:
                    await new_tab.wait_for_load_state("domcontentloaded", timeout=10000)
                except Exception:
                    pass
                log_cb("HigherEdJobs Bridge", "completed", f"Switched to university destination portal: {new_tab.url}")
                active_page = new_tab

        # Now pass to standard preparation on destination page
        return await super().prepare(active_page, log_cb)
