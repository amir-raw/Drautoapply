import asyncio
import sys

# Ensure UTF-8 output encoding for Windows terminal
sys.stdout.reconfigure(encoding='utf-8')

from playwright.async_api import async_playwright

async def inspect():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        print("Navigating to mindfort.ai...")
        try:
            await page.goto("https://www.mindfort.ai/careers?job_id=95701#roles", timeout=30000, wait_until="networkidle")
        except Exception as e:
            print(f"Goto note: {e}")
        await asyncio.sleep(4)

        title = await page.title()
        url = page.url
        print(f"Page Title: {title}")
        print(f"Final URL: {url}")

        # Dump all text on page
        text = await page.evaluate("() => document.body.innerText")
        print(f"Page text snippet (first 1000 chars):\n{text[:1000]}\n---")

        # Inspect all interactive elements containing Apply or job titles or buttons
        elements = await page.evaluate("""() => {
            const results = [];
            const all = document.querySelectorAll('a, button, [role="button"], div, span, li, section');
            all.forEach(el => {
                const txt = el.innerText ? el.innerText.trim() : '';
                const href = el.getAttribute('href') || el.getAttribute('data-href') || '';
                const id = el.id || '';
                const cls = typeof el.className === 'string' ? el.className : '';
                const tag = el.tagName.toLowerCase();

                if (txt.toLowerCase().includes('apply') || txt.toLowerCase().includes('role') || href.includes('apply') || href.includes('job') || href.includes('lever') || href.includes('greenhouse') || href.includes('ashby') || href.includes('workday') || href.includes('job_id') || id.includes('job') || cls.includes('job')) {
                    if (txt.length < 200 && txt.length > 2) {
                        const rect = el.getBoundingClientRect();
                        results.push({
                            tag, id, cls: cls.slice(0, 40), txt: txt.replace(/\\n/g, ' ').slice(0, 80), href,
                            visible: rect.width > 0 && rect.height > 0
                        });
                    }
                }
            });
            return results;
        }""")

        print(f"Found {len(elements)} matching element candidates:")
        for i, e in enumerate(elements[:40]):
            print(f" [{i}] <{e['tag']}> class='{e['cls']}' href='{e['href']}' text='{e['txt']}' visible={e['visible']}")

        # Check for iframes
        frames = page.frames
        print(f"\nTotal Frames: {len(frames)}")
        for f in frames:
            print(f"  Frame URL: {f.url}")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect())
