from apps.recruitment.services.embedding_service import get_embedding
from apps.recruitment.services.pgvector_service import search_knowledge_base
from apps.recruitment.services.llm_service import call_llm


def _build_prompt(message, context_text):
    return f"""Anda adalah asisten HR yang menjawab pertanyaan tentang posisi rekrutmen.

Jawab HANYA berdasarkan KONTEKS di bawah ini.
Jika konteks kosong atau tidak mengandung informasi yang relevan, jawab dengan:
"Informasi untuk posisi ini tidak tersedia dalam database."
Jangan mengarang atau menggunakan pengetahuan di luar konteks.

KONTEKS:
{context_text}

PERTANYAAN:
{message}"""


def answer_from_knowledge_base(message, position_id):
    vector = get_embedding(message)
    chunks = search_knowledge_base(vector, position_id)

    if chunks:
        lines = []
        for c in chunks:
            category = c["payload"].get("category", "")
            text = c["payload"].get("text", "")
            lines.append(f"[{category}] {text}")
        context_text = "\n\n".join(lines)
    else:
        context_text = "Tidak ada data ditemukan."

    prompt = _build_prompt(message, context_text)
    reply = call_llm(prompt)

    return reply, bool(chunks), len(chunks)
