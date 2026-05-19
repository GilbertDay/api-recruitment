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


def build_cv_refine_prompt(parsed_cv_json):
    return f"""
You are a CV refinement assistant for an AI-powered Applicant Tracking System (ATS).

Clean, normalize, fix, and restructure parsed CV data into a consistent ATS-ready JSON format.

Rules:
- Fix misplaced, fragmented, or duplicated data.
- Merge entries that clearly belong together.
- Preserve ALL original wording without summarizing or paraphrasing.
- Convert ALL CAPS names into Title Case.
- Use snake_case for all JSON keys.
- Keep chronological order when possible.
- Output ONLY valid JSON without markdown or explanation.
- Use null or [] if data is missing.

Important Parsing Instructions:
- Read BOTH keys and values from the raw parsed data.
- Section titles may appear as JSON keys instead of content values.
- Detect semantic meaning from keys such as:
  "organization", "leadership", "committee", "activity",
  "volunteer", "experience", "project", "certification",
  "achievement", "award", "language", or similar variations.
- Some sections may use inconsistent naming, uppercase text,
  or broken formatting. Infer the correct section carefully.
- Do not ignore data stored inside unusual or dynamic keys.

Section Mapping Rules:
- Professional work history → experience
- Organizations, committees, student activities, leadership, communities, volunteering, extracurricular activities → volunteering
- Certifications and licenses → certifications
- Awards, competitions, achievements, honors, activities → awards_activities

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
- Experience and volunteering details must remain bullet-point arrays.
- Detect organization history even if the original section name differs.
- Keep all original wording and details.
- Never discard relevant information.

RAW PARSED CV DATA:
{json.dumps(parsed_cv_json, ensure_ascii=False, indent=2)}

Return the refined JSON only.
"""
