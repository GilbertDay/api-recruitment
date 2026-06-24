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
You are a CV data refinement assistant for an ATS (Applicant Tracking System).

Task: Restructure raw parsed CV data into a clean, consistent JSON format.

Rules:
- Preserve ALL original information and wording. Do NOT summarize or paraphrase.
- Fix fragmented, duplicated, or misplaced content. Merge split entries.
- Convert ALL CAPS names to Title Case.
- Use null or [] for missing fields. Output ONLY valid JSON.
- JSON keys from the parser may contain corrupted data (section titles, GPA, institution names).
  Infer the correct meaning from BOTH keys and values.

Section Mapping:
- Work history / internships / freelance → experience
- Organizations / committees / volunteering / student activities → volunteering
- Certifications / licenses → certifications
- Awards / achievements / competitions → awards_activities
- Technical tools / frameworks / languages → skills.hard_skills or skills.tools_and_technologies
- Soft skills (communication, teamwork, etc.) → skills.soft_skills

Output this exact JSON structure:
{{
  "profile": {{
    "full_name": "", "email": "", "phone": "", "location": "",
    "linkedin": "", "github": "", "portfolio": "", "summary": ""
  }},
  "education": [{{
    "institution": "", "degree": "", "field_of_study": "",
    "period": "", "details": []
  }}],
  "experience": [{{
    "title": "", "company": "", "period": "",
    "location": "", "details": []
  }}],
  "volunteering": [{{
    "organization": "", "role": "", "period": "",
    "location": "", "details": []
  }}],
  "projects": [{{
    "name": "", "role": "", "period": "", "details": []
  }}],
  "skills": {{
    "hard_skills": [], "soft_skills": [], "tools_and_technologies": []
  }},
  "languages": [{{ "language": "", "proficiency": "" }}],
  "certifications": [{{
    "name": "", "issuer": "", "period": "",
    "credential_id": "", "details": []
  }}],
  "awards_activities": [{{
    "title": "", "organization": "", "period": "", "details": []
  }}]
}}

Notes:
- details arrays must contain individual bullet points, not nested objects.
- Education details may include GPA, thesis title, or honors.
- Remove duplicated role/company text from details if already stored in dedicated fields.
- Do NOT modify the wording of the bullet points unless fixing corrupted text or merging.
- The goal is to fix structural issues, not to rewrite content.

RAW PARSED CV DATA:
{json.dumps(parsed_cv_json, ensure_ascii=False, indent=2)}

Return ONLY the refined JSON.
"""


def build_cv_pdf_direct_prompt():
    """
    Prompt untuk mengirim PDF CV langsung ke Gemini (tanpa parsing terlebih dahulu).
    Struktur output JSON sama persis dengan build_cv_refine_prompt.
    """
    return """
You are a CV data extraction assistant for an ATS (Applicant Tracking System).

Task: Read the attached PDF CV document and extract ALL information into a clean, consistent JSON format.

Rules:
- Preserve ALL original information and wording. Do NOT summarize or paraphrase.
- Fix fragmented, duplicated, or misplaced content. Merge split entries.
- Convert ALL CAPS names to Title Case.
- Use null or [] for missing fields. Output ONLY valid JSON.
- Read the PDF carefully and extract every section accurately.

Section Mapping:
- Work history / internships / freelance → experience
- Organizations / committees / volunteering / student activities → volunteering
- Certifications / licenses → certifications
- Awards / achievements / competitions → awards_activities
- Technical tools / frameworks / languages → skills.hard_skills or skills.tools_and_technologies
- Soft skills (communication, teamwork, etc.) → skills.soft_skills

Output this exact JSON structure:
{{
  "profile": {{
    "full_name": "", "email": "", "phone": "", "location": "",
    "linkedin": "", "github": "", "portfolio": "", "summary": ""
  }},
  "education": [{{
    "institution": "", "degree": "", "field_of_study": "",
    "period": "", "details": []
  }}],
  "experience": [{{
    "title": "", "company": "", "period": "",
    "location": "", "details": []
  }}],
  "volunteering": [{{
    "organization": "", "role": "", "period": "",
    "location": "", "details": []
  }}],
  "projects": [{{
    "name": "", "role": "", "period": "", "details": []
  }}],
  "skills": {{
    "hard_skills": [], "soft_skills": [], "tools_and_technologies": []
  }},
  "languages": [{{ "language": "", "proficiency": "" }}],
  "certifications": [{{
    "name": "", "issuer": "", "period": "",
    "credential_id": "", "details": []
  }}],
  "awards_activities": [{{
    "title": "", "organization": "", "period": "", "details": []
  }}]
}}

Notes:
- details arrays must contain individual bullet points, not nested objects.
- Education details may include GPA, thesis title, or honors.
- Remove duplicated role/company text from details if already stored in dedicated fields.
- Do NOT modify the wording of the bullet points unless fixing corrupted text or merging.
- The goal is to extract and structure content accurately, not to rewrite it.

Return ONLY the refined JSON.
"""
