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


def _ninerouter_post(model, messages, timeout=90):
    res = requests.post(
        f"{settings.NINEROUTER_URL}/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.NINEROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={"model": model, "messages": messages, "stream": False},
        timeout=timeout,
    )
    res.raise_for_status()
    data = res.json()
    if "error" in data:
        raise Exception(f"NineRouter error: {data['error']}")
    return data["choices"][0]["message"]["content"]


def call_llm(prompt):
    return _ninerouter_post(
        settings.NINEROUTER_MODEL,
        [{"role": "user", "content": prompt}],
    )


def call_llm_json(prompt):
    """Same as call_llm but parses and returns JSON dict."""
    return _safe_json(call_llm(prompt))


def call_pdf_llm(pdf_bytes, prompt):
    reader = PdfReader(BytesIO(pdf_bytes))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    return _ninerouter_post(
        settings.NINEROUTER_MODEL,
        [{"role": "user", "content": f"{prompt}\n\nCV TEXT:\n{pdf_text}"}],
        timeout=120,
    )


def call_pdf_llm_json(pdf_bytes, prompt):
    return _safe_json(call_pdf_llm(pdf_bytes, prompt))
