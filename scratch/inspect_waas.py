import asyncio
import sys

sys.stdout.reconfigure(encoding='utf-8')
from playwright.async_api import async_playwright

async def inspect_waas():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        print("Navigating to https://www.mindfort.ai/careers?job_id=95701#roles...")
        await page.goto("https://www.mindfort.ai/careers?job_id=95701#roles", timeout=45000, wait_until="domcontentloaded")
        
        # Wait up to 10 seconds for waas-job-board to load
        print("Waiting for waas-job-board custom element...")
        try:
            await page.wait_for_selector("waas-job-board", timeout=15000)
        except Exception as e:
            print(f"Selector note: {e}")

        await asyncio.sleep(5)

        # Pierce Shadow DOM of waas-job-board
        waas_data = await page.evaluate("""() => {
            const el = document.querySelector('waas-job-board');
            if (!el) return { found: false };
            
            const shadow = el.shadowRoot;
            if (!shadow) return { found: true, shadow: false, innerText: el.innerText };

            const links = [];
            shadow.querySelectorAll('a, button, [role="button"], div, span').forEach(item => {
                const txt = item.innerText ? item.innerText.trim() : '';
                const href = item.getAttribute('href') || item.getAttribute('data-href') || '';
                const tag = item.tagName.toLowerCase();
                if (txt || href) {
                    links.push({ tag, href, txt: txt.slice(0, 100) });
                }
            });

            return {
                found: true,
                shadow: true,
                innerText: shadow.innerHTML.slice(0, 2000),
                links: links.slice(0, 50)
            };
        }""")

        print(f"WaaS Data Found: {waas_data.get('found')}, Shadow: {waas_data.get('shadow')}")
        if waas_data.get('links'):
            print(f"Shadow DOM items ({len(waas_data['links'])}):")
            for item in waas_data['links']:
                print(f"  <{item['tag']}> href='{item['href']}' text='{item['txt']}'")
        else:
            print(f"Shadow innerHTML snippet:\n{waas_data.get('innerText')}")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect_waas())
