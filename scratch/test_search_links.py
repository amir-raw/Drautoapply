import asyncio
import urllib.parse
from playwright.async_api import async_playwright

async def test_search_links():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        query = "computer science"
        search_url = f"https://www.higheredjobs.com/search/advanced_action.cfm?Keyword={urllib.parse.quote(query)}"
        await page.goto(search_url, timeout=30000, wait_until="domcontentloaded")
        await asyncio.sleep(2)
        
        links = await page.evaluate("""() => {
            return Array.from(document.querySelectorAll('a'))
                .map(a => ({ text: a.innerText.trim(), href: a.href }))
                .filter(a => a.href.includes('details.cfm'));
        }""")
        print(f"Total matching details.cfm: {len(links)}")
        for l in links[:5]:
            print(l)
        await browser.close()

if __name__ == "__main__":
    asyncio.run(test_search_links())
