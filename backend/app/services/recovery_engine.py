"""
Recovery Engine — Adaptive Fill Hierarchy
==========================================
Provides a 6-level recovery hierarchy for filling any form field, regardless
of the underlying framework (React, Vue, Angular, plain HTML).

Level 1: Direct page.fill() / page.check() / page.select_option()
Level 2: Scroll into view → wait 1s → retry direct fill
Level 3: JS-based value injection + React/Vue synthetic event dispatch
Level 4: Click → triple-select-all → type char-by-char
Level 5: Tab-focus navigation → type
Level 6: Log as manual_required (human intervention needed)

Also handles:
- <iframe> context switching
- Shadow DOM piercing via Playwright locator with shadowRoot
"""

import asyncio
from typing import Any, Optional, Callable
from playwright.async_api import Page, Frame, ElementHandle


class RecoveryEngine:
    """Stateless adaptive fill engine. Pass in a Playwright Page and field metadata."""

    MAX_LEVEL = 6

    async def fill_with_recovery(
        self,
        page: Page,
        selector: str,
        value: Any,
        field_type: str,
        log_cb: Optional[Callable] = None,
        label: str = "",
        name: str = "",
    ) -> dict:
        """
        Attempt to fill a form field using up to 6 recovery levels.

        Returns:
            dict with keys: success (bool), recovery_level (int), message (str)
        """
        hint = label or selector
        context = await self._resolve_context(page, selector)

        for level in range(1, self.MAX_LEVEL + 1):
            try:
                if level == 1:
                    result = await self._level1_direct(context, selector, value, field_type)
                elif level == 2:
                    result = await self._level2_scroll_retry(context, selector, value, field_type)
                elif level == 3:
                    result = await self._level3_js_inject(context, selector, value, field_type)
                elif level == 4:
                    result = await self._level4_click_type(context, selector, value, field_type)
                elif level == 5:
                    result = await self._level5_tab_type(page, context, selector, value)
                else:
                    # Level 6: mark as manual_required
                    if log_cb:
                        log_cb("Manual Required", "paused_for_review",
                               f"Field '{hint}' could not be auto-filled after {self.MAX_LEVEL - 1} recovery attempts. Human input needed.")
                    return {"success": False, "recovery_level": 6, "message": "manual_required"}

                if result:
                    if log_cb and level > 1:
                        log_cb("Recovery", "completed",
                               f"Field '{hint}' filled successfully at recovery level {level}.")
                    return {"success": True, "recovery_level": level, "message": "ok"}

            except Exception as e:
                if log_cb and level < self.MAX_LEVEL:
                    log_cb("Recovery Attempt", "in_progress",
                           f"Level {level} failed for '{hint}': {e}. Trying level {level + 1}…")
                continue

        return {"success": False, "recovery_level": self.MAX_LEVEL, "message": "all_levels_failed"}

    # ──────────────────────────────────────────────────────────────────────────
    # Context resolution: iframe + shadow DOM
    # ──────────────────────────────────────────────────────────────────────────

    async def _resolve_context(self, page: Page, selector: str):
        """
        Returns the correct Playwright context (Page or Frame) for a given selector.
        Searches all iframes if element not found on the main frame.
        """
        try:
            elem = await page.query_selector(selector)
            if elem:
                return page
        except Exception:
            pass

        # Search inside iframes
        for frame in page.frames:
            if frame == page.main_frame:
                continue
            try:
                elem = await frame.query_selector(selector)
                if elem:
                    return frame
            except Exception:
                continue

        return page  # fallback to main page

    # ──────────────────────────────────────────────────────────────────────────
    # Level 1: Direct Playwright API call
    # ──────────────────────────────────────────────────────────────────────────

    async def _level1_direct(self, ctx, selector: str, value: Any, field_type: str) -> bool:
        if field_type == "checkbox":
            elem = await ctx.query_selector(selector)
            if not elem:
                return False
            should_check = value if isinstance(value, bool) else str(value).lower() in ["yes", "true", "1", "on"]
            if should_check:
                await elem.check()
            else:
                await elem.uncheck()
            return True

        elif field_type == "select":
            str_val = str(value)
            filled = False
            try:
                await ctx.select_option(selector, label=str_val)
                filled = True
            except Exception:
                pass
            if not filled:
                try:
                    await ctx.select_option(selector, value=str_val)
                    filled = True
                except Exception:
                    pass
            if not filled:
                # Partial match via JS
                matched = await ctx.evaluate("""
                    ([sel, target]) => {
                        const el = document.querySelector(sel);
                        if (!el) return null;
                        const lc = target.toLowerCase();
                        for (const opt of el.options) {
                            if (opt.text.toLowerCase().includes(lc) || opt.value.toLowerCase().includes(lc))
                                return opt.value;
                        }
                        return null;
                    }
                """, [selector, str_val])
                if matched is not None:
                    await ctx.select_option(selector, value=matched)
                    filled = True
            return filled

        elif field_type == "radio":
            str_val = str(value)
            # Try direct value= match
            radio = await ctx.query_selector(f"{selector}[value='{str_val}']")
            if radio and await radio.is_visible():
                await radio.check()
                return True
            return False

        elif field_type in ("file", "file_upload"):
            import os
            if os.path.exists(str(value)):
                await ctx.set_input_files(selector, str(value))
                return True
            return False

        elif field_type == "combobox":
            str_val = str(value)
            elem = await ctx.query_selector(selector)
            if elem and await elem.is_visible():
                await elem.click()
                await asyncio.sleep(0.4)
                await elem.fill(str_val)
                await asyncio.sleep(0.7)
                option = await ctx.query_selector(
                    f"[role='option']:has-text('{str_val}'), "
                    f"li:has-text('{str_val}'), "
                    f".dropdown-item:has-text('{str_val}')"
                )
                if option and await option.is_visible():
                    await option.click()
                else:
                    await ctx.keyboard.press("ArrowDown")
                    await asyncio.sleep(0.2)
                    await ctx.keyboard.press("Enter")
                return True
            return False

        else:
            # text, textarea, email, tel, url, number, date, search
            await ctx.fill(selector, str(value))
            return True

    # ──────────────────────────────────────────────────────────────────────────
    # Level 2: Scroll into view → 1s wait → retry direct fill
    # ──────────────────────────────────────────────────────────────────────────

    async def _level2_scroll_retry(self, ctx, selector: str, value: Any, field_type: str) -> bool:
        elem = await ctx.query_selector(selector)
        if elem:
            await elem.scroll_into_view_if_needed()
            await asyncio.sleep(1.0)
        return await self._level1_direct(ctx, selector, value, field_type)

    # ──────────────────────────────────────────────────────────────────────────
    # Level 3: JS DOM value injection with synthetic React/Vue events
    # ──────────────────────────────────────────────────────────────────────────

    _FIND_IN_SHADOW_JS = """
        function findInShadow(root, selector) {
            try {
                const direct = root.querySelector(selector);
                if (direct) return direct;
            } catch (e) {}
            const nodes = root.querySelectorAll('*');
            for (const node of nodes) {
                if (node.shadowRoot) {
                    const found = findInShadow(node.shadowRoot, selector);
                    if (found) return found;
                }
            }
            return null;
        }
    """

    async def _level3_js_inject(self, ctx, selector: str, value: Any, field_type: str) -> bool:
        str_val = str(value)
        if field_type == "checkbox":
            should_check = value if isinstance(value, bool) else str_val.lower() in ["yes", "true", "1", "on"]
            result = await ctx.evaluate(f"""
                ([sel, check]) => {{
                    {self._FIND_IN_SHADOW_JS}
                    const el = findInShadow(document, sel);
                    if (!el) return false;
                    const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
                        window.HTMLInputElement.prototype, 'checked').set;
                    if (nativeInputValueSetter) {{
                        nativeInputValueSetter.call(el, check);
                    }} else {{
                        el.checked = check;
                    }}
                    el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    el.dispatchEvent(new Event('click', {{ bubbles: true }}));
                    return true;
                }}
            """, [selector, should_check])
            return bool(result)

        elif field_type == "select":
            result = await ctx.evaluate(f"""
                ([sel, val]) => {{
                    {self._FIND_IN_SHADOW_JS}
                    const el = findInShadow(document, sel);
                    if (!el || !el.options) return false;
                    const lc = val.toLowerCase();
                    for (const opt of el.options) {{
                        if (opt.text.toLowerCase().includes(lc) || opt.value.toLowerCase() === lc) {{
                            el.value = opt.value;
                            el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                            return true;
                        }}
                    }}
                    return false;
                }}
            """, [selector, str_val])
            return bool(result)

        else:
            # React/Vue controlled text/textarea input: use native value setter across Light + Shadow DOM
            result = await ctx.evaluate(f"""
                ([sel, val]) => {{
                    {self._FIND_IN_SHADOW_JS}
                    const el = findInShadow(document, sel);
                    if (!el) return false;
                    const proto = el.tagName === 'TEXTAREA'
                        ? window.HTMLTextAreaElement.prototype
                        : window.HTMLInputElement.prototype;
                    const nativeInputValueSetter = Object.getOwnPropertyDescriptor(proto, 'value');
                    if (nativeInputValueSetter && nativeInputValueSetter.set) {{
                        nativeInputValueSetter.set.call(el, val);
                    }} else {{
                        el.value = val;
                    }}
                    el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                    el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    el.dispatchEvent(new KeyboardEvent('keydown', {{ bubbles: true }}));
                    el.dispatchEvent(new KeyboardEvent('keyup', {{ bubbles: true }}));
                    return el.value === val || (el.textContent && el.textContent.includes(val));
                }}
            """, [selector, str_val])
            return bool(result)


    # ──────────────────────────────────────────────────────────────────────────
    # Level 4: Click → triple-click select-all → type char by char
    # ──────────────────────────────────────────────────────────────────────────

    async def _level4_click_type(self, ctx, selector: str, value: Any, field_type: str) -> bool:
        if field_type in ["checkbox", "radio", "select", "file", "file_upload"]:
            return False  # these don't benefit from char-by-char typing
        str_val = str(value)
        elem = await ctx.query_selector(selector)
        if not elem:
            return False
        await elem.click(click_count=3)  # triple-click to select all existing text
        await asyncio.sleep(0.2)
        await ctx.keyboard.press("Delete")
        await asyncio.sleep(0.1)
        for ch in str_val:
            await ctx.keyboard.type(ch, delay=20)
        await asyncio.sleep(0.3)
        # Verify
        filled_val = await ctx.evaluate("el => el.value || el.innerText", elem)
        return str_val in str(filled_val)

    # ──────────────────────────────────────────────────────────────────────────
    # Level 5: Tab-focus navigation → type
    # ──────────────────────────────────────────────────────────────────────────

    async def _level5_tab_type(self, page: Page, ctx, selector: str, value: Any) -> bool:
        str_val = str(value)
        elem = await ctx.query_selector(selector)
        if not elem:
            return False
        box = await elem.bounding_box()
        if not box:
            return False
        await page.mouse.click(max(0, box["x"] - 5), box["y"])
        await asyncio.sleep(0.2)
        reached = False
        for _ in range(5):
            await page.keyboard.press("Tab")
            await asyncio.sleep(0.1)
            if await ctx.evaluate("el => document.activeElement === el", elem):
                reached = True
                break
        if not reached:
            return False
        await page.keyboard.type(str_val, delay=30)
        return True
