"""
JobAnalyzer Agent
─────────────────
Uses Claude to compare each job posting against the candidate profile
and produce a structured match analysis (score, gaps, recommendation).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field, asdict

import anthropic

from agents.job_scraper import JobPosting
from config.settings import (
    ANTHROPIC_API_KEY,
    CLAUDE_MODEL,
    CLAUDE_MAX_TOKENS,
    GO_THRESHOLD,
    TOP_N_MISSING_SKILLS,
)
from prompts import JOB_MATCH_PROMPT, SKILL_GAP_ANALYSIS_PROMPT
from utils import get_logger

logger = get_logger(__name__)


@dataclass
class MatchResult:
    job: JobPosting
    match_score: int
    missing_skills: list[str]
    matching_skills: list[str]
    recommendation: str          # "Go" | "No-Go"
    reasoning: str
    application_tips: list[str] = field(default_factory=list)
    error: str = ""

    @property
    def is_go(self) -> bool:
        return self.recommendation == "Go"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["job"] = self.job.to_dict()
        return d

    def short_summary(self) -> str:
        icon = "✅" if self.is_go else "❌"
        return (
            f"{icon} [{self.match_score:3d}/100] {self.job.title} @ {self.job.company} "
            f"({self.job.source})"
        )


class JobAnalyzer:
    """Score job postings against the candidate's profile using Claude."""

    def __init__(self, profile: dict, threshold: int | None = None):
        self.profile   = profile
        self.threshold = threshold or GO_THRESHOLD
        self._client   = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    # ── Public API ──────────────────────────────────────────────────────────

    def analyze_all(self, jobs: list[JobPosting]) -> list[MatchResult]:
        """Analyze every job posting and return sorted MatchResults."""
        results: list[MatchResult] = []

        logger.info(f"Analyzing {len(jobs)} job postings with Claude ({CLAUDE_MODEL})…")

        for i, job in enumerate(jobs, start=1):
            logger.info(f"  [{i}/{len(jobs)}] Analyzing: {job.title} @ {job.company}")
            result = self._analyze_one(job)
            results.append(result)
            logger.info(f"    → {result.short_summary()}")

            # Small delay between Claude calls to avoid rate limits
            if i < len(jobs):
                time.sleep(0.5)

        # Sort: Go first, then by score descending
        results.sort(key=lambda r: (0 if r.is_go else 1, -r.match_score))
        return results

    def skill_gap_analysis(self, results: list[MatchResult]) -> dict:
        """Run a macro skill-gap analysis across all job results."""
        # Build summary for the prompt
        summary_lines = []
        for r in results[:15]:  # limit context size
            summary_lines.append(
                f"- {r.job.title} @ {r.job.company} | Score: {r.match_score} | "
                f"Missing: {', '.join(r.missing_skills[:3])}"
            )
        jobs_summary = "\n".join(summary_lines)

        prompt = SKILL_GAP_ANALYSIS_PROMPT.format(
            name=self.profile.get("name", "Candidate"),
            skills=", ".join(self.profile.get("all_skills_flat", [])),
            job_results_summary=jobs_summary,
        )

        logger.info("Running macro skill-gap analysis…")
        try:
            message = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=CLAUDE_MAX_TOKENS,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = message.content[0].text.strip()
            return self._parse_json(raw)
        except Exception as e:
            logger.error(f"Skill gap analysis failed: {e}")
            return {}

    # ── Internal ────────────────────────────────────────────────────────────

    def _analyze_one(self, job: JobPosting) -> MatchResult:
        """Ask Claude to score a single job against the profile."""
        prompt = JOB_MATCH_PROMPT.format(
            name             = self.profile.get("name", ""),
            title            = self.profile.get("title", ""),
            experience_years = self.profile.get("experience_years", 0),
            skills           = ", ".join(self.profile.get("all_skills_flat", [])),
            achievements     = "; ".join(self.profile.get("key_achievements", [])[:4]),
            summary          = self.profile.get("summary", ""),
            job_title        = job.title,
            company          = job.company,
            job_location     = job.location,
            posted_date      = job.posted_date or "recently",
            job_description  = (job.description or "")[:3000],  # truncate to avoid token overflow
            threshold        = self.threshold,
        )

        try:
            message = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = message.content[0].text.strip()
            data = self._parse_json(raw)

            score       = int(data.get("match_score", 0))
            missing     = data.get("missing_skills", [])[:TOP_N_MISSING_SKILLS]
            matching    = data.get("matching_skills", [])
            rec         = "Go" if score >= self.threshold else "No-Go"
            reasoning   = data.get("reasoning", "")
            tips        = data.get("application_tips", [])

            return MatchResult(
                job              = job,
                match_score      = score,
                missing_skills   = missing,
                matching_skills  = matching,
                recommendation   = rec,
                reasoning        = reasoning,
                application_tips = tips,
            )

        except Exception as e:
            logger.error(f"Analysis failed for '{job.title}': {e}")
            return MatchResult(
                job            = job,
                match_score    = 0,
                missing_skills = [],
                matching_skills= [],
                recommendation = "No-Go",
                reasoning      = "",
                error          = str(e),
            )

    @staticmethod
    def _parse_json(raw: str) -> dict:
        """Safely parse JSON, stripping markdown fences if present."""
        if raw.startswith("```"):
            parts = raw.split("```")
            raw = parts[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw.strip())
