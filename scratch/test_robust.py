import asyncio
import urllib.parse
from playwright.async_api import async_playwright

async def test_highered_robust():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            locale="en-US"
        )
        page = await context.new_page()
        query = "Data Science"
        url = f"https://www.higheredjobs.com/search/advanced_action.cfm?Keyword={urllib.parse.quote_plus(query)}"
        print(f"Navigating to {url}...")
        try:
            resp = await page.goto(url, timeout=30000, wait_until="commit")
            await page.wait_for_load_state("load", timeout=15000)
            await asyncio.sleep(2)

            banner_btn = await page.query_selector("#onetrust-accept-btn-handler, button:has-text('I understand'), button:has-text('Accept')")
            if banner_btn and await banner_btn.is_visible():
                await banner_btn.click()
                await asyncio.sleep(1)

            cards = await page.evaluate("""() => {
                const arr = [];
                const anchors = document.querySelectorAll('a[href*="details.cfm?JobCode="]');
                anchors.forEach(a => {
                    const text = a.innerText.trim();
                    if (text) {
                        let company = 'University / College';
                        let loc = 'USA';
                        const parent = a.closest('.row') || a.parentElement;
                        if (parent) {
                            const lines = parent.innerText.split('\\n').map(l => l.trim()).filter(Boolean);
                            const idx = lines.indexOf(text);
                            if (idx !== -1 && lines.length > idx + 1) company = lines[idx + 1];
                            if (idx !== -1 && lines.length > idx + 2) loc = lines[idx + 2];
                        }
                        arr.push({ title: text, company, location: loc, href: a.href });
                    }
                });
                return arr;
            }""")
            print(f"Extracted {len(cards)} jobs:")
            for l in cards[:5]:
                print(f"-> {l}")

        except Exception as e:
            print("Error:", e)
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(test_highered_robust())
