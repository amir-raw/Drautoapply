import asyncio
import sys

sys.stdout.reconfigure(encoding='utf-8')
from playwright.async_api import async_playwright

async def test_shadow_scan():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        print("Navigating to MindFort careers page...")
        await page.goto("https://www.mindfort.ai/careers?job_id=95701#roles", timeout=45000, wait_until="domcontentloaded")
        await asyncio.sleep(4)

        # Click shadow apply button first
        await page.evaluate("""() => {
            function findAndClickShadowApply(root) {
                const nodes = root.querySelectorAll('*');
                for (const node of nodes) {
                    const txt = node.innerText ? node.innerText.trim() : '';
                    const tag = node.tagName.toLowerCase();
                    const cls = typeof node.className === 'string' ? node.className : '';

                    if ((tag === 'button' || tag === 'a' || cls.includes('apply')) && txt.toLowerCase().includes('apply')) {
                        node.click();
                        return true;
                    }
                    if (node.shadowRoot) {
                        if (findAndClickShadowApply(node.shadowRoot)) return true;
                    }
                }
                return false;
            }
            findAndClickShadowApply(document);
        }""")

        await asyncio.sleep(3)

        # Run Deep Shadow Form Scanner
        fields = await page.evaluate("""() => {
            function scanShadowNodes(root) {
                let items = [];
                const EXCLUDED_TYPES = new Set(['hidden', 'submit', 'button', 'reset', 'image']);
                const nodes = root.querySelectorAll('*');

                nodes.forEach(node => {
                    const tag = node.tagName.toLowerCase();
                    const type = (node.getAttribute('type') || 'text').toLowerCase();
                    const role = node.getAttribute('role') || '';

                    if (['input', 'select', 'textarea'].includes(tag) || role === 'combobox') {
                        if (!EXCLUDED_TYPES.has(type)) {
                            const rect = node.getBoundingClientRect();
                            if (rect.width > 0 && rect.height > 0 && getComputedStyle(node).visibility !== 'hidden') {
                                const id = node.id || '';
                                const name = node.name || node.getAttribute('name') || '';
                                const placeholder = node.placeholder || node.getAttribute('placeholder') || '';
                                const ariaLabel = node.getAttribute('aria-label') || '';

                                let labelText = ariaLabel || placeholder;
                                if (!labelText && id) {
                                    const lbl = document.querySelector(`label[for="${id}"]`);
                                    if (lbl) labelText = lbl.innerText.trim();
                                }
                                if (!labelText && node.parentElement) {
                                    labelText = node.parentElement.innerText.trim().slice(0, 100);
                                }

                                // Selector builder (handles shadow DOM fields by placeholder/name/id)
                                let selector = '';
                                if (id) selector = `#${id}`;
                                else if (name) selector = `[name="${name}"]`;
                                else if (ariaLabel) selector = `[aria-label="${ariaLabel}"]`;
                                else if (placeholder) selector = `[placeholder="${placeholder}"]`;

                                items.push({
                                    tag, type, id, name, placeholder, label: labelText, selector
                                });
                            }
                        }
                    }

                    if (node.shadowRoot) {
                        items = items.concat(scanShadowNodes(node.shadowRoot));
                    }
                });

                return items;
            }

            return scanShadowNodes(document);
        }""")

        print(f"Deep Scanner Detected {len(fields)} form field(s):")
        for i, f in enumerate(fields):
            print(f" [{i}] <{f['tag']} type='{f['type']}'> selector='{f['selector']}' label='{f['label']}'")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(test_shadow_scan())
