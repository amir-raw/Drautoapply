import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')
from playwright.async_api import async_playwright

async def check_ashby():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        print("Navigating to https://jobs.ashbyhq.com/mindfort/95701...")
        await page.goto("https://jobs.ashbyhq.com/mindfort/95701", timeout=30000, wait_until="networkidle")
        await asyncio.sleep(3)

        title = await page.title()
        url = page.url
        text = await page.evaluate("() => document.body.innerText")

        print(f"Page Title: {title}")
        print(f"Final URL: {url}")
        print(f"Body text snippet:\n{text[:1200]}")

        inputs = await page.evaluate("""() => {
            const list = [];
            document.querySelectorAll('input, select, textarea, button, a').forEach(el => {
                const tag = el.tagName.toLowerCase();
                const type = el.getAttribute('type') || '';
                const name = el.getAttribute('name') || '';
                const placeholder = el.getAttribute('placeholder') || '';
                const txt = el.innerText ? el.innerText.trim() : '';
                const href = el.getAttribute('href') || '';
                if (el.offsetWidth > 0 && el.offsetHeight > 0) {
                    list.push({ tag, type, name, placeholder, txt: txt.slice(0, 60), href });
                }
            });
            return list;
        }""")

        print(f"\nVisible inputs / buttons ({len(inputs)} items):")
        for inp in inputs[:30]:
            print(f"  <{inp['tag']} type='{inp['type']}'> name='{inp['name']}' placeholder='{inp['placeholder']}' text='{inp['txt']}' href='{inp['href']}'")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(check_ashby())
