# 🎯 Job Hunt AI Agent

> **An intelligent, automated job hunt pipeline for Data Engineers — powered by Claude.**

Scrapes LinkedIn, Naukri, and Indeed for recently posted Data Engineer roles, compares each job against your resume using Claude, and produces a Go/No-Go recommendation with a structured match score, skill gap analysis, and a polished HTML report.

---

## ✨ Features

- **Multi-source job scraping** — LinkedIn, Naukri.com, Indeed India, and Google Jobs (via SerpAPI)
- **AI-powered resume parsing** — Claude extracts a structured profile from your PDF resume
- **Per-job match scoring** — 0–100 match score with a configurable Go/No-Go threshold (default: 75)
- **Top 3 missing skills** — pinpoint the exact gaps for each job
- **Macro skill-gap analysis** — identifies the most in-demand skills *across all jobs* you don't yet have
- **Learning roadmap** — prioritised plan to close skill gaps
- **Rich console output** — colour-coded terminal tables
- **JSON + HTML reports** — machine-readable JSON and a beautiful dark-mode HTML report saved to `output/`

---

## 🗂️ Project Structure

```
job-hunt-ai-agent/
├── agents/
│   ├── job_hunter.py        # 🎯 Main orchestrator — runs the full pipeline
│   ├── resume_parser.py     # 📄 Parses PDF/JSON resume into structured profile
│   ├── job_scraper.py       # 🔍 Scrapes LinkedIn, Naukri, Indeed, SerpAPI
│   ├── job_analyzer.py      # 🤖 Claude-powered job ↔ resume matching
│   └── report_generator.py  # 📊 Rich console + JSON + HTML reports
├── config/
│   └── settings.py          # ⚙️  All config, loaded from .env
├── prompts/
│   ├── resume_analysis.py   # Claude prompt: resume parsing
│   └── job_matching.py      # Claude prompts: job matching + skill gap
├── utils/
│   ├── logger.py            # Rich logging setup
│   ├── pdf_reader.py        # pdfplumber PDF text extraction
│   └── rate_limiter.py      # Polite scraping rate limiter
├── data/
│   ├── resume/
│   │   ├── CV_SoumitraBanerjee.pdf   # Your resume PDF
│   │   └── profile.json              # Auto-generated structured profile (cached)
│   └── jobs/                         # Scraped job data (auto-generated, git-ignored)
├── output/                           # Reports (auto-generated, git-ignored)
├── tests/                            # Pytest test suite
├── main.py                           # 🚀 Entry point + CLI
├── requirements.txt
├── .env.example
└── pytest.ini
```

---

## 🚀 Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/YOUR_USERNAME/job-hunt-ai-agent.git
cd job-hunt-ai-agent
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY
```

### 3. Add Your Resume

Place your resume PDF at:
```
data/resume/CV_SoumitraBanerjee.pdf
```
Or update the path in `.env` / pass `--resume-pdf` flag.

### 4. Run

```bash
# Full run (scrape + analyze)
python main.py

# Demo mode — no network needed, uses built-in sample jobs
python main.py --demo

# Use cached jobs from today (skip re-scraping)
python main.py --use-cache

# Custom options
python main.py --max-jobs 15 --threshold 80 --location "Mumbai, India"
```

---

## ⚙️ CLI Options

| Flag | Default | Description |
|------|---------|-------------|
| `--demo` | off | Use built-in demo jobs — no scraping required |
| `--use-cache` | off | Load today's cached jobs instead of re-scraping |
| `--max-jobs N` | 20 | Max jobs to fetch per source |
| `--threshold N` | 75 | Go/No-Go score threshold (0–100) |
| `--location "..."` | Bangalore, India | Job search location |
| `--keywords k1 k2` | Senior Data Engineer… | Custom search keywords |
| `--resume-pdf PATH` | data/resume/CV_*.pdf | Path to your resume PDF |
| `--profile-json PATH` | data/resume/profile.json | Pre-parsed profile JSON (skips PDF parse) |
| `--analyze-only FILE` | — | Analyze jobs from a saved JSON file |

---

## 📤 Output Format

Each job analysis produces a JSON result matching this schema:

```json
{
  "match_score": 85,
  "missing_skills": ["dbt", "Kubernetes", "Delta Lake"],
  "recommendation": "Go",
  "reasoning": "Strong Spark and GCP match. 5.5 years directly relevant experience..."
}
```

The full report at `output/job_hunt_report_<timestamp>.json` includes:

```json
{
  "metadata": { "candidate": "...", "total_analyzed": 20, "go_count": 8 },
  "top_recommendations": [ ... ],
  "all_results": [ ... ],
  "skill_gap_analysis": {
    "top_missing_skills": [ ... ],
    "learning_roadmap": [ ... ],
    "overall_market_fit": "Strong",
    "summary": "..."
  }
}
```

---

## 🧪 Running Tests

```bash
pytest
# or with coverage
pytest --cov=agents --cov=utils
```

---

## 🔑 Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `ANTHROPIC_API_KEY` | ✅ Yes | Claude API key from [console.anthropic.com](https://console.anthropic.com) |
| `CLAUDE_MODEL` | No | Default: `claude-opus-4-6` |
| `SERPAPI_KEY` | No | SerpAPI key for Google Jobs fallback |
| `JOB_LOCATION` | No | Default: `Bangalore, India` |
| `GO_THRESHOLD` | No | Default: `75` |
| `MAX_JOBS_PER_SOURCE` | No | Default: `20` |
| `LOG_LEVEL` | No | `DEBUG` / `INFO` / `WARNING` |

---

## 🛠️ Extending the Agent

**Add a new job source:** Implement a `_scrape_<source>(self)` generator method in `agents/job_scraper.py` yielding `JobPosting` objects, then add it to the `scrapers` list in `scrape_all()`.

**Change the scoring rubric:** Edit the `SCORING RUBRIC` section in `prompts/job_matching.py`.

**Add email notifications:** Post-process `results` in `main.py` and use Python's `smtplib` or the Gmail MCP connector.

---

## 📋 Candidate Profile

Built for **Soumitra Banerjee** — Data Engineer II with 5.5+ years experience at American Express and Cognizant. Expertise in Apache Spark, Databricks, GCP, Scala, Python, and AI-powered pipelines (PiPlex — RAG + pgvector + Claude).

---

## 📄 License

MIT — free to use, modify, and distribute.
