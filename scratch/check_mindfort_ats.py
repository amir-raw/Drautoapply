import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')
import httpx

urls = [
    "https://jobs.ashbyhq.com/mindfort",
    "https://jobs.ashbyhq.com/mindfort/95701",
    "https://jobs.lever.co/mindfort",
    "https://jobs.lever.co/mindfort/95701",
    "https://boards.greenhouse.io/mindfort",
    "https://api.ashbyhq.com/posting-api/job-board/mindfort",
    "https://boards-api.greenhouse.io/v1/boards/mindfort/jobs",
]

async def check_ats():
    async with httpx.AsyncClient(follow_redirects=True, timeout=10.0) as client:
        for u in urls:
            try:
                res = await client.get(u)
                print(f"URL: {u} -> Status {res.status_code} | Length: {len(res.text)}")
                if res.status_code == 200 and len(res.text) > 100:
                    print(f"   Snippet: {res.text[:300].replace(chr(10), ' ')}")
            except Exception as e:
                print(f"URL: {u} -> Error: {e}")

if __name__ == "__main__":
    asyncio.run(check_ats())
