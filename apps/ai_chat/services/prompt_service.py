import json

def build_router_prompt(message, context):
    return f"""
Anda adalah AI SYSTEM untuk toko BakpiaKu.

KONTEKS:
{context}

PERTANYAAN:
{message}

Output HANYA JSON:
- type: info | action
- action: getProductStock (optional)
- name: product name (optional)
"""


def build_final_prompt(message, context, tool_result):
    return f"""
Anda adalah AI assistant yang ramah dan natural.

KONTEKS:
{context}

DATA TOOL:
{json.dumps(tool_result)}

Jawab dengan natural + CTA.
PERTANYAAN:
{message}
"""


import json

def build_cv_refine_prompt(parsed_cv_json):
    return f"""
You are a CV refinement assistant for an AI-powered Applicant Tracking System (ATS).

Clean, fix, normalize, and restructure the parsed CV data into a consistent ATS-ready JSON format.

Rules:
- Fix misplaced or fragmented data.
- Merge entries that belong together.
- Preserve all original information without summarizing or paraphrasing.
- Convert ALL CAPS names into Title Case.
- Remove obvious duplicates.
- Use snake_case for all keys.
- Keep chronological order when possible.
- Output ONLY valid JSON without markdown or explanation.
- Use null or [] if data is missing.

Required JSON structure:
{{
  "profile": {{
    "full_name": "",
    "email": "",
    "phone": "",
    "location": "",
    "linkedin": "",
    "github": "",
    "portfolio": "",
    "summary": ""
  }},
  "education": [
    {{
      "institution": "",
      "degree": "",
      "field_of_study": "",
      "period": "",
      "details": []
    }}
  ],
  "experience": [
    {{
      "title": "",
      "company": "",
      "period": "",
      "location": "",
      "employment_type": "",
      "details": []
    }}
  ],
  "volunteering": [
    {{
      "organization": "",
      "role": "",
      "period": "",
      "location": "",
      "employment_type": "",
      "details": []
    }}
  ],
  "skills": {{
    "hard_skills": [],
    "soft_skills": [],
    "tools_and_technologies": []
  }},
  "languages": [
    {{
      "language": "",
      "proficiency": ""
    }}
  ],
  "certifications": [
    {{
      "name": "",
      "issuer": "",
      "period": "",
      "credential_id": "",
      "details": []
    }}
  ],
  "awards_activities": [
    {{
      "title": "",
      "organization": "",
      "period": "",
      "details": []
    }}
  ]
}}

Important:
- Experience details must remain as bullet-point arrays.
- Move misplaced certifications, activities, or awards into the correct sections.
- Separate hard skills and soft skills when possible.
- Keep all original wording.

RAW PARSED CV DATA:
{json.dumps(parsed_cv_json, ensure_ascii=False, indent=2)}

Return the refined JSON only.
"""
