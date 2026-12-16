import asyncio
import sys

sys.stdout.reconfigure(encoding='utf-8')
from playwright.async_api import async_playwright

async def inspect2():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        print("Navigating to mindfort.ai...")
        await page.goto("https://www.mindfort.ai/careers?job_id=95701#roles", timeout=30000, wait_until="networkidle")
        await asyncio.sleep(3)

        # Scroll down to #roles or click 'View Open Roles'
        print("Clicking 'View Open Roles' or scrolling to #roles...")
        view_roles_btn = await page.query_selector("a[href='#roles']")
        if view_roles_btn:
            await view_roles_btn.click()
            await asyncio.sleep(3)

        # Dump full page text or HTML around #roles or job listings
        roles_html = await page.evaluate("""() => {
            const el = document.querySelector('#roles') || document.body;
            return el.outerHTML;
        }""")

        print(f"HTML Length: {len(roles_html)}")

        # Search for any links, clickable elements, buttons, or custom components on the page
        all_links = await page.evaluate("""() => {
            const list = [];
            document.querySelectorAll('a, button, [role="button"], iframe, script').forEach(el => {
                const href = el.getAttribute('href') || el.getAttribute('src') || el.getAttribute('data-ashby-job-id') || el.getAttribute('data-job-id') || '';
                const txt = el.innerText ? el.innerText.trim().replace(/\\n/g, ' ') : '';
                const tag = el.tagName.toLowerCase();
                if (href || txt) {
                    list.push({ tag, href, txt: txt.slice(0, 100) });
                }
            });
            return list;
        }""")

        print(f"\nAll links/buttons/scripts ({len(all_links)} items):")
        for item in all_links:
            if any(k in item['href'].lower() or k in item['txt'].lower() for k in ['ashby', 'lever', 'greenhouse', 'apply', 'job', 'role', 'engineer', 'security', 'founding', 'member']):
                print(f"  <{item['tag']}> href='{item['href']}' text='{item['txt']}'")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect2())
