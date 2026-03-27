"""
Configuration settings for Job Hunt AI Agent.
All sensitive values are loaded from environment variables.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Base Paths ──────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RESUME_DIR = DATA_DIR / "resume"
JOBS_DIR = DATA_DIR / "jobs"
OUTPUT_DIR = BASE_DIR / "output"

# Ensure directories exist
for d in [JOBS_DIR, OUTPUT_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ── Anthropic / Claude ───────────────────────────────────────────────────────
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL: str = os.getenv("CLAUDE_MODEL", "claude-opus-4-6")
CLAUDE_MAX_TOKENS: int = int(os.getenv("CLAUDE_MAX_TOKENS", "4096"))

# ── Job Search ───────────────────────────────────────────────────────────────
# Keywords used when searching job boards
JOB_SEARCH_KEYWORDS: list[str] = [
    "Senior Data Engineer",
    "Staff Data Engineer",
    "Data Platform Engineer",
    "Data Engineer Spark Databricks",
    "Data Engineer GCP BigQuery",
]

JOB_SEARCH_LOCATION: str = os.getenv("JOB_LOCATION", "Bangalore, India")
MAX_JOBS_PER_SOURCE: int = int(os.getenv("MAX_JOBS_PER_SOURCE", "20"))

# Optional: SerpAPI key for Google Jobs search fallback
SERPAPI_KEY: str = os.getenv("SERPAPI_KEY", "")

# ── Matching Thresholds ───────────────────────────────────────────────────────
GO_THRESHOLD: int = int(os.getenv("GO_THRESHOLD", "75"))   # minimum score to recommend "Go"
TOP_N_MISSING_SKILLS: int = 3

# ── HTTP Scraping ─────────────────────────────────────────────────────────────
REQUEST_TIMEOUT: int = 15        # seconds
REQUEST_DELAY: float = 2.0       # seconds between requests (polite scraping)
MAX_RETRIES: int = 3

SCRAPER_HEADERS: dict = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE: Path = OUTPUT_DIR / "agent.log"
