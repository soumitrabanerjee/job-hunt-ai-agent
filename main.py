#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════╗
║           Job Hunt AI Agent — Entry Point                ║
║   Powered by Claude · Built for Data Engineers           ║
╚══════════════════════════════════════════════════════════╝

Usage:
    python main.py                          # full run (scrape + analyze)
    python main.py --use-cache             # skip scraping, use today's cache
    python main.py --demo                  # run with demo jobs (no scraping)
    python main.py --max-jobs 10           # limit jobs per source
    python main.py --threshold 80          # change Go/No-Go threshold
    python main.py --location "Mumbai"     # change target location
    python main.py --keywords "Spark" "Databricks"  # custom keywords
    python main.py --analyze-only <jobs.json>        # analyze a saved jobs file
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from agents.job_hunter  import JobHunter
from agents.job_scraper import JobPosting
from config.settings    import ANTHROPIC_API_KEY, GO_THRESHOLD
from utils              import get_logger, console

logger = get_logger("main")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Job Hunt AI Agent — Find & evaluate Data Engineer jobs using Claude",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--use-cache", action="store_true",
        help="Use today's cached job data instead of re-scraping"
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="Skip scraping — use built-in demo job postings"
    )
    parser.add_argument(
        "--max-jobs", type=int, default=20, metavar="N",
        help="Max jobs to fetch per source (default: 20)"
    )
    parser.add_argument(
        "--threshold", type=int, default=GO_THRESHOLD, metavar="N",
        help=f"Match score Go/No-Go threshold 0-100 (default: {GO_THRESHOLD})"
    )
    parser.add_argument(
        "--location", type=str, default=None, metavar="LOCATION",
        help="Job search location (default: Bangalore, India)"
    )
    parser.add_argument(
        "--keywords", nargs="+", metavar="KEYWORD",
        help="Custom job search keywords (default: Senior/Staff Data Engineer etc.)"
    )
    parser.add_argument(
        "--resume-pdf", type=Path, default=None, metavar="PATH",
        help="Path to resume PDF (default: data/resume/CV_SoumitraBanerjee.pdf)"
    )
    parser.add_argument(
        "--profile-json", type=Path, default=None, metavar="PATH",
        help="Path to pre-parsed profile JSON (overrides PDF parsing)"
    )
    parser.add_argument(
        "--analyze-only", type=Path, default=None, metavar="JOBS_JSON",
        help="Skip scraping — analyze jobs from a previously saved JSON file"
    )
    return parser.parse_args()


def main():
    args = parse_args()

    # Validate API key
    if not ANTHROPIC_API_KEY:
        console.print(
            "[bold red]❌ ANTHROPIC_API_KEY is not set.[/bold red]\n"
            "   Copy [dim].env.example[/dim] to [dim].env[/dim] and add your key.\n"
            "   Get your key at: https://console.anthropic.com/"
        )
        sys.exit(1)

    # Build the orchestrator
    hunter = JobHunter(
        pdf_path     = args.resume_pdf,
        profile_json = args.profile_json,
        keywords     = args.keywords,
        location     = args.location,
        max_jobs     = args.max_jobs,
        use_cache    = args.use_cache or args.demo,
        threshold    = args.threshold,
    )

    # Inject demo mode flag
    if args.demo:
        hunter.job_scraper = None  # force demo path in run()
        _run_demo(hunter, args)
        return

    # analyze-only mode: load jobs from file
    if args.analyze_only:
        _run_analyze_only(hunter, args.analyze_only)
        return

    # Full pipeline
    hunter.run()


def _run_demo(hunter: JobHunter, args: argparse.Namespace):
    """Run with demo jobs (no network required)."""
    from agents.resume_parser    import ResumeParser
    from agents.job_analyzer     import JobAnalyzer
    from agents.report_generator import ReportGenerator
    from config.settings         import OUTPUT_DIR

    profile = ResumeParser(
        pdf_path=args.resume_pdf,
        profile_json=args.profile_json,
    ).load()

    demo_jobs = JobHunter._demo_jobs(profile)
    console.print(f"\n[bold cyan]🎭 Demo Mode[/bold cyan] — using {len(demo_jobs)} built-in job postings\n")

    analyzer = JobAnalyzer(profile=profile, threshold=args.threshold)
    results  = analyzer.analyze_all(demo_jobs)
    gap      = analyzer.skill_gap_analysis(results)

    reporter = ReportGenerator(
        candidate_name=profile.get("name", "Candidate"),
        output_dir=OUTPUT_DIR,
    )
    reporter.print_console(results, gap)
    reporter.save_json(results, gap)
    reporter.save_html(results, gap)


def _run_analyze_only(hunter: JobHunter, jobs_file: Path):
    """Load jobs from JSON and analyze them (no scraping)."""
    from agents.resume_parser    import ResumeParser
    from agents.job_analyzer     import JobAnalyzer
    from agents.report_generator import ReportGenerator
    from config.settings         import OUTPUT_DIR

    if not jobs_file.exists():
        console.print(f"[red]File not found: {jobs_file}[/red]")
        sys.exit(1)

    with open(jobs_file, encoding="utf-8") as f:
        raw = json.load(f)

    jobs = [JobPosting(**j) for j in raw]
    console.print(f"\n[bold cyan]📂 Analyze-Only Mode[/bold cyan] — {len(jobs)} jobs from {jobs_file.name}\n")

    profile  = ResumeParser().load()
    analyzer = JobAnalyzer(profile=profile)
    results  = analyzer.analyze_all(jobs)
    gap      = analyzer.skill_gap_analysis(results)

    reporter = ReportGenerator(
        candidate_name=profile.get("name", "Candidate"),
        output_dir=OUTPUT_DIR,
    )
    reporter.print_console(results, gap)
    reporter.save_json(results, gap)
    reporter.save_html(results, gap)


if __name__ == "__main__":
    main()
