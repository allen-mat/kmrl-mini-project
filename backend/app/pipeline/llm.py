"""Thin client for the local LLM (Ollama HTTP API by default).

Keeping all model calls behind one function means we can swap Ollama for an
MLX server, or a fine-tuned adapter, without touching the rest of the pipeline.
"""
import json
import httpx

from app.config import settings


def chat(prompt: str, system: str | None = None, temperature: float = 0.2,
         json_mode: bool = False) -> str:
    """Send a single-turn prompt to the local model and return the text reply.

    Args:
        prompt: the user message.
        system: optional system instruction.
        temperature: lower = more deterministic (good for classification).
        json_mode: ask the model to emit valid JSON (Ollama `format=json`).
    """
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature},
    }
    if json_mode:
        payload["format"] = "json"

    resp = httpx.post(
        f"{settings.llm_base_url}/api/chat", json=payload, timeout=120
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"].strip()


def chat_json(prompt: str, system: str | None = None) -> dict:
    """Convenience wrapper that parses a JSON reply, with a safe fallback."""
    raw = chat(prompt, system=system, temperature=0.0, json_mode=True)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Model occasionally wraps JSON in prose; try to recover the object.
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end != -1:
            return json.loads(raw[start : end + 1])
        raise
