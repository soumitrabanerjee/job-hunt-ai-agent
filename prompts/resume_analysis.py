"""Prompt templates for resume parsing and profile extraction."""

RESUME_PARSE_PROMPT = """You are an expert technical recruiter and career strategist.

Parse the following resume text and extract a structured JSON profile.

RESUME TEXT:
{resume_text}

Return ONLY a valid JSON object with this exact structure:
{{
  "name": "string",
  "title": "string",
  "location": "string",
  "email": "string",
  "experience_years": number,
  "summary": "string",
  "target_roles": ["list of roles the candidate is targeting"],
  "skills": {{
    "cloud": [],
    "big_data": [],
    "programming": [],
    "data_ai": [],
    "infrastructure": [],
    "other": []
  }},
  "all_skills_flat": ["complete flat list of all technical skills"],
  "experience": [
    {{
      "company": "string",
      "title": "string",
      "duration": "string",
      "highlights": ["key achievements"]
    }}
  ],
  "education": {{
    "degree": "string",
    "institution": "string"
  }},
  "key_achievements": ["top 5 quantifiable achievements"]
}}

Return ONLY the JSON — no markdown, no explanation."""
