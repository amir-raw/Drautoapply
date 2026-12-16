import asyncio
import sys

sys.stdout.reconfigure(encoding='utf-8')
from playwright.async_api import async_playwright

async def test_click_shadow_apply():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        page = await browser.new_page()
        print("Navigating to MindFort careers page...")
        await page.goto("https://www.mindfort.ai/careers?job_id=95701#roles", timeout=45000, wait_until="domcontentloaded")
        await asyncio.sleep(5)

        # JS Shadow DOM Piercing Clicker
        clicked = await page.evaluate("""() => {
            function findAndClickShadowApply(root) {
                const nodes = root.querySelectorAll('*');
                for (const node of nodes) {
                    const txt = node.innerText ? node.innerText.trim() : '';
                    const tag = node.tagName.toLowerCase();
                    const cls = typeof node.className === 'string' ? node.className : '';

                    if ((tag === 'button' || tag === 'a' || cls.includes('apply')) && txt.toLowerCase().includes('apply')) {
                        console.log('Found shadow apply button:', node);
                        node.scrollIntoView();
                        node.click();
                        return { success: true, text: txt, tag, cls };
                    }

                    if (node.shadowRoot) {
                        const res = findAndClickShadowApply(node.shadowRoot);
                        if (res && res.success) return res;
                    }
                }
                return null;
            }

            return findAndClickShadowApply(document);
        }""")

        print(f"Shadow DOM Click Result: {clicked}")
        await asyncio.sleep(4)

        # Check if form fields appeared after click
        fields = await page.evaluate("""() => {
            function scanShadowInputs(root) {
                let inputs = [];
                const nodes = root.querySelectorAll('*');
                nodes.forEach(node => {
                    const tag = node.tagName.toLowerCase();
                    const type = node.getAttribute('type') || '';
                    if (['input', 'select', 'textarea'].includes(tag) && type !== 'hidden') {
                        inputs.push({ tag, type, name: node.name || '', placeholder: node.placeholder || '' });
                    }
                    if (node.shadowRoot) {
                        inputs = inputs.concat(scanShadowInputs(node.shadowRoot));
                    }
                });
                return inputs;
            }
            return scanShadowInputs(document);
        }""")

        print(f"Form Inputs Revealed after Click: {len(fields)}")
        for f in fields[:10]:
            print(f"  Field: <{f['tag']} type='{f['type']}'> name='{f['name']}' placeholder='{f['placeholder']}'")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(test_click_shadow_apply())
