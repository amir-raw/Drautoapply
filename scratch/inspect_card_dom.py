import asyncio
import sys
from playwright.async_api import async_playwright

async def inspect_card_dom():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        url = "https://www.higheredjobs.com/search/advanced_action.cfm?Keyword=computer+science"
        await page.goto(url, timeout=30000, wait_until="commit")
        await page.wait_for_load_state("load", timeout=15000)
        await asyncio.sleep(2)

        cards = await page.evaluate("""() => {
            const results = [];
            const links = Array.from(document.querySelectorAll('a[href*="details.cfm?JobCode="]'));
            for (const link of links) {
                const title = link.innerText.trim();
                if (!title) continue;
                const href = link.href;
                
                // Climb up to the card container
                let card = link.closest('.js-item') || link.closest('.row') || link.parentElement;
                let text = card ? card.innerText : '';
                let lines = text.split('\\n').map(l => l.trim()).filter(Boolean);
                
                // Institution and location are typically the immediate next lines
                let inst = '';
                let loc = '';
                const idx = lines.indexOf(title);
                if (idx !== -1) {
                    if (lines.length > idx + 1) inst = lines[idx + 1];
                    if (lines.length > idx + 2) loc = lines[idx + 2];
                }
                
                results.push({
                    title: title,
                    company: inst || 'Hiring Institution',
                    location: loc || 'USA',
                    url: href,
                    all_lines: lines.slice(0, 4)
                });
            }
            return results;
        }""")

        print(f"Total parsed cards: {len(cards)}", flush=True)
        for c in cards[:5]:
            print(f"-> {c}", flush=True)

        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect_card_dom())
