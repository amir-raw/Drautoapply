"""
Workday Strategy
================
Handles Workday's multi-step application wizard (myworkdayjobs.com).

Workday quirks:
- Multi-page wizard with 3–7 steps (My Information, My Experience, Application Questions, etc.)
- Custom comboboxes for Country, State, City, Degree using [data-automation-id] attributes
- Dynamic required field validation on Next click
- File uploads via specific Workday upload widgets
- "How Did You Hear About Us?" dropdowns
"""

import asyncio
from typing import Callable, Dict, Any, List, Optional
from playwright.async_api import Page
from .base_strategy import BasePortalStrategy


class WorkdayStrategy(BasePortalStrategy):
    portal_name = "Workday"

    # Workday uses data-automation-id as primary selectors
    NEXT_BTN = "[data-automation-id='bottom-navigation-next-button']"
    SAVE_CONTINUE = "[data-automation-id='saveContinueButton']"
    APPLY_BTN = "[data-automation-id='applyButton'], button:has-text('Apply')"

    async def prepare(self, page: Page, log_cb: Callable) -> Page:
        page = await super().prepare(page, log_cb)

        # Wait for Workday app shell to fully load
        try:
            await page.wait_for_selector("[data-automation-id='formContainer'], .wd-popup-content, main", timeout=15000)
        except Exception:
            pass
        await asyncio.sleep(2)

        # Click Workday-specific Apply button if super().prepare() didn't already open the wizard
        try:
            apply_btn = await page.query_selector("[data-automation-id='applyButton']")
            if apply_btn and await apply_btn.is_visible():
                await apply_btn.click()
                await asyncio.sleep(3)
                log_cb("Workday", "in_progress", "Clicked Apply button on Workday job posting.")
        except Exception:
            pass

        log_cb("Workday", "in_progress", "Workday portal prepared. Wizard ready.")
        return page


    async def navigate_to_next_step(self, page: Page, log_cb: Callable) -> bool:
        """Click Workday's Next button and wait for the next step to load."""
        for sel in [self.NEXT_BTN, self.SAVE_CONTINUE,
                    "button:has-text('Next')", "button:has-text('Save and Continue')"]:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    await btn.scroll_into_view_if_needed()
                    await btn.click()
                    # Wait for page transition
                    await asyncio.sleep(3)
                    try:
                        await page.wait_for_load_state("networkidle", timeout=10000)
                    except Exception:
                        await asyncio.sleep(2)
                    log_cb("Workday Step", "in_progress", f"Navigated to next wizard step via '{sel}'")
                    return True
            except Exception:
                continue
        return False

    async def get_current_step_info(self, page: Page) -> Dict[str, Any]:
        """Read Workday step indicator breadcrumb."""
        try:
            step_info = await page.evaluate("""() => {
                const active = document.querySelector(
                    '[data-automation-id="progressBarStep--selected"], ' +
                    '.progress-bar__step--selected, [aria-current="step"]'
                );
                const all_steps = document.querySelectorAll(
                    '[data-automation-id^="progressBarStep--"], .progress-bar__step'
                );
                const total = all_steps.length;
                const steps = Array.from(all_steps).map(el => el.innerText.trim());
                return { current: active ? active.innerText.trim() : '', total, steps };
            }""")
            # Detect if we're on the last step
            is_last = await self._is_last_step(page)
            return {**step_info, "is_last_step": is_last}
        except Exception:
            return {"current": "", "total": 0, "steps": [], "is_last_step": False}

    async def _is_last_step(self, page: Page) -> bool:
        """Detect if we're on the review/submit step."""
        try:
            submit_visible = await page.query_selector(
                "[data-automation-id='submit-application'], "
                "button:has-text('Submit'), [data-automation-id='bottom-navigation-footer-button']"
            )
            if submit_visible and await submit_visible.is_visible():
                return True
        except Exception:
            pass
        return False

    async def fill_workday_combobox(self, page: Page, automation_id: str, value: str, log_cb: Callable) -> bool:
        """
        Fill a Workday-specific combobox using data-automation-id.
        These use a custom dropdown that requires click + type + option select.
        """
        selector = f"[data-automation-id='{automation_id}']"
        try:
            elem = await page.query_selector(selector)
            if not elem:
                return False
            await elem.click()
            await asyncio.sleep(0.4)
            await elem.fill(value)
            await asyncio.sleep(0.8)
            # Wait for the suggestion list
            option = await page.query_selector(
                f"[data-automation-id='promptOption']:has-text('{value}'), "
                f"[role='option']:has-text('{value}')"
            )
            if option and await option.is_visible():
                await option.click()
                log_cb("Workday Combobox", "completed", f"Selected '{value}' in combobox '{automation_id}'")
                return True
            else:
                # Press Enter to accept the typed value
                await page.keyboard.press("Enter")
                return True
        except Exception as e:
            log_cb("Workday Combobox Warning", "in_progress", f"Combobox '{automation_id}' fill issue: {e}")
            return False

    async def find_submit_button(self, page: Page) -> Optional[Any]:
        """Workday-specific submit button."""
        for sel in [
            "[data-automation-id='bottom-navigation-footer-button']",
            "[data-automation-id='submit-application']",
            "button:has-text('Submit')",
            "button[type='submit']",
        ]:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    return btn
            except Exception:
                pass
        return None

    async def detect_errors(self, page: Page) -> List[str]:
        """Detect Workday validation errors."""
        try:
            errors = await page.evaluate("""() => {
                const msgs = [];
                document.querySelectorAll(
                    '[data-automation-id*="error"], .wd-field-error, [class*="error"] span'
                ).forEach(el => {
                    const txt = el.innerText.trim();
                    if (txt && txt.length < 200) msgs.push(txt);
                });
                return [...new Set(msgs)];
            }""")
            return errors or []
        except Exception:
            return []
