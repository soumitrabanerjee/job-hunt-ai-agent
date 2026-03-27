"""
ResumeParser Agent
──────────────────
Reads a PDF or JSON resume and returns a structured candidate profile.
Uses Claude to parse raw PDF text; falls back to a pre-built JSON profile
if one is already present (fast path).
"""

from __future__ import annotations

import json
from pathlib import Path

import anthropic

from config.settings import (
    ANTHROPIC_API_KEY,
    CLAUDE_MODEL,
    CLAUDE_MAX_TOKENS,
    RESUME_DIR,
)
from prompts import RESUME_PARSE_PROMPT
from utils import get_logger, extract_text_from_pdf

logger = get_logger(__name__)

_PROFILE_JSON = RESUME_DIR / "profile.json"
_RESUME_PDF   = RESUME_DIR / "CV_SoumitraBanerjee.pdf"


class ResumeParser:
    """Parse a candidate's resume into a structured Python dict."""

    def __init__(self, pdf_path: Path | None = None, profile_json: Path | None = None):
        self.pdf_path     = Path(pdf_path) if pdf_path else _RESUME_PDF
        self.profile_json = Path(profile_json) if profile_json else _PROFILE_JSON
        self._client      = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        self._profile: dict | None = None

    # ── Public API ──────────────────────────────────────────────────────────

    def load(self) -> dict:
        """Return the candidate profile, using cache if available."""
        if self._profile:
            return self._profile

        # Fast path: pre-built JSON exists
        if self.profile_json.exists():
            logger.info(f"Loading pre-built profile from {self.profile_json.name}")
            with open(self.profile_json, encoding="utf-8") as f:
                self._profile = json.load(f)
            return self._profile

        # Slow path: parse PDF with Claude
        if self.pdf_path.exists():
            logger.info(f"Parsing PDF resume: {self.pdf_path.name}")
            self._profile = self._parse_pdf_with_claude()
            self._save_profile()
            return self._profile

        raise FileNotFoundError(
            f"No resume found. Expected:\n"
            f"  JSON: {self.profile_json}\n"
            f"  PDF : {self.pdf_path}"
        )

    def get_skills_text(self) -> str:
        """Return all skills as a comma-separated string."""
        profile = self.load()
        skills = profile.get("all_skills_flat", [])
        return ", ".join(skills)

    def get_summary(self) -> str:
        return self.load().get("summary", "")

    def get_achievements(self) -> list[str]:
        profile = self.load()
        return profile.get("key_achievements", [
            f"{exp['title']} at {exp['company']}: {exp['highlights'][0]}"
            for exp in profile.get("experience", [])[:2]
        ])

    # ── Internal ────────────────────────────────────────────────────────────

    def _parse_pdf_with_claude(self) -> dict:
        """Use Claude to extract structured data from raw PDF text."""
        raw_text = extract_text_from_pdf(self.pdf_path)
        prompt   = RESUME_PARSE_PROMPT.format(resume_text=raw_text)

        logger.info("Sending resume to Claude for structured parsing…")
        message = self._client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=CLAUDE_MAX_TOKENS,
            messages=[{"role": "user", "content": prompt}],
        )

        raw_json = message.content[0].text.strip()
        # Strip markdown fences if present
        if raw_json.startswith("```"):
            raw_json = raw_json.split("```")[1]
            if raw_json.startswith("json"):
                raw_json = raw_json[4:]

        profile = json.loads(raw_json)
        logger.info(f"✅ Profile parsed: {profile.get('name')} — {profile.get('experience_years')} yrs exp")
        return profile

    def _save_profile(self):
        """Cache the parsed profile to disk."""
        self.profile_json.parent.mkdir(parents=True, exist_ok=True)
        with open(self.profile_json, "w", encoding="utf-8") as f:
            json.dump(self._profile, f, indent=2, ensure_ascii=False)
        logger.info(f"Profile cached → {self.profile_json}")
