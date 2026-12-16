import asyncio
from playwright.async_api import async_playwright

async def inspect_page_structure():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        url = "https://www.higheredjobs.com/search/details.cfm?JobCode=179534030"
        await page.goto(url, timeout=30000, wait_until="domcontentloaded")
        await asyncio.sleep(2)

        data = await page.evaluate("""() => {
            return {
                h1: Array.from(document.querySelectorAll('h1')).map(el => el.innerText.trim()),
                h2: Array.from(document.querySelectorAll('h2')).map(el => el.innerText.trim()),
                links: Array.from(document.querySelectorAll('a')).filter(a => (a.innerText || '').toLowerCase().includes('apply')).map(a => ({
                    text: a.innerText.trim(),
                    href: a.href,
                    className: a.className
                }))
            };
        }""")
        print("Page structure extracted:")
        print(data)
        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect_page_structure())
