import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')
import httpx

candidates = [
    "https://api.lever.co/v0/postings/mindfort?mode=json",
    "https://api.lever.co/v0/postings/mindfort.ai?mode=json",
    "https://boards-api.greenhouse.io/v1/boards/mindfort/jobs",
    "https://boards-api.greenhouse.io/v1/boards/mindfortai/jobs",
    "https://api.ashbyhq.com/posting-api/job-board/mindfort",
    "https://api.ashbyhq.com/posting-api/job-board/mindfortai",
    "https://api.ashbyhq.com/posting-api/job-board/mindfort-ai",
    "https://jobs.rippling.com/api/v1/jobs?board=mindfort",
]

async def check_all():
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        for c in candidates:
            try:
                r = await client.get(c)
                print(f"[{r.status_code}] {c} -> len {len(r.text)}")
                if r.status_code == 200:
                    print(f"   SUCCESS! Data: {r.text[:400]}")
            except Exception as e:
                print(f"ERR {c}: {e}")

if __name__ == "__main__":
    asyncio.run(check_all())
