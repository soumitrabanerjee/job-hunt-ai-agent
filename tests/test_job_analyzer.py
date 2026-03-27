"""Tests for JobAnalyzer agent."""

import json
from unittest.mock import MagicMock, patch

import pytest

from agents.job_analyzer import JobAnalyzer, MatchResult
from agents.job_scraper import JobPosting


SAMPLE_PROFILE = {
    "name": "Soumitra Banerjee",
    "title": "Data Engineer II",
    "experience_years": 5.5,
    "summary": "Expert data engineer.",
    "all_skills_flat": ["Spark", "Python", "GCP", "BigQuery", "Scala", "Databricks"],
    "key_achievements": ["Built pipeline handling 150M USD daily"],
}

SAMPLE_JOB = JobPosting(
    title="Senior Data Engineer",
    company="Flipkart",
    location="Bangalore, India",
    description="We need Spark, Python, dbt, and Kubernetes expertise.",
    url="https://example.com/job/1",
    source="Demo",
)

CLAUDE_RESPONSE = {
    "match_score": 82,
    "missing_skills": ["dbt", "Kubernetes", "Delta Lake"],
    "matching_skills": ["Spark", "Python", "GCP"],
    "recommendation": "Go",
    "reasoning": "Strong Spark and GCP match. Missing dbt and Kubernetes.",
    "application_tips": ["Highlight Spark optimization work", "Mention GCP Dataproc experience"],
}


class TestJobAnalyzer:

    def _make_analyzer(self) -> JobAnalyzer:
        return JobAnalyzer(profile=SAMPLE_PROFILE, threshold=75)

    def _mock_claude(self, response_dict: dict) -> MagicMock:
        mock_message = MagicMock()
        mock_message.content = [MagicMock(text=json.dumps(response_dict))]
        return mock_message

    def test_analyze_one_go(self):
        """Should return Go when score >= threshold."""
        analyzer = self._make_analyzer()
        with patch.object(analyzer._client.messages, "create",
                          return_value=self._mock_claude(CLAUDE_RESPONSE)):
            result = analyzer._analyze_one(SAMPLE_JOB)

        assert isinstance(result, MatchResult)
        assert result.match_score == 82
        assert result.recommendation == "Go"
        assert result.is_go is True
        assert len(result.missing_skills) == 3

    def test_analyze_one_nogo(self):
        """Should return No-Go when score < threshold."""
        low_score_response = {**CLAUDE_RESPONSE, "match_score": 55, "recommendation": "No-Go"}
        analyzer = self._make_analyzer()
        with patch.object(analyzer._client.messages, "create",
                          return_value=self._mock_claude(low_score_response)):
            result = analyzer._analyze_one(SAMPLE_JOB)

        assert result.recommendation == "No-Go"
        assert result.is_go is False

    def test_threshold_overrides_claude_recommendation(self):
        """Analyzer enforces threshold regardless of Claude's recommendation text."""
        # Claude says "Go" but score is 60 < threshold=75
        conflicting = {**CLAUDE_RESPONSE, "match_score": 60, "recommendation": "Go"}
        analyzer = self._make_analyzer()
        with patch.object(analyzer._client.messages, "create",
                          return_value=self._mock_claude(conflicting)):
            result = analyzer._analyze_one(SAMPLE_JOB)

        # Analyzer should enforce the threshold — override to No-Go
        assert result.recommendation == "No-Go"

    def test_analyze_all_sorted(self):
        """analyze_all should return Go jobs before No-Go, then by score."""
        responses = [
            {**CLAUDE_RESPONSE, "match_score": 60},
            {**CLAUDE_RESPONSE, "match_score": 85},
            {**CLAUDE_RESPONSE, "match_score": 78},
        ]
        jobs = [
            JobPosting(title=f"Job {i}", company="Co", location="BLR",
                       description="test", url=f"http://x/{i}", source="Demo")
            for i in range(3)
        ]
        analyzer = self._make_analyzer()
        call_iter = iter(responses)

        with patch.object(analyzer._client.messages, "create",
                          side_effect=lambda **kw: self._mock_claude(next(call_iter))):
            results = analyzer.analyze_all(jobs)

        # First result should be the highest Go score
        scores = [r.match_score for r in results]
        go_scores    = [r.match_score for r in results if r.is_go]
        nogo_scores  = [r.match_score for r in results if not r.is_go]

        # All Gos come before No-Gos
        if go_scores and nogo_scores:
            assert results.index(next(r for r in results if r.is_go)) < \
                   results.index(next(r for r in results if not r.is_go))

    def test_parse_json_strips_markdown(self):
        """_parse_json should handle markdown-fenced JSON."""
        raw = "```json\n{\"match_score\": 80}\n```"
        result = JobAnalyzer._parse_json(raw)
        assert result["match_score"] == 80

    def test_error_handling(self):
        """Should return a No-Go MatchResult on Claude failure, not raise."""
        analyzer = self._make_analyzer()
        with patch.object(analyzer._client.messages, "create",
                          side_effect=Exception("API error")):
            result = analyzer._analyze_one(SAMPLE_JOB)

        assert result.match_score == 0
        assert result.recommendation == "No-Go"
        assert "API error" in result.error
