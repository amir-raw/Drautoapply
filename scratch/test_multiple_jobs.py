import asyncio
from playwright.async_api import async_playwright

async def test_multiple_jobs():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        
        job_codes = ["179526666", "179527165", "179527160"]
        for jc in job_codes:
            url = f"https://www.higheredjobs.com/search/details.cfm?JobCode={jc}"
            print(f"\n--- Checking {url} ---")
            await page.goto(url, timeout=30000, wait_until="domcontentloaded")
            await asyncio.sleep(1.5)
            
            info = await page.evaluate("""() => {
                const title = document.querySelector('h1')?.innerText?.trim() || '';
                const inst = document.querySelector('.ins-name, h2, .institution')?.innerText?.trim() || '';
                
                // Find all candidate links
                let applyText = 'None';
                let applyHref = 'None';
                const anchors = Array.from(document.querySelectorAll('a'));
                const btn = anchors.find(a => {
                    const txt = (a.innerText || '').toLowerCase();
                    const href = (a.href || '').toLowerCase();
                    return txt.includes('apply') || href.includes('choosenextstep') || href.includes('click.cfm');
                });
                if (btn) {
                    applyText = btn.innerText.trim();
                    applyHref = btn.href;
                }
                return { title, inst, applyText, applyHref };
            }""")
            print(info)
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(test_multiple_jobs())
