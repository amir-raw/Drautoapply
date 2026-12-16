import asyncio
from playwright.async_api import async_playwright

async def test_highered_search():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        search_url = "https://www.higheredjobs.com/search/advanced_action.cfm?Keyword=computer+science"
        print(f"Navigating to {search_url}...")
        try:
            await page.goto(search_url, timeout=30000, wait_until="domcontentloaded")
            await asyncio.sleep(2)
            title = await page.title()
            print(f"Page title: {title}")
            
            # Inspect job cards / listings
            job_rows = await page.query_selector_all(".js-item, .row, .record, .job-item, .item")
            print(f"Found {len(job_rows)} candidate rows")

            # Check links
            links = await page.evaluate("""() => {
                const results = [];
                const anchors = document.querySelectorAll('a[href*="details.cfm?JobCode="]');
                anchors.forEach(a => {
                    results.push({
                        text: a.innerText.trim(),
                        href: a.href,
                        parentText: a.parentElement ? a.parentElement.innerText.trim() : ''
                    });
                });
                return results;
            }""")
            print(f"Found {len(links)} job links with JobCode:")
            for l in links[:5]:
                print(l)

        except Exception as e:
            print(f"Error: {e}")
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(test_highered_search())
