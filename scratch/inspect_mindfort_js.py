import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')
import httpx
import re

async def inspect_mindfort_scripts():
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        r = await client.get("https://www.mindfort.ai/careers?job_id=95701#roles")
        print(f"HTML Status: {r.status_code} | Length: {len(r.text)}")
        
        # Find all script src URLs
        scripts = re.findall(r'src="([^"]+\.js[^"]*)"', r.text)
        print(f"Found {len(scripts)} script tags:")
        for s in scripts:
            full_url = s if s.startswith("http") else f"https://www.mindfort.ai{s}"
            try:
                js_resp = await client.get(full_url)
                js_text = js_resp.text
                print(f"  JS: {full_url[-50:]} ({len(js_text)} bytes)")

                # Search JS text for job keywords
                matches = re.findall(r'(https?://[^\s"\'\`]+|95701|job_id|careers[^\s"\'\`]*)', js_text, re.IGNORECASE)
                relevant = [m for m in matches if any(k in m.lower() for k in ['apply', 'job', 'ashby', 'lever', 'greenhouse', 'workday', 'api', '95701'])]
                if relevant:
                    print(f"    Matches in {full_url[-30:]}: {relevant[:10]}")
            except Exception as e:
                print(f"  JS Error: {e}")

if __name__ == "__main__":
    asyncio.run(inspect_mindfort_scripts())
