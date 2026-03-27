"""
JobHunter — Main Orchestrator Agent
────────────────────────────────────
Coordinates the full pipeline:
  1. Load candidate profile (ResumeParser)
  2. Scrape job postings (JobScraper)
  3. Analyze each job (JobAnalyzer)
  4. Generate reports (ReportGenerator)
"""

from __future__ import annotations

from pathlib import Path

from rich.panel import Panel

from agents.resume_parser    import ResumeParser
from agents.job_scraper      import JobScraper, JobPosting
from agents.job_analyzer     import JobAnalyzer, MatchResult
from agents.report_generator import ReportGenerator
from config.settings         import GO_THRESHOLD, OUTPUT_DIR
from utils                   import get_logger, console

logger = get_logger(__name__)


class JobHunter:
    """End-to-end job hunt orchestrator."""

    def __init__(
        self,
        pdf_path: Path | None      = None,
        profile_json: Path | None  = None,
        keywords: list[str] | None = None,
        location: str | None       = None,
        max_jobs: int              = 20,
        use_cache: bool            = False,
        threshold: int             = GO_THRESHOLD,
    ):
        self.max_jobs   = max_jobs
        self.use_cache  = use_cache
        self.threshold  = threshold

        # Initialise sub-agents
        self.resume_parser    = ResumeParser(pdf_path=pdf_path, profile_json=profile_json)
        self.job_scraper      = JobScraper(keywords=keywords, location=location, max_per_source=max_jobs)
        self.report_generator: ReportGenerator | None = None
        self.job_analyzer: JobAnalyzer | None = None

    # ── Public API ──────────────────────────────────────────────────────────

    def run(self) -> dict:
        """
        Execute the full pipeline and return a summary dict.

        Returns:
            {
                "profile":      dict,
                "jobs":         list[dict],
                "results":      list[MatchResult],
                "skill_gap":    dict,
                "report_json":  Path,
                "report_html":  Path,
            }
        """
        console.print(Panel(
            "[bold cyan]🚀 Job Hunt AI Agent — Starting[/bold cyan]\n"
            "[dim]Powered by Claude · Built for Data Engineers[/dim]",
            border_style="cyan",
        ))

        # ── Step 1: Load Profile ────────────────────────────────────────────
        console.print("\n[bold]Step 1/4[/bold] · Loading candidate profile…")
        profile = self.resume_parser.load()
        console.print(
            f"  ✅ Loaded: [bold]{profile.get('name')}[/bold] — "
            f"{profile.get('experience_years')} yrs · {profile.get('title')}"
        )

        # ── Step 2: Scrape Jobs ─────────────────────────────────────────────
        console.print("\n[bold]Step 2/4[/bold] · Searching job boards…")
        if self.use_cache:
            jobs = self.job_scraper.load_cached() or []
            if jobs:
                console.print(f"  ℹ️  Using cached jobs ({len(jobs)} postings)")
            else:
                console.print("  ℹ️  No cache found — scraping live…")
                jobs = self.job_scraper.scrape_all()
        else:
            jobs = self.job_scraper.scrape_all()

        if not jobs:
            console.print(
                "  ⚠️  [yellow]No jobs found from scrapers. "
                "Try setting SERPAPI_KEY or check your network.[/yellow]"
            )
            # Use demo jobs if nothing was scraped
            jobs = self._demo_jobs(profile)
            console.print(f"  🔁 Using {len(jobs)} demo job postings for demonstration.")

        console.print(f"  ✅ {len(jobs)} job postings collected")

        # ── Step 3: Analyze ─────────────────────────────────────────────────
        console.print(f"\n[bold]Step 3/4[/bold] · Analyzing with Claude (threshold={self.threshold})…")
        self.job_analyzer      = JobAnalyzer(profile=profile, threshold=self.threshold)
        results: list[MatchResult] = self.job_analyzer.analyze_all(jobs)

        go_count   = sum(1 for r in results if r.is_go)
        nogo_count = len(results) - go_count
        console.print(
            f"  ✅ Analysis complete — "
            f"[green]Go: {go_count}[/green] · [red]No-Go: {nogo_count}[/red]"
        )

        # ── Skill Gap Analysis ──────────────────────────────────────────────
        skill_gap = {}
        if results:
            console.print("\n  🔬 Running skill gap analysis…")
            skill_gap = self.job_analyzer.skill_gap_analysis(results)

        # ── Step 4: Reports ─────────────────────────────────────────────────
        console.print("\n[bold]Step 4/4[/bold] · Generating reports…")
        self.report_generator = ReportGenerator(
            candidate_name=profile.get("name", "Candidate"),
            output_dir=OUTPUT_DIR,
        )

        self.report_generator.print_console(results, skill_gap)
        json_path = self.report_generator.save_json(results, skill_gap)
        html_path = self.report_generator.save_html(results, skill_gap)

        console.print(Panel(
            f"[bold green]✅ Done![/bold green]\n\n"
            f"📄 JSON: [dim]{json_path}[/dim]\n"
            f"🌐 HTML: [dim]{html_path}[/dim]",
            border_style="green",
        ))

        return {
            "profile":     profile,
            "jobs":        [j.to_dict() for j in jobs],
            "results":     results,
            "skill_gap":   skill_gap,
            "report_json": json_path,
            "report_html": html_path,
        }

    # ── Demo Data ───────────────────────────────────────────────────────────

    @staticmethod
    def _demo_jobs(profile: dict) -> list[JobPosting]:
        """Fallback demo jobs for when scraping returns nothing."""
        return [
            JobPosting(
                title="Senior Data Engineer",
                company="Flipkart",
                location="Bangalore, India",
                description=(
                    "We are looking for a Senior Data Engineer with 5+ years experience. "
                    "Strong expertise in Apache Spark, PySpark, and Databricks required. "
                    "Experience with GCP services including BigQuery, Dataflow, and Dataproc. "
                    "Proficiency in Python and SQL. Experience building scalable ETL pipelines. "
                    "Knowledge of Apache Airflow for workflow orchestration. "
                    "Familiarity with dbt for data transformation is a plus. "
                    "Experience with Delta Lake or Apache Iceberg preferred. "
                    "Strong understanding of distributed computing and data modeling."
                ),
                url="https://www.linkedin.com/jobs/demo/1",
                source="Demo",
                posted_date="2026-03-25",
            ),
            JobPosting(
                title="Data Platform Engineer",
                company="Swiggy",
                location="Bangalore, India",
                description=(
                    "Looking for a Data Platform Engineer to join our data infrastructure team. "
                    "Must have experience with Kafka, Spark Streaming, and real-time data processing. "
                    "Kubernetes and containerization experience required. "
                    "Proficiency in Python and Scala. Experience with Flink is a plus. "
                    "Strong background in cloud platforms (AWS/GCP/Azure). "
                    "Experience with Terraform for infrastructure-as-code is highly desirable. "
                    "Background in data lake architecture and columnar storage formats."
                ),
                url="https://www.naukri.com/jobs/demo/2",
                source="Demo",
                posted_date="2026-03-24",
            ),
            JobPosting(
                title="Staff Data Engineer",
                company="Meesho",
                location="Bangalore, India",
                description=(
                    "Staff Data Engineer to lead our data engineering practice. "
                    "8+ years of experience preferred. Deep expertise in distributed systems. "
                    "Experience mentoring junior engineers and owning technical roadmaps. "
                    "Hands-on with Spark, Databricks, and cloud data warehouses (Snowflake or BigQuery). "
                    "Strong SQL skills and experience with dbt. "
                    "Data governance and data quality frameworks experience. "
                    "Experience with MLflow or feature stores for ML platform support."
                ),
                url="https://www.linkedin.com/jobs/demo/3",
                source="Demo",
                posted_date="2026-03-23",
            ),
            JobPosting(
                title="Senior Data Engineer — GCP",
                company="PhonePe",
                location="Bangalore, India",
                description=(
                    "Senior Data Engineer role focused on GCP stack. "
                    "Must have extensive BigQuery, Dataproc, Pub/Sub, and Cloud Composer experience. "
                    "Strong PySpark and Python skills required. "
                    "Experience designing data pipelines for financial transactions. "
                    "Security-conscious mindset — experience with IAM, VPC, and data encryption. "
                    "Background in batch and streaming pipeline design. "
                    "Experience with Apache Beam or Dataflow is a plus."
                ),
                url="https://www.naukri.com/jobs/demo/4",
                source="Demo",
                posted_date="2026-03-22",
            ),
            JobPosting(
                title="Data Engineer — Fintech",
                company="Razorpay",
                location="Bangalore, India",
                description=(
                    "Data Engineer for our payments data team. "
                    "Strong Spark and Python skills required. Experience with Kafka essential. "
                    "Must understand financial data compliance (PCI-DSS). "
                    "Experience with HashiCorp Vault or secrets management preferred. "
                    "Proficiency in SQL and data modeling. "
                    "dbt knowledge preferred. "
                    "Experience with Trino or Presto for ad-hoc querying."
                ),
                url="https://www.linkedin.com/jobs/demo/5",
                source="Demo",
                posted_date="2026-03-21",
            ),
        ]
