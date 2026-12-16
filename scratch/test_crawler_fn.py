import asyncio
import urllib.parse
from playwright.async_api import async_playwright

async def _crawl_higheredjobs_test(query: str, location: str = "Remote", limit: int = 5):
    results = []
    query_encoded = urllib.parse.quote_plus(query)
    search_url = f"https://www.higheredjobs.com/search/advanced_action.cfm?Keyword={query_encoded}"
    print(f"Navigating to HigherEdJobs: {search_url}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        try:
            await page.goto(search_url, timeout=30000, wait_until="domcontentloaded")
            await asyncio.sleep(2)

            # Dismiss cookie banner
            try:
                banner_btn = await page.query_selector("#onetrust-accept-btn-handler, button:has-text('I understand'), button:has-text('Accept')")
                if banner_btn and await banner_btn.is_visible():
                    await banner_btn.click()
                    await asyncio.sleep(1)
            except Exception:
                pass

            # Wait for search results container
            try:
                await page.wait_for_selector('a[href*="details.cfm?JobCode="]', timeout=8000)
            except Exception as e:
                print("Wait selector info:", e)

            # Extract job links & metadata
            extracted = await page.evaluate("""() => {
                const arr = [];
                const anchors = document.querySelectorAll('a[href*="details.cfm?JobCode="]');
                anchors.forEach(a => {
                    const title = a.innerText.trim();
                    if (!title) return;
                    
                    let company = 'University / College';
                    let loc = 'USA';
                    
                    const parent = a.closest('.row') || a.parentElement;
                    if (parent) {
                        const lines = parent.innerText.split('\\n').map(l => l.trim()).filter(Boolean);
                        const idx = lines.indexOf(title);
                        if (idx !== -1 && lines.length > idx + 1) {
                            company = lines[idx + 1];
                        }
                        if (idx !== -1 && lines.length > idx + 2) {
                            loc = lines[idx + 2];
                        }
                    }
                    
                    arr.push({
                        title: title,
                        company: company,
                        location: loc,
                        url: a.href,
                        source: "higheredjobs"
                    });
                });
                return arr;
            }""")

            seen_urls = set()
            for item in extracted:
                if item["url"] not in seen_urls:
                    seen_urls.add(item["url"])
                    item["job_type"] = "academic"
                    results.append(item)
                    if len(results) >= limit:
                        break

        except Exception as e:
            print("Crawl exception:", e)
        finally:
            await browser.close()

    return results

if __name__ == "__main__":
    jobs = asyncio.run(_crawl_higheredjobs_test("Data Science", limit=5))
    print(f"Retrieved {len(jobs)} jobs:")
    for j in jobs:
        print(f"✨ {j['title']} | {j['company']} | {j['location']} | {j['url']}")
