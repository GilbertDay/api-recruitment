import base64
import json
import logging
from io import BytesIO

import requests
from django.conf import settings
from pypdf import PdfReader

logger = logging.getLogger(__name__)


def _clean_json(text):
    return text.replace("```json", "").replace("```", "").strip()


def _safe_json(text):
    try:
        return json.loads(_clean_json(text))
    except json.JSONDecodeError:
        return {"error": "invalid_json", "raw": text}


def _gemini_base_url():
    url = settings.GEMINI_URL
    url = url.replace('/v1beta/openai', '/v1beta').replace('/openai', '')
    if '/v1beta' not in url:
        url = 'https://generativelanguage.googleapis.com/v1beta'
    return url


def _call_gemini_text(prompt):
    url = f"{_gemini_base_url()}/models/{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
    res = requests.post(
        url,
        json={"contents": [{"parts": [{"text": prompt}]}]},
        headers={"Content-Type": "application/json"},
        timeout=90,
    )
    res.raise_for_status()
    data = res.json()
    if "error" in data:
        raise Exception(f"Gemini error: {data['error']}")
    return data["candidates"][0]["content"]["parts"][0]["text"]


def _call_minimax_text(prompt):
    res = requests.post(
        f"{settings.NINEROUTER_URL}/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.NINEROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": settings.MINIMAX_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
        timeout=90,
    )
    res.raise_for_status()
    data = res.json()
    if "error" in data:
        raise Exception(f"MiniMax error: {data['error']}")
    return data["choices"][0]["message"]["content"]


def call_llm(prompt):
    """Text prompt: Gemini 2.5 Flash primary, MiniMax-M2.7-Highspeed fallback."""
    try:
        return _call_gemini_text(prompt)
    except Exception as e:
        logger.warning("Gemini text call failed (%s), falling back to MiniMax", e)
        return _call_minimax_text(prompt)


def call_llm_json(prompt):
    """Same as call_llm but parses and returns JSON dict."""
    return _safe_json(call_llm(prompt))


def _call_gemini_with_pdf(pdf_bytes, prompt):
    pdf_b64 = base64.b64encode(pdf_bytes).decode("utf-8")
    data_uri = f"data:application/pdf;base64,{pdf_b64}"
    res = requests.post(
        f"{settings.NINEROUTER_URL}/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.NINEROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": settings.NINEROUTER_MODEL,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_uri}},
                ],
            }],
            "stream": False,
        },
        timeout=120,
    )
    res.raise_for_status()
    data = res.json()
    if "error" in data:
        raise Exception(f"Gemini PDF error: {data['error']}")
    return data["choices"][0]["message"]["content"]


def _extract_pdf_text(pdf_bytes):
    reader = PdfReader(BytesIO(pdf_bytes))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def call_pdf_llm(pdf_bytes, prompt):
    """
    Send PDF to Gemini multimodal.
    Fallback: extract text via pypdf → send text to MiniMax.
    """
    try:
        return _call_gemini_with_pdf(pdf_bytes, prompt)
    except Exception as e:
        logger.warning("Gemini PDF call failed (%s), extracting text for MiniMax fallback", e)
        text = _extract_pdf_text(pdf_bytes)
        return _call_minimax_text(f"{prompt}\n\nCV TEXT:\n{text}")


def call_pdf_llm_json(pdf_bytes, prompt):
    return _safe_json(call_pdf_llm(pdf_bytes, prompt))
