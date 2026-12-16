import asyncio
from playwright.async_api import async_playwright

async def test_detail_page():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        url = "https://www.higheredjobs.com/search/details.cfm?JobCode=179534030"
        print(f"Navigating to {url}...")
        try:
            await page.goto(url, timeout=30000, wait_until="domcontentloaded")
            await asyncio.sleep(2)
            
            # Find apply buttons/links
            apply_links = await page.evaluate("""() => {
                const links = [];
                const anchors = document.querySelectorAll('a');
                anchors.forEach(a => {
                    const txt = a.innerText.trim();
                    const href = a.href || '';
                    if (txt.toLowerCase().includes('apply') || href.toLowerCase().includes('apply') || href.includes('click.cfm') || a.id.includes('apply') || a.className.includes('apply')) {
                        links.push({
                            text: txt,
                            href: href,
                            id: a.id,
                            className: a.className
                        });
                    }
                });
                return links;
            }""")
            print(f"Found {len(apply_links)} apply link elements:")
            for l in apply_links:
                print(l)

        except Exception as e:
            print(f"Error: {e}")
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(test_detail_page())
