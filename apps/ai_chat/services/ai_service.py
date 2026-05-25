import requests
import json
from django.conf import settings
from .prompt_service import build_router_prompt, build_final_prompt, build_cv_refine_prompt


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