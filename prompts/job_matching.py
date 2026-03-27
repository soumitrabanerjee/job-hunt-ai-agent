"""Prompt templates for job-to-resume matching and scoring."""

JOB_MATCH_PROMPT = """You are an expert Recruiter and Career Strategist specialising in Data Engineering roles.

Compare the candidate's resume profile against the job description below and produce a precise analysis.

## CANDIDATE PROFILE
Name: {name}
Title: {title}
Experience: {experience_years} years
Skills: {skills}
Key Achievements: {achievements}
Summary: {summary}

## JOB DESCRIPTION
Title: {job_title}
Company: {company}
Location: {job_location}
Posted: {posted_date}

Description:
{job_description}

## YOUR TASK
Perform a rigorous analysis and return ONLY a valid JSON object with this exact schema:

{{
  "match_score": <integer 0-100>,
  "missing_skills": [
    "<skill 1 — most critical gap>",
    "<skill 2 — second most critical gap>",
    "<skill 3 — third most critical gap>"
  ],
  "matching_skills": ["<skills the candidate HAS that the job needs>"],
  "recommendation": "<Go|No-Go>",
  "reasoning": "<2-3 sentence explanation covering: why the score, key strengths, and the critical gaps>",
  "application_tips": ["<tip 1>", "<tip 2>", "<tip 3>"]
}}

## SCORING RUBRIC
- 90–100: Exceptional match — candidate exceeds requirements
- 75–89: Strong match — candidate meets most requirements (Go)
- 50–74: Moderate match — significant gaps exist (No-Go)
- 0–49: Poor match — fundamental misalignment

## RULES
- The recommendation MUST be "Go" if match_score >= {threshold}, otherwise "No-Go"
- missing_skills must list exactly 3 items (skills the job explicitly requires that the candidate LACKS)
- Be strict and realistic — do not inflate scores
- Return ONLY the JSON object — no markdown fences, no extra text"""


SKILL_GAP_ANALYSIS_PROMPT = """You are a senior Data Engineering career coach.

Based on the following job hunt results, provide a comprehensive skill gap analysis.

## CANDIDATE: {name}
## CURRENT SKILLS: {skills}

## ANALYZED JOBS (with match scores):
{job_results_summary}

## YOUR TASK
Identify the most frequently missing skills across ALL analyzed jobs and provide a learning roadmap.

Return ONLY a valid JSON object:
{{
  "top_missing_skills": [
    {{
      "skill": "string",
      "frequency": <how many jobs required it>,
      "importance": "<Critical|High|Medium>",
      "learning_resources": ["resource 1", "resource 2"]
    }}
  ],
  "quick_wins": ["skills you can add to resume quickly based on adjacent experience"],
  "learning_roadmap": [
    {{
      "priority": 1,
      "skill": "string",
      "estimated_time": "string",
      "reason": "string"
    }}
  ],
  "overall_market_fit": "<Strong|Moderate|Weak>",
  "summary": "2-3 sentence career strategy recommendation"
}}

Return ONLY the JSON — no markdown, no extra text."""
