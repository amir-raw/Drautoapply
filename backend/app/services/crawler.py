import asyncio
import urllib.parse
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from playwright.async_api import async_playwright
from backend.app.config import HEADED_BROWSER
from backend.app.models import Application, PlatformCredential
from backend.app.services.playwright_engine import PlaywrightAutomationEngine
from backend.app.services.fit_scorer import FitScorer
from backend.app.services.matcher import FormMatcher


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
                # 1. Search HigherEdJobs for Academic / Faculty / Research Postings
                if platform in ["all", "higheredjobs", "academic"] and len(crawled_jobs) < max_results:
                    highered_jobs = await self._crawl_higheredjobs(page, query, location, max_results - len(crawled_jobs), log_step)
                    crawled_jobs.extend(highered_jobs)

                # 2. Search LinkedIn Jobs Public Portal
                if platform in ["all", "linkedin"] and len(crawled_jobs) < max_results:
                    linkedin_jobs = await self._crawl_linkedin(page, query, location, max_results - len(crawled_jobs), log_step)
                    crawled_jobs.extend(linkedin_jobs)

                # 3. Search Indeed / General Search Fallback
                if platform in ["all", "indeed"] and len(crawled_jobs) < max_results:
                    indeed_jobs = await self._crawl_indeed(page, query, location, max_results - len(crawled_jobs), log_step)
                    crawled_jobs.extend(indeed_jobs)

            except Exception as e:
                log_step("Crawl Error", "failed", f"Error during crawler execution: {str(e)}")
            finally:
                await browser.close()

        # Save crawled jobs into SQLite database with fit scoring and deduplication
        created_records = []
        fit_scorer = FitScorer()
        matcher = FormMatcher(self.db)
        profile = matcher.get_user_profile_dict()
        documents = matcher.get_documents_dict()
        cv_text = documents["cv"].extracted_text if "cv" in documents else ""

        for j in crawled_jobs:
            url_hash = FitScorer.compute_url_hash(j["title"], j["company"])
            # Deduplication: check by URL first, then by title+company hash
            existing = (
                self.db.query(Application).filter(Application.portal_url == j["url"]).first()
                or self.db.query(Application).filter(Application.url_hash == url_hash).first()
            )
            if not existing:
                fit_score = fit_scorer.score_job(j, profile, cv_text)
                app = Application(
                    job_title=j["title"],
                    institution_or_company=j["company"],
                    job_type=j["job_type"],
                    portal_url=j["url"],
                    status="saved",
                    notes=f"Auto-crawled via query: '{query}'",
                    fit_score=fit_score,
                    url_hash=url_hash,
                    source_platform=j.get("source", platform)
                )
                self.db.add(app)
                self.db.commit()
                self.db.refresh(app)
                j["application_id"] = app.id
                j["fit_score"] = fit_score
                j["is_recommended"] = fit_scorer.is_recommended(fit_score)
                created_records.append(app)
                log_step("Fit Score", "completed",
                         f"'{j['title']}' @ {j['company']}: fit score {fit_score}/100 {'✅ Recommended' if fit_scorer.is_recommended(fit_score) else '⚠️ Below threshold'}")
            else:
                j["application_id"] = existing.id
                j["fit_score"] = existing.fit_score
                j["is_recommended"] = fit_scorer.is_recommended(existing.fit_score or 0)

        log_step("DB Save", "completed",
                 f"Saved {len(created_records)} new job listings. "
                 f"{sum(1 for j in crawled_jobs if j.get('is_recommended'))} recommended (fit ≥ 70).")

        # If auto_apply is enabled, only apply to recommended jobs (fit >= 70)
        if auto_apply:
            recommended = [j for j in crawled_jobs if j.get("is_recommended")]
            log_step("Autonomous Pipeline", "in_progress",
                     f"Beginning autonomous auto-fill for {len(recommended)} recommended jobs "
                     f"({len(crawled_jobs) - len(recommended)} skipped as below fit threshold)...")
            from backend.app.services.agent_loop import AgentLoop
            for j in recommended:
                app_id = j.get("application_id")
                url = j.get("url")
                if url:
                    log_step("Auto-Apply Job", "in_progress",
                             f"Processing '{j['title']}' @ {j['company']} (fit: {j.get('fit_score', '?')}/100)")
                    agent = AgentLoop(self.db)
                    res = await agent.run(
                        portal_url=url,
                        application_id=app_id,
                        auto_submit=True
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

            # Dismiss LinkedIn sign-in popup / cookie banners
            await self.automation_engine.dismiss_popups(page, log_cb)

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
                            "job_type": job_type,
                            "source": "linkedin"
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
                            "job_type": job_type,
                            "source": "indeed"
                        })
                except Exception:
                    continue

        except Exception as e:
            log_cb("Indeed Warning", "in_progress", f"Indeed crawl warning: {e}")

        return results

    async def _crawl_higheredjobs(self, page, query: str, location: str, limit: int, log_cb) -> List[Dict[str, Any]]:
        """
        Crawls HigherEdJobs.com for academic, faculty, research, and university postings.
        """
        results = []
        query_encoded = urllib.parse.quote_plus(query)
        search_url = f"https://www.higheredjobs.com/search/advanced_action.cfm?Keyword={query_encoded}"
        log_cb("HigherEdJobs Search", "in_progress", f"Navigating to HigherEdJobs: {search_url}")

        try:
            resp = await page.goto(search_url, timeout=30000, wait_until="commit")
            await page.wait_for_load_state("load", timeout=15000)
            await asyncio.sleep(2)

            # Dismiss cookie consent banner if present
            try:
                banner_btn = await page.query_selector("#onetrust-accept-btn-handler, button:has-text('I understand'), button:has-text('Accept')")
                if banner_btn and await banner_btn.is_visible():
                    await banner_btn.click()
                    await asyncio.sleep(1)
            except Exception:
                pass

            extracted = await page.evaluate("""() => {
                const arr = [];
                const anchors = document.querySelectorAll('a[href*="details.cfm?JobCode="]');
                anchors.forEach(a => {
                    const text = a.innerText.trim();
                    if (!text) return;

                    let company = 'University / College';
                    let loc = 'USA';
                    const parent = a.closest('.row') || a.parentElement;
                    if (parent) {
                        const lines = parent.innerText.split('\\n').map(l => l.trim()).filter(Boolean);
                        const idx = lines.indexOf(text);
                        if (idx !== -1 && lines.length > idx + 1) company = lines[idx + 1];
                        if (idx !== -1 && lines.length > idx + 2) loc = lines[idx + 2];
                    }
                    arr.push({ title: text, company, location: loc, href: a.href });
                });
                return arr;
            }""")

            log_cb("HigherEdJobs Parse", "in_progress", f"Found {len(extracted)} potential listings on HigherEdJobs.")

            seen_urls = set()
            for item in extracted:
                if item["href"] not in seen_urls:
                    seen_urls.add(item["href"])
                    results.append({
                        "title": item["title"],
                        "company": item["company"],
                        "url": item["href"],
                        "location": item["location"] or location,
                        "job_type": "academic",
                        "source": "higheredjobs"
                    })
                    if len(results) >= limit:
                        break

        except Exception as e:
            log_cb("HigherEdJobs Warning", "in_progress", f"HigherEdJobs crawl warning: {e}")

        return results

