"""Thin client for the local LLM.

Keeping all model calls behind one `chat()` function means we can swap between
Ollama (the default HTTP backend) and MLX (in-process, used to run the
fine-tuned LoRA adapter) without touching the rest of the pipeline. The backend
is selected by `settings.llm_backend`.
"""
import json
import httpx

from app.config import settings

# One loaded MLX model per (model, adapter) pair, kept for the process lifetime
# so an eval run over the test set doesn't reload weights on every call.
_MLX_CACHE: dict = {}


def _mlx_chat(messages: list[dict], temperature: float) -> str:
    """Run one chat turn through the in-process MLX model (+ optional adapter)."""
    from mlx_lm import load, generate
    from mlx_lm.sample_utils import make_sampler

    key = (settings.mlx_model, settings.mlx_adapter_path or "")
    if key not in _MLX_CACHE:
        _MLX_CACHE[key] = load(
            settings.mlx_model,
            adapter_path=settings.mlx_adapter_path or None,
        )
    model, tokenizer = _MLX_CACHE[key]

    prompt = tokenizer.apply_chat_template(
        messages, add_generation_prompt=True, tokenize=False
    )
    text = generate(
        model, tokenizer, prompt,
        max_tokens=256,
        sampler=make_sampler(temp=temperature),
        verbose=False,
    )
    return text.strip()


def _ollama_chat(messages: list[dict], temperature: float,
                 json_mode: bool) -> str:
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


def chat(prompt: str, system: str | None = None, temperature: float = 0.2,
         json_mode: bool = False) -> str:
    """Send a single-turn prompt to the local model and return the text reply.

    Args:
        prompt: the user message.
        system: optional system instruction.
        temperature: lower = more deterministic (good for classification).
        json_mode: ask the model to emit valid JSON (Ollama `format=json`; the
            MLX backend has no such flag and relies on the prompt asking for it).
    """
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    if settings.llm_backend == "mlx":
        return _mlx_chat(messages, temperature)
    return _ollama_chat(messages, temperature, json_mode)


def chat_stream(prompt: str, system: str | None = None,
                temperature: float = 0.2):
    """Like chat(), but yields the reply incrementally (token chunks).

    Powers the streaming /ask endpoint so long local generations paint
    progressively instead of blocking for 20-30s.
    """
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    if settings.llm_backend == "mlx":
        from mlx_lm import load, stream_generate
        from mlx_lm.sample_utils import make_sampler

        key = (settings.mlx_model, settings.mlx_adapter_path or "")
        if key not in _MLX_CACHE:
            _MLX_CACHE[key] = load(
                settings.mlx_model,
                adapter_path=settings.mlx_adapter_path or None)
        model, tokenizer = _MLX_CACHE[key]
        full = tokenizer.apply_chat_template(
            messages, add_generation_prompt=True, tokenize=False)
        for resp in stream_generate(
                model, tokenizer, full, max_tokens=512,
                sampler=make_sampler(temp=temperature)):
            yield resp.text
        return

    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "stream": True,
        "options": {"temperature": temperature},
    }
    with httpx.stream("POST", f"{settings.llm_base_url}/api/chat",
                      json=payload, timeout=300) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line:
                continue
            piece = json.loads(line)
            delta = piece.get("message", {}).get("content", "")
            if delta:
                yield delta
            if piece.get("done"):
                return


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
