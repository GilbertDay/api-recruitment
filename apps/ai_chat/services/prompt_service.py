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