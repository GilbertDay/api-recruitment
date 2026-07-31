import json


def cv_extraction_prompt():
    """Prompt for Gemini multimodal CV extraction from PDF."""
    return """
You are a CV data extraction assistant for an ATS (Applicant Tracking System).

Task: Read the attached PDF CV and extract ALL information into the JSON structure below.

Rules:
- Preserve ALL original wording. Do NOT summarize or paraphrase.
- Fix fragmented or duplicated content. Merge split entries.
- Convert ALL CAPS names to Title Case.
- Use null or [] for missing fields. Output ONLY valid JSON — no markdown fences.

Section mapping:
- Work history / internships / freelance → experience
- Organizations / committees / volunteering → volunteering
- Certifications / licenses → certifications
- Awards / achievements / competitions → awards_activities
- Technical tools / frameworks / languages → skills.hard_skills or tools_and_technologies
- Soft skills → skills.soft_skills

Output this exact structure:
{
  "profile": {
    "full_name": "", "email": "", "phone": "", "location": "",
    "linkedin": "", "github": "", "portfolio": "", "summary": ""
  },
  "education": [{"institution": "", "degree": "", "field_of_study": "", "period": "", "details": []}],
  "experience": [{"title": "", "company": "", "period": "", "location": "", "details": []}],
  "volunteering": [{"organization": "", "role": "", "period": "", "location": "", "details": []}],
  "projects": [{"name": "", "role": "", "period": "", "details": []}],
  "skills": {"hard_skills": [], "soft_skills": [], "tools_and_technologies": []},
  "languages": [{"language": "", "proficiency": ""}],
  "certifications": [{"name": "", "issuer": "", "period": "", "credential_id": "", "details": []}],
  "awards_activities": [{"title": "", "organization": "", "period": "", "details": []}]
}

Return ONLY the JSON. No explanation, no markdown.
"""


def cv_evaluation_prompt(cv_refined, position_name, rag_context):
    """Prompt for initial CV evaluation against position requirements."""
    return f"""
Kamu adalah evaluator rekrutmen AI. Nilai kecocokan CV kandidat dengan posisi yang dilamar.

POSISI: {position_name}

KONTEKS POSISI:
{rag_context if rag_context else "(konteks tidak tersedia)"}

CV KANDIDAT:
{json.dumps(cv_refined, ensure_ascii=False, indent=2)}

Tugas:
- Nilai kecocokan CV dengan posisi berdasarkan konteks di atas.
- Skor 0-100 (0 = tidak cocok sama sekali, 100 = cocok sempurna).

Output HANYA JSON valid (tanpa markdown):
{{
  "cv_match_score": <float 0-100>,
  "reasoning": "<penjelasan 2-4 kalimat mengapa skor ini>",
  "strengths": ["<kelebihan kandidat 1>", "<kelebihan 2>"],
  "areas_of_concern": ["<kekurangan 1>", "<kekurangan 2>"]
}}
"""


def final_scoring_reasoning_prompt(candidate_summary, position_name, eval_data, recommendation, rag_context):
    """Prompt for final scoring: generate narrative reasoning for final decision."""
    components = eval_data.get("components", {})
    disc_type = (components.get("psychotest") or {}).get("disc_type")
    disc_line = f"Tipe DISC kandidat: {disc_type}" if disc_type else "Tipe DISC kandidat: tidak tersedia"

    return f"""
Kamu adalah evaluator rekrutmen AI. Buat reasoning naratif untuk keputusan final rekrutmen.

POSISI: {position_name}

PROFIL KANDIDAT:
{candidate_summary}

HASIL EVALUASI KOMPONEN:
{json.dumps(eval_data, ensure_ascii=False, indent=2)}

{disc_line}

KEPUTUSAN FINAL: {recommendation}

KONTEKS KRITERIA POSISI:
{rag_context if rag_context else "(konteks tidak tersedia)"}

Tugas: Tulis reasoning 6-10 kalimat yang menjelaskan keputusan "{recommendation}" secara menyeluruh. Struktur penjelasan:
1. Kesesuaian profil kandidat dengan deskripsi pekerjaan dan tanggung jawab posisi.
2. Kesesuaian kompetensi kandidat dengan kompetensi yang diharapkan.
3. Pemenuhan persyaratan posisi (pendidikan, pengalaman, keahlian teknis, dll).
4. Hasil skor komponen (CV, psikotes, teknis) dan apakah masing-masing lolos threshold.
5. Jika tipe DISC tersedia dan ada konteks kriteria evaluasi psikotes/DISC: analisis kesesuaian tipe DISC kandidat dengan ekspektasi HR untuk posisi ini. Jika salah satu tidak tersedia, lewati poin ini.
6. Kesimpulan yang menjelaskan mengapa kandidat layak/tidak layak diundang ke Interview HR.
Kategori yang mungkin: "Highly Recommended" (lolos semua threshold + skor gabungan tinggi), "Recommended" (lolos semua threshold + skor gabungan cukup), "Not Recommended" (gagal minimal satu threshold komponen).

Output HANYA JSON valid (tanpa markdown):
{{
  "reasoning": "<narasi reasoning 3-5 kalimat>"
}}
"""


def alternative_position_prompt(cv_summary, positions_context):
    """Prompt for alternative position recommendation (only for Not Recommended candidates)."""
    return f"""
Kamu adalah konsultan karir AI. Kandidat tidak lolos seleksi posisi utama.
Evaluasi kecocokan kandidat dengan posisi-posisi alternatif berikut.

PROFIL KANDIDAT:
{cv_summary}

POSISI ALTERNATIF YANG DIPERTIMBANGKAN:
{json.dumps(positions_context, ensure_ascii=False, indent=2)}

Tugas: Untuk setiap posisi, jelaskan mengapa kandidat bisa cocok. Urutkan dari paling cocok.

Output HANYA JSON valid (tanpa markdown):
{{
  "alternative_positions": [
    {{
      "position_id": <integer>,
      "fit_reasoning": "<penjelasan 2-3 kalimat mengapa kandidat cocok>",
      "fit_score": <float 0-100>
    }}
  ]
}}
"""
