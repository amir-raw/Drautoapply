import asyncio
from playwright.async_api import async_playwright

async def inspect_raw_html():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        # Use a URL from the search result list
        url = "https://www.higheredjobs.com/search/details.cfm?JobCode=179534030&Title=Assistant%2FAssociate%20Professor%20of%20PA%20Studies%2C%20Non%2DTenure%2FTenure%20Track"
        resp = await page.goto(url, timeout=30000, wait_until="networkidle")
        print("Status:", resp.status if resp else "None")
        print("Current URL:", page.url)
        title = await page.title()
        print("Title:", title)
        
        # Check text
        body_text = await page.inner_text("body")
        print("Body text preview (first 500 chars):")
        print(body_text[:500])
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect_raw_html())
