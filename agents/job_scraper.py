"""
JobScraper Agent
────────────────
Searches for Data Engineer jobs across multiple platforms:
  1. LinkedIn  (public job search)
  2. Naukri    (India's largest job board)
  3. Indeed    (global)
  4. Google Jobs via SerpAPI (if SERPAPI_KEY is set)

Returns a list of JobPosting dicts.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Iterator
from urllib.parse import urlencode, quote_plus

import requests
from bs4 import BeautifulSoup

from config.settings import (
    JOB_SEARCH_KEYWORDS,
    JOB_SEARCH_LOCATION,
    MAX_JOBS_PER_SOURCE,
    SCRAPER_HEADERS,
    REQUEST_TIMEOUT,
    REQUEST_DELAY,
    MAX_RETRIES,
    SERPAPI_KEY,
    JOBS_DIR,
)
from utils import get_logger, RateLimiter

logger = get_logger(__name__)


@dataclass
class JobPosting:
    title: str
    company: str
    location: str
    description: str
    url: str
    source: str
    posted_date: str = ""
    salary: str = ""
    job_id: str = ""
    scraped_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> dict:
        return asdict(self)


class JobScraper:
    """Aggregate job postings from LinkedIn, Naukri, Indeed, and SerpAPI."""

    def __init__(
        self,
        keywords: list[str] | None = None,
        location: str | None = None,
        max_per_source: int | None = None,
    ):
        self.keywords       = keywords or JOB_SEARCH_KEYWORDS
        self.location       = location or JOB_SEARCH_LOCATION
        self.max_per_source = max_per_source or MAX_JOBS_PER_SOURCE
        self._limiter       = RateLimiter(calls_per_second=0.4)  # ~2.5s between requests
        self._session       = self._build_session()

    # ── Public API ──────────────────────────────────────────────────────────

    def scrape_all(self) -> list[JobPosting]:
        """Scrape all configured sources and return deduplicated postings."""
        all_jobs: list[JobPosting] = []

        scrapers = [
            ("LinkedIn",  self._scrape_linkedin),
            ("Naukri",    self._scrape_naukri),
            ("Indeed",    self._scrape_indeed),
        ]

        if SERPAPI_KEY:
            scrapers.append(("Google Jobs", self._scrape_serpapi))

        for source_name, scraper_fn in scrapers:
            try:
                logger.info(f"🔍 Scraping {source_name}…")
                jobs = list(scraper_fn())
                logger.info(f"  ✅ {source_name}: {len(jobs)} jobs found")
                all_jobs.extend(jobs)
            except Exception as e:
                logger.warning(f"  ⚠️  {source_name} scraper failed: {e}")

        deduped = self._deduplicate(all_jobs)
        logger.info(f"Total unique jobs collected: {len(deduped)}")
        self._save(deduped)
        return deduped

    def load_cached(self) -> list[JobPosting] | None:
        """Load previously scraped jobs from disk (today's cache)."""
        cache_file = self._cache_path()
        if cache_file.exists():
            logger.info(f"Loading cached jobs from {cache_file.name}")
            with open(cache_file, encoding="utf-8") as f:
                raw = json.load(f)
            return [JobPosting(**j) for j in raw]
        return None

    # ── LinkedIn ────────────────────────────────────────────────────────────

    def _scrape_linkedin(self) -> Iterator[JobPosting]:
        """Scrape LinkedIn public job search (no login required)."""
        seen: set[str] = set()
        count = 0

        for keyword in self.keywords[:3]:  # limit keywords to avoid bans
            if count >= self.max_per_source:
                break

            params = {
                "keywords": keyword,
                "location": self.location,
                "f_TPR": "r604800",   # posted in last 7 days
                "position": 1,
                "pageNum": 0,
            }
            url = f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?{urlencode(params)}"

            for attempt in range(MAX_RETRIES):
                try:
                    self._limiter.wait()
                    resp = self._session.get(url, timeout=REQUEST_TIMEOUT)
                    resp.raise_for_status()
                    break
                except requests.RequestException as e:
                    if attempt == MAX_RETRIES - 1:
                        logger.warning(f"LinkedIn request failed: {e}")
                        resp = None
                    else:
                        time.sleep(REQUEST_DELAY * (attempt + 1))

            if not resp:
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            cards = soup.find_all("li")

            for card in cards:
                if count >= self.max_per_source:
                    break

                try:
                    title_el   = card.find("h3", class_="base-search-card__title")
                    company_el = card.find("h4", class_="base-search-card__subtitle")
                    loc_el     = card.find("span", class_="job-search-card__location")
                    link_el    = card.find("a", class_="base-card__full-link")
                    date_el    = card.find("time")

                    if not (title_el and company_el and link_el):
                        continue

                    job_url = link_el.get("href", "").split("?")[0]
                    if job_url in seen:
                        continue
                    seen.add(job_url)

                    # Fetch job description
                    desc = self._fetch_linkedin_description(job_url)

                    yield JobPosting(
                        title       = title_el.get_text(strip=True),
                        company     = company_el.get_text(strip=True),
                        location    = loc_el.get_text(strip=True) if loc_el else self.location,
                        description = desc,
                        url         = job_url,
                        source      = "LinkedIn",
                        posted_date = date_el.get("datetime", "") if date_el else "",
                    )
                    count += 1

                except Exception as e:
                    logger.debug(f"LinkedIn card parse error: {e}")

    def _fetch_linkedin_description(self, job_url: str) -> str:
        """Fetch full job description from a LinkedIn job page."""
        try:
            self._limiter.wait()
            resp = self._session.get(job_url, timeout=REQUEST_TIMEOUT)
            soup = BeautifulSoup(resp.text, "html.parser")
            desc_el = soup.find("div", class_="show-more-less-html__markup")
            return desc_el.get_text(separator="\n", strip=True) if desc_el else ""
        except Exception:
            return ""

    # ── Naukri ──────────────────────────────────────────────────────────────

    def _scrape_naukri(self) -> Iterator[JobPosting]:
        """Scrape Naukri.com job listings."""
        seen: set[str] = set()
        count = 0

        for keyword in self.keywords[:3]:
            if count >= self.max_per_source:
                break

            keyword_slug = quote_plus(keyword.lower().replace(" ", "-"))
            location_slug = quote_plus(self.location.split(",")[0].lower())
            url = f"https://www.naukri.com/{keyword_slug}-jobs-in-{location_slug}"

            try:
                self._limiter.wait()
                resp = self._session.get(url, timeout=REQUEST_TIMEOUT)
                resp.raise_for_status()
            except requests.RequestException as e:
                logger.warning(f"Naukri request failed for '{keyword}': {e}")
                continue

            soup = BeautifulSoup(resp.text, "html.parser")

            # Naukri job cards
            cards = soup.find_all("article", class_="jobTuple")
            if not cards:
                # Try alternate selectors
                cards = soup.find_all("div", {"class": lambda c: c and "job-container" in c})

            for card in cards:
                if count >= self.max_per_source:
                    break
                try:
                    title_el   = card.find("a", class_="title")
                    company_el = card.find("a", class_="subTitle")
                    loc_el     = card.find("li", class_="location")
                    salary_el  = card.find("li", class_="salary")
                    desc_el    = card.find("div", class_="job-description")

                    if not title_el:
                        continue

                    job_url = title_el.get("href", "")
                    if not job_url or job_url in seen:
                        continue
                    seen.add(job_url)

                    yield JobPosting(
                        title       = title_el.get_text(strip=True),
                        company     = company_el.get_text(strip=True) if company_el else "Unknown",
                        location    = loc_el.get_text(strip=True) if loc_el else self.location,
                        description = desc_el.get_text(strip=True) if desc_el else keyword,
                        url         = job_url if job_url.startswith("http") else f"https://www.naukri.com{job_url}",
                        source      = "Naukri",
                        salary      = salary_el.get_text(strip=True) if salary_el else "",
                    )
                    count += 1

                except Exception as e:
                    logger.debug(f"Naukri card parse error: {e}")

    # ── Indeed ──────────────────────────────────────────────────────────────

    def _scrape_indeed(self) -> Iterator[JobPosting]:
        """Scrape Indeed job listings."""
        seen: set[str] = set()
        count = 0

        for keyword in self.keywords[:3]:
            if count >= self.max_per_source:
                break

            params = {
                "q": keyword,
                "l": self.location,
                "fromage": "7",   # last 7 days
                "sort": "date",
            }
            url = f"https://in.indeed.com/jobs?{urlencode(params)}"

            try:
                self._limiter.wait()
                resp = self._session.get(url, timeout=REQUEST_TIMEOUT)
                resp.raise_for_status()
            except requests.RequestException as e:
                logger.warning(f"Indeed request failed for '{keyword}': {e}")
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            cards = soup.find_all("div", class_="job_seen_beacon")

            for card in cards:
                if count >= self.max_per_source:
                    break
                try:
                    title_el   = card.find("h2", class_="jobTitle")
                    company_el = card.find("span", attrs={"data-testid": "company-name"})
                    loc_el     = card.find("div", attrs={"data-testid": "text-location"})
                    link_el    = card.find("a", id=lambda x: x and x.startswith("job_"))
                    snippet_el = card.find("div", class_="job-snippet")

                    if not title_el:
                        continue

                    href = link_el.get("href", "") if link_el else ""
                    job_url = f"https://in.indeed.com{href}" if href else url
                    if job_url in seen:
                        continue
                    seen.add(job_url)

                    yield JobPosting(
                        title       = title_el.get_text(strip=True),
                        company     = company_el.get_text(strip=True) if company_el else "Unknown",
                        location    = loc_el.get_text(strip=True) if loc_el else self.location,
                        description = snippet_el.get_text(strip=True) if snippet_el else keyword,
                        url         = job_url,
                        source      = "Indeed",
                    )
                    count += 1

                except Exception as e:
                    logger.debug(f"Indeed card parse error: {e}")

    # ── SerpAPI (Google Jobs) ────────────────────────────────────────────────

    def _scrape_serpapi(self) -> Iterator[JobPosting]:
        """Use SerpAPI to query Google Jobs — requires SERPAPI_KEY."""
        if not SERPAPI_KEY:
            return

        count = 0
        for keyword in self.keywords[:2]:
            if count >= self.max_per_source:
                break

            params = {
                "engine": "google_jobs",
                "q": f"{keyword} {self.location}",
                "api_key": SERPAPI_KEY,
                "chips": "date_posted:week",
            }
            url = f"https://serpapi.com/search?{urlencode(params)}"

            try:
                self._limiter.wait()
                resp = self._session.get(url, timeout=REQUEST_TIMEOUT)
                data = resp.json()
            except Exception as e:
                logger.warning(f"SerpAPI error: {e}")
                continue

            for job in data.get("jobs_results", []):
                if count >= self.max_per_source:
                    break
                try:
                    yield JobPosting(
                        title       = job.get("title", ""),
                        company     = job.get("company_name", ""),
                        location    = job.get("location", ""),
                        description = job.get("description", ""),
                        url         = job.get("related_links", [{}])[0].get("link", ""),
                        source      = "Google Jobs",
                        posted_date = job.get("detected_extensions", {}).get("posted_at", ""),
                        salary      = job.get("detected_extensions", {}).get("salary", ""),
                    )
                    count += 1
                except Exception as e:
                    logger.debug(f"SerpAPI job parse error: {e}")

    # ── Helpers ─────────────────────────────────────────────────────────────

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update(SCRAPER_HEADERS)
        return session

    def _deduplicate(self, jobs: list[JobPosting]) -> list[JobPosting]:
        """Remove duplicate jobs based on title + company."""
        seen: set[str] = set()
        unique: list[JobPosting] = []
        for job in jobs:
            key = f"{job.title.lower()}::{job.company.lower()}"
            if key not in seen:
                seen.add(key)
                unique.append(job)
        return unique

    def _cache_path(self) -> Path:
        date_str = datetime.utcnow().strftime("%Y-%m-%d")
        return JOBS_DIR / f"jobs_{date_str}.json"

    def _save(self, jobs: list[JobPosting]):
        """Save scraped jobs to disk as JSON."""
        cache_file = self._cache_path()
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump([j.to_dict() for j in jobs], f, indent=2, ensure_ascii=False)
        logger.info(f"Jobs saved → {cache_file}")
