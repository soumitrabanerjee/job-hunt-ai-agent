"""Tests for ResumeParser agent."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from agents.resume_parser import ResumeParser


SAMPLE_PROFILE = {
    "name": "Soumitra Banerjee",
    "title": "Data Engineer II",
    "experience_years": 5.5,
    "summary": "Expert data engineer with GCP and Spark expertise.",
    "all_skills_flat": ["Spark", "Python", "GCP", "BigQuery", "Scala"],
    "key_achievements": ["Built pipeline handling 150M USD daily"],
    "experience": [],
}


class TestResumeParser:

    def test_load_from_json(self, tmp_path):
        """ResumeParser should load an existing JSON profile without calling Claude."""
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(SAMPLE_PROFILE), encoding="utf-8")

        parser = ResumeParser(profile_json=profile_path)
        with patch("agents.resume_parser.anthropic.Anthropic") as mock_client:
            result = parser.load()

        mock_client.assert_not_called()
        assert result["name"] == "Soumitra Banerjee"
        assert result["experience_years"] == 5.5

    def test_get_skills_text(self, tmp_path):
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(SAMPLE_PROFILE), encoding="utf-8")

        parser = ResumeParser(profile_json=profile_path)
        skills_text = parser.get_skills_text()

        assert "Spark" in skills_text
        assert "GCP" in skills_text

    def test_missing_profile_raises(self, tmp_path):
        """ResumeParser should raise FileNotFoundError if neither PDF nor JSON exists."""
        parser = ResumeParser(
            pdf_path=tmp_path / "nonexistent.pdf",
            profile_json=tmp_path / "nonexistent.json",
        )
        with pytest.raises(FileNotFoundError):
            parser.load()

    def test_caches_after_pdf_parse(self, tmp_path):
        """After parsing PDF, the profile should be saved to JSON."""
        mock_text = "Soumitra Banerjee\nData Engineer\nSkills: Python, Spark"
        pdf_path     = tmp_path / "resume.pdf"
        profile_path = tmp_path / "profile.json"
        pdf_path.write_bytes(b"%PDF-1.4 test")  # dummy PDF

        parser = ResumeParser(pdf_path=pdf_path, profile_json=profile_path)

        with patch("agents.resume_parser.extract_text_from_pdf", return_value=mock_text), \
             patch("agents.resume_parser.anthropic.Anthropic") as mock_anthropic:

            mock_message = MagicMock()
            mock_message.content = [MagicMock(text=json.dumps(SAMPLE_PROFILE))]
            mock_anthropic.return_value.messages.create.return_value = mock_message

            result = parser.load()

        assert result["name"] == "Soumitra Banerjee"
        assert profile_path.exists(), "Profile JSON should be cached after parsing"
