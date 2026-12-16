import asyncio
import sys

sys.stdout.reconfigure(encoding='utf-8')
from playwright.async_api import async_playwright

async def inspect3():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        print("Navigating to mindfort.ai...")
        await page.goto("https://www.mindfort.ai/careers?job_id=95701#roles", timeout=45000, wait_until="networkidle")

        # Scroll down through the page to trigger React lazy-loading / intersection observers
        for _ in range(5):
            await page.evaluate("window.scrollBy(0, 800)")
            await asyncio.sleep(1)

        await asyncio.sleep(5)

        # Dump text of section #roles
        roles_text = await page.evaluate("""() => {
            const el = document.querySelector('#roles');
            return el ? el.innerText : 'NO #roles FOUND';
        }""")
        print(f"=== #roles INNER TEXT ===\n{roles_text}\n=========================")

        # Find ALL clickable elements inside #roles
        roles_clickables = await page.evaluate("""() => {
            const list = [];
            const container = document.querySelector('#roles') || document.body;
            container.querySelectorAll('*').forEach(el => {
                const txt = el.innerText ? el.innerText.trim() : '';
                const tag = el.tagName.toLowerCase();
                const cls = typeof el.className === 'string' ? el.className : '';
                const onclick = el.getAttribute('onclick') || '';
                const href = el.getAttribute('href') || '';
                
                // If it looks clickable or contains job title / apply / open / view
                if (['a', 'button', 'div', 'span', 'li', 'svg', 'path'].includes(tag)) {
                    if (txt.length > 0 && txt.length < 150) {
                        const style = window.getComputedStyle(el);
                        if (style.cursor === 'pointer' || tag === 'a' || tag === 'button' || onclick || href) {
                            list.push({ tag, cls: cls.slice(0, 40), txt: txt.replace(/\\n/g, ' '), href, cursor: style.cursor });
                        }
                    }
                }
            });
            return list;
        }""")

        print(f"\nClickable elements in #roles ({len(roles_clickables)} items):")
        for c in roles_clickables:
            print(f"  <{c['tag']}> cursor={c['cursor']} href='{c['href']}' text='{c['txt']}'")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect3())
