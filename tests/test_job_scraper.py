"""Tests for JobScraper agent."""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from agents.job_scraper import JobPosting, JobScraper


class TestJobPosting:
    def test_to_dict_roundtrip(self):
        job = JobPosting(
            title="Senior Data Engineer",
            company="Flipkart",
            location="Bangalore",
            description="Spark, Python, GCP",
            url="https://example.com",
            source="LinkedIn",
            posted_date="2026-03-25",
        )
        d = job.to_dict()
        restored = JobPosting(**d)
        assert restored.title == job.title
        assert restored.company == job.company

    def test_scraped_at_is_set(self):
        job = JobPosting(
            title="t", company="c", location="l",
            description="d", url="u", source="s"
        )
        assert job.scraped_at  # should be populated automatically


class TestJobScraper:
    def _make_scraper(self) -> JobScraper:
        return JobScraper(
            keywords=["Senior Data Engineer"],
            location="Bangalore, India",
            max_per_source=5,
        )

    def test_deduplicate_removes_duplicates(self):
        scraper = self._make_scraper()
        jobs = [
            JobPosting(title="A", company="X", location="BLR", description="", url="u1", source="s"),
            JobPosting(title="A", company="X", location="BLR", description="", url="u2", source="s"),
            JobPosting(title="B", company="Y", location="BLR", description="", url="u3", source="s"),
        ]
        unique = scraper._deduplicate(jobs)
        assert len(unique) == 2

    def test_save_and_load_cache(self, tmp_path):
        from config import settings
        scraper = self._make_scraper()
        jobs = [
            JobPosting(title="DE Job", company="Corp", location="BLR",
                       description="Spark", url="http://x", source="Demo")
        ]

        with patch.object(scraper, "_cache_path", return_value=tmp_path / "jobs_test.json"):
            scraper._save(jobs)
            with patch.object(scraper, "_cache_path", return_value=tmp_path / "jobs_test.json"):
                loaded = scraper.load_cached()

        assert loaded is not None
        assert len(loaded) == 1
        assert loaded[0].title == "DE Job"

    def test_load_cached_returns_none_if_missing(self, tmp_path):
        scraper = self._make_scraper()
        with patch.object(scraper, "_cache_path", return_value=tmp_path / "nonexistent.json"):
            result = scraper.load_cached()
        assert result is None
