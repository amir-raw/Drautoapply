import asyncio
import sys
import os

# Set UTF-8 encoding for stdout on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.database import Base
from backend.app.models import Application, FieldMapping, Document
from backend.app.services.portal_strategies import (
    get_strategy,
    HigherEdJobsStrategy,
    PeopleAdminStrategy,
    InterfolioStrategy,
    WorkdayStrategy,
    GreenhouseStrategy,
    LeverStrategy
)
from backend.app.services.crawler import JobCrawlerEngine

def test_strategy_routing():
    print("\n--- 1. Testing Strategy Routing ---")
    test_urls = [
        ("https://www.higheredjobs.com/search/details.cfm?JobCode=179534030", HigherEdJobsStrategy),
        ("https://jobs.ucla.edu/postings/12345/peopleadmin.com", PeopleAdminStrategy),
        ("https://unc.peopleadmin.com/postings/9999", PeopleAdminStrategy),
        ("https://harvard.pageuppeople.com/apply/500", PeopleAdminStrategy),
        ("https://apply.interfolio.com/123456", InterfolioStrategy),
        ("https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAJobs/job/1", WorkdayStrategy),
        ("https://boards.greenhouse.io/stripe/jobs/123", GreenhouseStrategy),
        ("https://jobs.lever.co/anthropic/abc-123", LeverStrategy),
    ]

    for url, expected_cls in test_urls:
        strategy = get_strategy(url)
        assert isinstance(strategy, expected_cls), f"Failed for {url}: got {type(strategy)} expected {expected_cls}"
        print(f"[OK] URL '{url[:45]}...' correctly mapped to {strategy.get_portal_name()}")

async def test_highered_crawl_and_score():
    print("\n--- 2. Testing Live HigherEdJobs Crawl & Ingestion ---")
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    # Seed mock field mappings
    mappings = [
        FieldMapping(field_category="personal", field_key="first_name", field_value="Jane"),
        FieldMapping(field_category="personal", field_key="last_name", field_value="Academic"),
        FieldMapping(field_category="personal", field_key="email", field_value="jane.academic@university.edu"),
        FieldMapping(field_category="education", field_key="highest_degree", field_value="PhD Computer Science"),
        FieldMapping(field_category="custom", field_key="target_roles", field_value="Assistant Professor, Research Scientist, Postdoctoral Fellow"),
    ]
    db.add_all(mappings)

    cv_doc = Document(
        type="cv",
        version_name="Academic CV 2026",
        file_path="uploads/cv.pdf",
        extracted_text="Doctor of Philosophy in Computer Science. Research focus in Deep Learning, NLP, Machine Learning, and Higher Education pedagogy."
    )
    db.add(cv_doc)
    db.commit()

    crawler = JobCrawlerEngine(db)
    result = await crawler.crawl_and_apply(
        query="Computer Science",
        location="Remote",
        platform="higheredjobs",
        max_results=3,
        auto_apply=False
    )

    print(f"Crawl status: {result['status']}")
    print(f"Total jobs crawled: {result['total_crawled']}")
    assert result['total_crawled'] > 0, "Expected at least 1 crawled job from HigherEdJobs"

    # Verify records in DB
    saved_apps = db.query(Application).all()
    print(f"Total applications saved in DB: {len(saved_apps)}")
    assert len(saved_apps) > 0, "Applications should be saved to database"

    for app in saved_apps:
        print(f"[DB Record] '{app.job_title}' @ {app.institution_or_company} | Fit Score: {app.fit_score}/100 | Source: {app.source_platform}")
        assert app.source_platform == "higheredjobs"
        assert app.job_type == "academic"
        assert app.fit_score is not None

    db.close()
    print("[SUCCESS] All HigherEdJobs tests passed successfully!")

async def main():
    test_strategy_routing()
    await test_highered_crawl_and_score()

if __name__ == "__main__":
    asyncio.run(main())
