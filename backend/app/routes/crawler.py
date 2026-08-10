from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.app.database import get_db
from backend.app.schemas import CrawlRequest, CrawlResponse
from backend.app.services.crawler import JobCrawlerEngine

router = APIRouter(prefix="/api/crawler", tags=["crawler"])


@router.post("/run", response_model=CrawlResponse)
async def run_crawler(
    req: CrawlRequest,
    db: Session = Depends(get_db)
):
    """
    Triggers job crawler search for LinkedIn, Indeed, Workday, etc.
    Crawls job listings, saves them to database, and optionally auto-applies.
    """
    engine = JobCrawlerEngine(db)
    result = await engine.crawl_and_apply(
        query=req.query,
        location=req.location or "Remote",
        platform=req.platform,
        max_results=req.max_results,
        auto_apply=req.auto_apply
    )
    return result
