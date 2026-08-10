import asyncio
import urllib.parse
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from playwright.async_api import async_playwright
from backend.app.config import HEADED_BROWSER
from backend.app.models import Application, PlatformCredential
from backend.app.services.playwright_engine import PlaywrightAutomationEngine


class JobCrawlerEngine:
    def __init__(self, db: Session):
        self.db = db
        self.automation_engine = PlaywrightAutomationEngine(db)

    async def crawl_and_apply(
        self,
        query: str,
        location: str = "Remote",
        platform: str = "all",
        max_results: int = 5,
        auto_apply: bool = False
    ) -> Dict[str, Any]:
        """
        Crawls target job portals for search query, creates application records,
        and optionally triggers auto-apply pipeline for each discovered posting.
        """
        logs = []
        crawled_jobs = []

        def log_step(step: str, status: str, msg: str):
            logs.append({"step": step, "status": status, "message": msg})

        log_step("Crawler Start", "in_progress", f"Searching for '{query}' (Location: {location}, Platform: {platform}, Limit: {max_results})")

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=not HEADED_BROWSER,
                args=["--start-maximized"]
            )
            context = await browser.new_context(
                viewport=None,
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            page = await context.new_page()

            try:
                # 1. Search LinkedIn Jobs Public Portal
                if platform in ["all", "linkedin"] and len(crawled_jobs) < max_results:
                    linkedin_jobs = await self._crawl_linkedin(page, query, location, max_results - len(crawled_jobs), log_step)
                    crawled_jobs.extend(linkedin_jobs)

                # 2. Search Indeed / General Search Fallback
                if platform in ["all", "indeed"] and len(crawled_jobs) < max_results:
                    indeed_jobs = await self._crawl_indeed(page, query, location, max_results - len(crawled_jobs), log_step)
                    crawled_jobs.extend(indeed_jobs)

            except Exception as e:
                log_step("Crawl Error", "failed", f"Error during crawler execution: {str(e)}")
            finally:
                await browser.close()

        # Save crawled jobs into SQLite database
        created_records = []
        for j in crawled_jobs:
            existing = self.db.query(Application).filter(Application.portal_url == j["url"]).first()
            if not existing:
                app = Application(
                    job_title=j["title"],
                    institution_or_company=j["company"],
                    job_type=j["job_type"],
                    portal_url=j["url"],
                    status="saved",
                    notes=f"Auto-crawled via query: '{query}'"
                )
                self.db.add(app)
                self.db.commit()
                self.db.refresh(app)
                j["application_id"] = app.id
                created_records.append(app)
            else:
                j["application_id"] = existing.id

        log_step("DB Save", "completed", f"Saved {len(created_records)} new job listings to applications database.")

        # If auto_apply is enabled, execute Playwright auto-fill on each job
        if auto_apply:
            log_step("Autonomous Pipeline", "in_progress", f"Beginning autonomous auto-fill for {len(crawled_jobs)} jobs...")
            for j in crawled_jobs:
                app_id = j.get("application_id")
                url = j.get("url")
                if url:
                    log_step("Auto-Apply Job", "in_progress", f"Processing '{j['title']}' @ {j['company']}")
                    res = await self.automation_engine.execute_autofill(
                        portal_url=url,
                        application_id=app_id,
                        auto_submit=True  # Fully autonomous auto-submit
                    )
                    j["apply_status"] = res.get("status", "completed")

        return {
            "status": "success",
            "total_crawled": len(crawled_jobs),
            "jobs": crawled_jobs,
            "logs": logs
        }

    async def _crawl_linkedin(self, page, query: str, location: str, limit: int, log_cb) -> List[Dict[str, Any]]:
        results = []
        search_url = f"https://www.linkedin.com/jobs/search?keywords={urllib.parse.quote(query)}&location={urllib.parse.quote(location)}"
        log_cb("LinkedIn Search", "in_progress", f"Navigating to LinkedIn Jobs: {search_url}")

        try:
            await page.goto(search_url, timeout=30000, wait_until="domcontentloaded")
            await asyncio.sleep(2)

            job_cards = await page.query_selector_all(".job-search-card, .base-card, .jobs-search-results__list-item")
            log_cb("LinkedIn Parse", "in_progress", f"Found {len(job_cards)} job cards on LinkedIn page.")

            for card in job_cards[:limit]:
                try:
                    title_elem = await card.query_selector(".base-search-card__title, .job-card-list__title, h3")
                    company_elem = await card.query_selector(".base-search-card__subtitle, .job-card-container__company-name, h4")
                    link_elem = await card.query_selector("a.base-card__full-link, a.job-card-list__title, a")

                    title = (await title_elem.inner_text()).strip() if title_elem else "Job Position"
                    company = (await company_elem.inner_text()).strip() if company_elem else "Target Company"
                    url = await link_elem.get_attribute("href") if link_elem else ""

                    if url:
                        url = url.split("?")[0]
                        job_type = "academic" if any(k in title.lower() for k in ["professor", "researcher", "postdoc", "faculty"]) else "industry"
                        results.append({
                            "title": title,
                            "company": company,
                            "url": url,
                            "location": location,
                            "job_type": job_type
                        })
                except Exception:
                    continue

        except Exception as e:
            log_cb("LinkedIn Warning", "in_progress", f"LinkedIn public crawl warning: {e}")

        return results

    async def _crawl_indeed(self, page, query: str, location: str, limit: int, log_cb) -> List[Dict[str, Any]]:
        results = []
        search_url = f"https://www.indeed.com/jobs?q={urllib.parse.quote(query)}&l={urllib.parse.quote(location)}"
        log_cb("Indeed Search", "in_progress", f"Navigating to Indeed: {search_url}")

        try:
            await page.goto(search_url, timeout=30000, wait_until="domcontentloaded")
            await asyncio.sleep(2)

            cards = await page.query_selector_all(".job_seen_beacon, .result, .jobCard")
            for card in cards[:limit]:
                try:
                    title_elem = await card.query_selector("h2.jobTitle, a.jcs-JobTitle")
                    company_elem = await card.query_selector("[data-testid='company-name'], .companyName")
                    link_elem = await card.query_selector("a.jcs-JobTitle, a")

                    title = (await title_elem.inner_text()).strip() if title_elem else "Target Role"
                    company = (await company_elem.inner_text()).strip() if company_elem else "Company"
                    href = await link_elem.get_attribute("href") if link_elem else ""

                    if href:
                        url = href if href.startswith("http") else f"https://www.indeed.com{href}"
                        job_type = "academic" if any(k in title.lower() for k in ["professor", "researcher", "postdoc"]) else "industry"
                        results.append({
                            "title": title,
                            "company": company,
                            "url": url,
                            "location": location,
                            "job_type": job_type
                        })
                except Exception:
                    continue

        except Exception as e:
            log_cb("Indeed Warning", "in_progress", f"Indeed crawl warning: {e}")

        return results
