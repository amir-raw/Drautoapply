import asyncio
import sys

sys.stdout.reconfigure(encoding='utf-8')
from playwright.async_api import async_playwright

async def inspect_deep():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        print("Navigating to MindFort careers page...")
        await page.goto("https://www.mindfort.ai/careers?job_id=95701#roles", timeout=45000, wait_until="domcontentloaded")
        await asyncio.sleep(5)

        # Recursive Shadow DOM Piercer in JS
        data = await page.evaluate("""() => {
            function getShadowElements(root) {
                let results = [];
                const nodes = root.querySelectorAll('*');
                nodes.forEach(node => {
                    const txt = node.innerText ? node.innerText.trim().replace(/\\n/g, ' ') : '';
                    const href = node.getAttribute('href') || node.getAttribute('data-href') || '';
                    const tag = node.tagName.toLowerCase();
                    const cls = typeof node.className === 'string' ? node.className : '';
                    
                    if (tag === 'a' || tag === 'button' || tag === 'input' || tag === 'textarea' || tag === 'select' || href || txt.toLowerCase().includes('apply')) {
                        results.push({ tag, cls: cls.slice(0, 30), href, txt: txt.slice(0, 80) });
                    }

                    // Recursively inspect shadow root
                    if (node.shadowRoot) {
                        results = results.concat(getShadowElements(node.shadowRoot));
                    }
                });
                return results;
            }

            const board = document.querySelector('waas-job-board');
            if (!board) return [];
            return getShadowElements(board.shadowRoot || board);
        }""")

        print(f"Deep Shadow DOM Elements Found: {len(data)}")
        for item in data[:40]:
            print(f"  <{item['tag']}> class='{item['cls']}' href='{item['href']}' text='{item['txt']}'")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect_deep())
