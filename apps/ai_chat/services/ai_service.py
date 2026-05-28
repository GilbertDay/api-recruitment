import requests
import json
import base64
from django.conf import settings
from .prompt_service import build_router_prompt, build_final_prompt, build_cv_refine_prompt, build_cv_pdf_direct_prompt


def call_llm(prompt):
    res = requests.post(
        f"{settings.NINEROUTER_URL}/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.NINEROUTER_API_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "model": settings.NINEROUTER_MODEL,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "stream": False
        }
    )

    data = res.json()

    if "error" in data:
        raise Exception(data["error"])

    if "choices" in data:
        return data["choices"][0]["message"]["content"]

    if "message" in data:
        return data["message"].get("content", "")

    if "response" in data:
        return data["response"]

    return str(data)

def call_gemini(prompt):
    url = f"{settings.GEMINI_URL}/chat/completions"
    if settings.GEMINI_API_KEY:
        url += f"?key={settings.GEMINI_API_KEY}"

    res = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {settings.GEMINI_API_KEY}",
            "api-key": settings.GEMINI_API_KEY,
            "Content-Type": "application/json"
        },
        json={
            "model": settings.GEMINI_MODEL,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "stream": False
        }
    )

    data = res.json()

    if "error" in data:
        raise Exception(data["error"])

    if "choices" in data:
        return data["choices"][0]["message"]["content"]

    if "message" in data:
        return data["message"].get("content", "")

    if "response" in data:
        return data["response"]

    return str(data)

def safe_json_load(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {
            "type": "info",
            "message": text
        }


def clean_json(text):
    return text.replace("```json", "").replace("```", "").strip()


def route(message, context):
    prompt = build_router_prompt(message, context)
    res = call_llm(prompt)
    # res = call_gemini(prompt)
    return safe_json_load(clean_json(res))


def final_answer(message, context, tool_result):
    prompt = build_final_prompt(message, context, tool_result)
    return call_llm(prompt)
    # return call_gemini(prompt)


def refine_cv(parsed_cv_data):
    """hasil parsing kirim ke AI untuk refactor"""
    prompt = build_cv_refine_prompt(parsed_cv_data)
    # res = call_gemini(prompt)
    res = call_llm(prompt)
    return safe_json_load(clean_json(res))


def call_gemini_with_pdf(pdf_bytes, prompt):
    """
    Kirim PDF langsung ke Gemini native API menggunakan inline_data (base64).
    Mengembalikan dict berisi 'content' (teks respons) dan 'usage_metadata' (info token).
    """
    pdf_b64 = base64.b64encode(pdf_bytes).decode('utf-8')

    # Gunakan native Gemini API (bukan OpenAI-compatible endpoint)
    # Format: https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
    base_url = settings.GEMINI_URL.replace('/openai', '').replace('/v1beta/openai', '/v1beta')
    if not base_url.endswith('/v1beta'):
        # Pastikan base_url berakhir dengan /v1beta
        if '/v1beta' not in base_url:
            base_url = 'https://generativelanguage.googleapis.com/v1beta'

    url = f"{base_url}/models/{settings.GEMINI_MODEL}:generateContent"
    if settings.GEMINI_API_KEY:
        url += f"?key={settings.GEMINI_API_KEY}"

    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {
                    "inline_data": {
                        "mime_type": "application/pdf",
                        "data": pdf_b64
                    }
                }
            ]
        }]
    }

    res = requests.post(
        url,
        headers={"Content-Type": "application/json"},
        json=payload
    )

    data = res.json()

    if "error" in data:
        raise Exception(f"Gemini API Error: {data['error']}")

    # Ekstrak konten respons
    content = ""
    if "candidates" in data and len(data["candidates"]) > 0:
        candidate = data["candidates"][0]
        if "content" in candidate and "parts" in candidate["content"]:
            content = candidate["content"]["parts"][0].get("text", "")

    # Ekstrak token usage metadata
    usage_metadata = data.get("usageMetadata", {})

    return {
        "content": content,
        "usage_metadata": usage_metadata,
        "raw_response": data
    }


def call_9router_with_pdf(pdf_bytes, prompt):
    """
    Kirim PDF ke 9Router (OpenAI-compatible) sebagai base64 image_url.
    Catatan: Ini adalah format eksperimental.
    """
    pdf_b64 = base64.b64encode(pdf_bytes).decode('utf-8')
    data_uri = f"data:application/pdf;base64,{pdf_b64}"

    payload = {
        "model": settings.NINEROUTER_MODEL,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_uri}}
                ]
            }
        ],
        "stream": False
    }

    res = requests.post(
        f"{settings.NINEROUTER_URL}/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.NINEROUTER_API_KEY}",
            "Content-Type": "application/json"
        },
        json=payload
    )

    data = res.json()

    if "error" in data:
        raise Exception(f"9Router API Error: {data['error']}")

    content = ""
    if "choices" in data and len(data["choices"]) > 0:
        content = data["choices"][0]["message"].get("content", "")

    usage = data.get("usage", {})

    return {
        "content": content,
        "usage_metadata": usage,
        "raw_response": data
    }


def refine_cv_pdf_direct(pdf_bytes, provider="gemini"):
    # Kirim PDF CV langsung ke Gemini tanpa parsing terlebih dahulu.
    # Mengembalikan dict berisi 'refined' (JSON hasil) dan 'token_info' (info penggunaan token).
    
    prompt = build_cv_pdf_direct_prompt()
    
    if provider == "9router":
        result = call_9router_with_pdf(pdf_bytes, prompt)
    else:
        result = call_gemini_with_pdf(pdf_bytes, prompt)

    content = result["content"]
    refined = safe_json_load(clean_json(content))

    return {
        "refined": refined,
        "token_info": result["usage_metadata"],
    }