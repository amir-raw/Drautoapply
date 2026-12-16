import asyncio
import urllib.parse
from playwright.async_api import async_playwright

async def test_search_extractor():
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
        
        jobs = await page.evaluate("""() => {
            const results = [];
            // Each job row has a link with details.cfm?JobCode=
            const titleLinks = Array.from(document.querySelectorAll('a[href*="details.cfm?JobCode="]'));
            
            titleLinks.forEach(link => {
                const title = link.innerText.trim();
                if (!title) return;
                
                const href = link.href;
                // Walk up to find container
                let container = link.closest('.js-item') || link.closest('.row') || link.parentElement;
                let company = 'University / College';
                let location = 'USA';
                
                if (container) {
                    const textLines = container.innerText.split('\\n').map(l => l.trim()).filter(l => l.length > 0);
                    // Usually: [Title, Institution, Location, ...]
                    const titleIdx = textLines.findIndex(t => t.toLowerCase() === title.toLowerCase());
                    if (titleIdx !== -1 && textLines.length > titleIdx + 1) {
                        company = textLines[titleIdx + 1];
                    }
                    if (titleIdx !== -1 && textLines.length > titleIdx + 2) {
                        location = textLines[titleIdx + 2];
                    }
                }
                
                results.push({
                    title: title,
                    company: company,
                    location: location,
                    url: href,
                    source: "higheredjobs"
                });
            });
            return results;
        }""")
        
        print(f"Extracted {len(jobs)} jobs from search:")
        for j in jobs[:5]:
            print(f"📌 {j['title']} | {j['company']} | {j['location']} | {j['url']}")
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(test_search_extractor())
