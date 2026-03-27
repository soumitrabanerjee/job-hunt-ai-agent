"""
ReportGenerator Agent
──────────────────────
Produces a rich HTML report and a clean JSON summary of all job match results.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from rich.table import Table
from rich.panel import Panel
from rich import box

from agents.job_analyzer import MatchResult
from config.settings import OUTPUT_DIR, GO_THRESHOLD
from utils import get_logger, console

logger = get_logger(__name__)


class ReportGenerator:
    """Generate console, JSON, and HTML reports from MatchResults."""

    def __init__(self, candidate_name: str, output_dir: Path | None = None):
        self.candidate_name = candidate_name
        self.output_dir     = Path(output_dir) if output_dir else OUTPUT_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._timestamp     = datetime.utcnow().strftime("%Y%m%d_%H%M%S")

    # ── Public API ──────────────────────────────────────────────────────────

    def print_console(self, results: list[MatchResult], skill_gap: dict | None = None):
        """Print a rich summary table to the terminal."""
        go_results    = [r for r in results if r.is_go]
        nogo_results  = [r for r in results if not r.is_go]

        console.print()
        console.print(Panel(
            f"[bold cyan]🎯 Job Hunt Report — {self.candidate_name}[/bold cyan]\n"
            f"Analyzed: [yellow]{len(results)}[/yellow] jobs  |  "
            f"[green]Go: {len(go_results)}[/green]  |  "
            f"[red]No-Go: {len(nogo_results)}[/red]  |  "
            f"Threshold: [bold]{GO_THRESHOLD}[/bold]/100",
            border_style="cyan",
        ))

        # Top Go results
        if go_results:
            table = Table(
                title="✅ Recommended Jobs (Go)",
                box=box.ROUNDED,
                show_lines=True,
                style="green",
            )
            table.add_column("Score", justify="center", width=7)
            table.add_column("Job Title", style="bold")
            table.add_column("Company")
            table.add_column("Source")
            table.add_column("Top Missing Skill")

            for r in go_results[:10]:
                table.add_row(
                    f"[bold green]{r.match_score}[/bold green]",
                    r.job.title,
                    r.job.company,
                    r.job.source,
                    r.missing_skills[0] if r.missing_skills else "—",
                )
            console.print(table)

        # Skill gap summary
        if skill_gap and skill_gap.get("top_missing_skills"):
            gap_table = Table(
                title="📊 Top Skill Gaps (across all jobs)",
                box=box.SIMPLE,
                style="yellow",
            )
            gap_table.add_column("Skill")
            gap_table.add_column("Frequency", justify="center")
            gap_table.add_column("Importance")

            for skill_item in skill_gap["top_missing_skills"][:8]:
                gap_table.add_row(
                    skill_item.get("skill", ""),
                    str(skill_item.get("frequency", "")),
                    skill_item.get("importance", ""),
                )
            console.print(gap_table)

            if skill_gap.get("summary"):
                console.print(Panel(
                    f"[italic]{skill_gap['summary']}[/italic]",
                    title="💡 Career Strategy",
                    border_style="yellow",
                ))

    def save_json(self, results: list[MatchResult], skill_gap: dict | None = None) -> Path:
        """Save full results as JSON."""
        go_results = [r for r in results if r.is_go]

        output = {
            "metadata": {
                "candidate": self.candidate_name,
                "generated_at": datetime.utcnow().isoformat(),
                "total_analyzed": len(results),
                "go_count": len(go_results),
                "nogo_count": len(results) - len(go_results),
                "threshold": GO_THRESHOLD,
            },
            "top_recommendations": [r.to_dict() for r in go_results[:10]],
            "all_results": [r.to_dict() for r in results],
            "skill_gap_analysis": skill_gap or {},
        }

        out_path = self.output_dir / f"job_hunt_report_{self._timestamp}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)

        logger.info(f"📄 JSON report saved → {out_path}")
        return out_path

    def save_html(self, results: list[MatchResult], skill_gap: dict | None = None) -> Path:
        """Generate a polished HTML report."""
        go_results   = [r for r in results if r.is_go]
        nogo_results = [r for r in results if not r.is_go]

        rows_html = ""
        for r in results:
            badge_class = "go" if r.is_go else "nogo"
            badge_text  = "✅ Go" if r.is_go else "❌ No-Go"
            missing_html = "".join(f"<span class='tag missing'>{s}</span>" for s in r.missing_skills)
            matching_html = "".join(f"<span class='tag matching'>{s}</span>" for s in r.matching_skills[:6])
            tips_html = "".join(f"<li>{t}</li>" for t in r.application_tips)

            rows_html += f"""
            <tr>
              <td><span class="score score-{'high' if r.match_score >= 75 else 'mid' if r.match_score >= 50 else 'low'}">{r.match_score}</span></td>
              <td>
                <a href="{r.job.url}" target="_blank" class="job-link">{r.job.title}</a>
                <div class="meta">{r.job.source} · {r.job.posted_date or 'recently'}</div>
              </td>
              <td>{r.job.company}</td>
              <td>{r.job.location}</td>
              <td><span class="badge {badge_class}">{badge_text}</span></td>
              <td>{missing_html}</td>
              <td class="reasoning">{r.reasoning}</td>
            </tr>
            """

        # Skill gap section
        gap_html = ""
        if skill_gap and skill_gap.get("top_missing_skills"):
            gap_rows = ""
            for item in skill_gap["top_missing_skills"][:8]:
                imp = item.get("importance", "Medium")
                imp_class = {"Critical": "high", "High": "mid", "Medium": "low"}.get(imp, "low")
                gap_rows += f"""
                <tr>
                  <td><strong>{item.get('skill', '')}</strong></td>
                  <td>{item.get('frequency', '')}</td>
                  <td><span class="score score-{imp_class}" style="font-size:0.8rem;padding:3px 8px">{imp}</span></td>
                </tr>"""

            roadmap_html = ""
            for step in (skill_gap.get("learning_roadmap") or [])[:5]:
                roadmap_html += f"""
                <div class="roadmap-step">
                  <span class="priority">#{step.get('priority', '')}</span>
                  <strong>{step.get('skill', '')}</strong>
                  <span class="time">⏱ {step.get('estimated_time', '')}</span>
                  <p>{step.get('reason', '')}</p>
                </div>"""

            gap_html = f"""
            <section class="card">
              <h2>📊 Skill Gap Analysis</h2>
              <p class="sub">{skill_gap.get('summary', '')}</p>
              <table class="results-table">
                <thead><tr><th>Skill</th><th>Jobs Requiring It</th><th>Importance</th></tr></thead>
                <tbody>{gap_rows}</tbody>
              </table>
              <h3 style="margin-top:1.5rem">🗺️ Learning Roadmap</h3>
              {roadmap_html}
            </section>"""

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Job Hunt Report — {self.candidate_name}</title>
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            background: #0f172a; color: #e2e8f0; line-height: 1.6; }}
    header {{ background: linear-gradient(135deg, #1e3a5f 0%, #0f172a 100%);
              padding: 2.5rem 2rem; border-bottom: 1px solid #1e40af; }}
    header h1 {{ font-size: 1.8rem; color: #60a5fa; }}
    header p  {{ color: #94a3b8; margin-top: 0.4rem; }}
    .stats {{ display: flex; gap: 1rem; margin-top: 1.5rem; flex-wrap: wrap; }}
    .stat {{ background: #1e293b; border: 1px solid #334155; border-radius: 8px;
             padding: 0.8rem 1.2rem; min-width: 120px; text-align: center; }}
    .stat .n {{ font-size: 2rem; font-weight: 700; color: #60a5fa; }}
    .stat .l {{ font-size: 0.75rem; color: #94a3b8; text-transform: uppercase; }}
    main {{ max-width: 1400px; margin: 2rem auto; padding: 0 1.5rem; }}
    .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 12px;
             padding: 1.5rem; margin-bottom: 2rem; }}
    h2 {{ font-size: 1.2rem; color: #93c5fd; margin-bottom: 1rem; }}
    h3 {{ font-size: 1rem; color: #7dd3fc; margin-bottom: 0.75rem; }}
    .sub {{ color: #94a3b8; margin-bottom: 1rem; font-size: 0.9rem; }}
    .results-table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
    .results-table th {{ background: #0f172a; color: #60a5fa; padding: 0.6rem 0.8rem;
                         text-align: left; border-bottom: 2px solid #1e40af; }}
    .results-table td {{ padding: 0.6rem 0.8rem; border-bottom: 1px solid #1e293b;
                         vertical-align: top; }}
    .results-table tr:hover {{ background: #0f172a40; }}
    .score {{ display: inline-flex; align-items: center; justify-content: center;
              width: 44px; height: 44px; border-radius: 50%; font-weight: 700;
              font-size: 0.95rem; }}
    .score-high {{ background: #065f4620; color: #34d399; border: 2px solid #34d399; }}
    .score-mid  {{ background: #78350f20; color: #fbbf24; border: 2px solid #fbbf24; }}
    .score-low  {{ background: #7f1d1d20; color: #f87171; border: 2px solid #f87171; }}
    .badge {{ display: inline-block; padding: 2px 10px; border-radius: 99px; font-size: 0.8rem; font-weight: 600; }}
    .badge.go   {{ background: #065f4630; color: #34d399; border: 1px solid #34d399; }}
    .badge.nogo {{ background: #7f1d1d30; color: #f87171; border: 1px solid #f87171; }}
    .tag {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; margin: 2px; }}
    .tag.missing  {{ background: #7f1d1d30; color: #fca5a5; border: 1px solid #7f1d1d; }}
    .tag.matching {{ background: #065f4630; color: #6ee7b7; border: 1px solid #065f46; }}
    .job-link {{ color: #60a5fa; text-decoration: none; font-weight: 600; }}
    .job-link:hover {{ text-decoration: underline; }}
    .meta {{ color: #64748b; font-size: 0.75rem; margin-top: 2px; }}
    .reasoning {{ color: #94a3b8; font-size: 0.82rem; max-width: 300px; }}
    .roadmap-step {{ background: #0f172a; border-left: 3px solid #3b82f6; padding: 0.75rem 1rem;
                     border-radius: 0 8px 8px 0; margin-bottom: 0.75rem; }}
    .roadmap-step .priority {{ color: #3b82f6; font-weight: 700; margin-right: 0.5rem; }}
    .roadmap-step .time {{ color: #64748b; font-size: 0.8rem; margin-left: 0.5rem; }}
    .roadmap-step p {{ color: #94a3b8; font-size: 0.85rem; margin-top: 0.3rem; }}
    footer {{ text-align: center; color: #475569; font-size: 0.8rem;
              padding: 2rem; border-top: 1px solid #1e293b; margin-top: 2rem; }}
  </style>
</head>
<body>
  <header>
    <h1>🎯 Job Hunt Report</h1>
    <p>{self.candidate_name} · Generated {datetime.utcnow().strftime('%B %d, %Y at %H:%M UTC')}</p>
    <div class="stats">
      <div class="stat"><div class="n">{len(results)}</div><div class="l">Analyzed</div></div>
      <div class="stat"><div class="n" style="color:#34d399">{len(go_results)}</div><div class="l">Go</div></div>
      <div class="stat"><div class="n" style="color:#f87171">{len(nogo_results)}</div><div class="l">No-Go</div></div>
      <div class="stat"><div class="n">{GO_THRESHOLD}</div><div class="l">Threshold</div></div>
    </div>
  </header>

  <main>
    {gap_html}

    <section class="card">
      <h2>📋 All Job Matches</h2>
      <p class="sub">Sorted by recommendation (Go first) then match score.</p>
      <div style="overflow-x:auto">
        <table class="results-table">
          <thead>
            <tr>
              <th>Score</th>
              <th>Job Title</th>
              <th>Company</th>
              <th>Location</th>
              <th>Decision</th>
              <th>Missing Skills</th>
              <th>Reasoning</th>
            </tr>
          </thead>
          <tbody>
            {rows_html}
          </tbody>
        </table>
      </div>
    </section>
  </main>

  <footer>
    Generated by Job Hunt AI Agent · Powered by Claude · {datetime.utcnow().year}
  </footer>
</body>
</html>"""

        out_path = self.output_dir / f"job_hunt_report_{self._timestamp}.html"
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(html)

        logger.info(f"🌐 HTML report saved → {out_path}")
        return out_path
