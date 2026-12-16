import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')
from playwright.async_api import async_playwright

async def fetch_board():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        print("Navigating to https://jobs.ashbyhq.com/mindfort...")
        await page.goto("https://jobs.ashbyhq.com/mindfort", timeout=30000, wait_until="networkidle")
        await asyncio.sleep(3)

        title = await page.title()
        url = page.url
        text = await page.evaluate("() => document.body.innerText")

        print(f"Page Title: {title}")
        print(f"Final URL: {url}")
        print(f"Body text snippet:\n{text[:1500]}")

        links = await page.evaluate("""() => {
            const res = [];
            document.querySelectorAll('a').forEach(a => {
                res.push({ href: a.href, text: a.innerText.trim() });
            });
            return res;
        }""")

        print(f"\nAll Job Links on Ashby Board ({len(links)}):")
        for l in links:
            if 'ashbyhq.com/mindfort' in l['href']:
                print(f"  Href: {l['href']} | Text: '{l['text']}'")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(fetch_board())
