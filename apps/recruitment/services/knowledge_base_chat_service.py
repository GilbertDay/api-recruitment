from apps.recruitment.services.embedding_service import get_embedding
from apps.recruitment.services.pgvector_service import search_knowledge_base
from apps.recruitment.services.llm_service import call_llm

_CATEGORY_LABELS = {
    "job_description": "Deskripsi Pekerjaan",
    "competency": "Kompetensi yang Diharapkan",
    "requirement": "Persyaratan Posisi",
    "evaluation_criteria": "Kriteria Evaluasi Psikotes/DISC",
}

_ALL_CATEGORIES = ["job_description", "competency", "requirement", "evaluation_criteria"]


def _build_prompt(message, context_text):
    return f"""Anda adalah asisten HR yang menjawab pertanyaan tentang posisi rekrutmen.

Jawab HANYA berdasarkan KONTEKS di bawah ini. Konteks dikelompokkan per kategori dengan header dalam tanda kurung siku.
Jika pertanyaan tentang suatu kategori tapi data kategori tersebut tidak ada di konteks, jawab:
"Informasi [kategori yang ditanya] untuk posisi ini belum tersedia dalam database."
Jangan mengarang, jangan gunakan pengetahuan di luar konteks, dan jangan campur aduk antar kategori.

Panduan kategori:
- [Deskripsi Pekerjaan]: tanggung jawab dan ruang lingkup pekerjaan
- [Kompetensi yang Diharapkan]: kemampuan/kompetensi yang perlu dimiliki kandidat
- [Persyaratan Posisi]: syarat minimum kandidat (pendidikan, pengalaman, keahlian teknis, dll)
- [Kriteria Evaluasi Psikotes/DISC]: ekspektasi HR terhadap hasil tes psikologi/DISC kandidat

KONTEKS:
{context_text}

PERTANYAAN:
{message}"""


def answer_from_knowledge_base(message, position_id):
    vector = get_embedding(message)
    chunks = search_knowledge_base(vector, position_id, categories=_ALL_CATEGORIES)

    if chunks:
        grouped = {}
        for c in chunks:
            cat = c["payload"].get("category", "")
            grouped.setdefault(cat, []).append(c["payload"].get("text", ""))

        sections = []
        for cat in _ALL_CATEGORIES:
            if cat in grouped:
                label = _CATEGORY_LABELS.get(cat, cat)
                sections.append(f"[{label}]\n" + "\n".join(grouped[cat]))

        context_text = "\n\n".join(sections)
    else:
        context_text = "Tidak ada data ditemukan untuk posisi ini."

    prompt = _build_prompt(message, context_text)
    reply = call_llm(prompt)

    return reply, bool(chunks), len(chunks)
