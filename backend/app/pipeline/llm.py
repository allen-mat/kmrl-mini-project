"""Thin client for the local LLM.

Keeping all model calls behind one `chat()` function means the rest of the
pipeline never knows where inference happens. Three backends, selected by
`settings.llm_backend`:

  ollama  — local HTTP daemon (default; the laptop story)
  mlx     — in-process Apple-silicon, used to run the fine-tuned LoRA adapter
  openai  — any OpenAI-compatible /v1/chat/completions server

The `openai` backend is the deployment lever, not a vendor choice: vLLM,
llama.cpp, TGI, LM Studio and Ollama itself all speak that wire format. It is
how the same code runs unchanged on a KMRL GPU server (vLLM serving a 30B
model) or against a rented GPU during development — one env var, no code
change. Data governance stays a deployment decision: point it at hardware the
data is allowed to reach.
"""
import json
import time

import httpx

from app import activity
from app.config import settings

log = activity.get_logger("llm")


def _log_call(model: str, seconds: float, prompt_tokens=None,
              out_tokens=None, load_s: float = 0.0, streamed: bool = False,
              gen_s: float | None = None):
    """One line per generation: what ran, how big, how fast.

    `gen_s` is time spent generating (Ollama's eval_duration); without it
    tok/s would be diluted by prompt reading and model load.
    """
    parts = [model]
    if prompt_tokens is not None and out_tokens is not None:
        parts.append(f"{prompt_tokens} → {out_tokens} tokens")
    parts.append(f"{seconds:.1f}s")
    if out_tokens and (gen_s or seconds) > 0:
        parts.append(f"{out_tokens / max(gen_s or seconds - load_s, 0.01):.0f}"
                     " tok/s")
    if load_s >= 1:
        parts.append(f"incl. {load_s:.1f}s model load")
    log.info("%s%s", "Streamed: " if streamed else "", " · ".join(parts),
             extra={"ms": seconds * 1000})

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
    t0 = time.perf_counter()
    text = generate(
        model, tokenizer, prompt,
        max_tokens=256,
        sampler=make_sampler(temp=temperature),
        verbose=False,
    )
    _log_call(f"mlx:{settings.mlx_model.split('/')[-1]}",
              time.perf_counter() - t0)
    return text.strip()


# Turning reasoning off is not one mechanism. Granite 4.2 honours the API's
# `think: false`; Qwen3 ignores it and instead reads a `/no_think` marker in
# the prompt itself, so asking only one way leaves the other family spending
# hundreds of hidden tokens per document. Both are applied — each is inert on
# a model that doesn't use it.
_NO_THINK_PROMPT_MODELS = ("qwen3",)


def _apply_no_think(messages: list[dict]) -> list[dict]:
    """Append Qwen3's soft switch to every user turn when thinking is off.

    Every turn, not just the last: a follow-up conversation must render its
    earlier turns exactly as they were first sent, or the server's prompt
    cache no longer matches and the whole prefix is read again.
    """
    if settings.llm_think:
        return messages
    model = settings.llm_model.lower()
    if not any(fam in model for fam in _NO_THINK_PROMPT_MODELS):
        return messages
    out = [dict(m) for m in messages]
    for m in out:
        if m["role"] == "user" and not m["content"].endswith("/no_think"):
            m["content"] = f"{m['content']} /no_think"
    return out


def _ollama_chat(messages: list[dict], temperature: float,
                 json_mode: bool, schema: dict | None = None) -> str:
    messages = _apply_no_think(messages)
    payload: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "stream": False,
        "keep_alive": settings.llm_keep_alive,
        "think": settings.llm_think,
        "options": {"temperature": temperature},
    }
    # A JSON *schema* constrains decoding token-by-token, so an enum field
    # cannot come back outside its list — that turns "validate then retry"
    # into "can't be wrong", and saves the retry generation. Plain `json`
    # only guarantees parseable output, not correct fields.
    if schema is not None:
        payload["format"] = schema
    elif json_mode:
        payload["format"] = "json"

    t0 = time.perf_counter()
    try:
        resp = httpx.post(
            f"{settings.llm_base_url}/api/chat", json=payload, timeout=180
        )
    except httpx.ConnectError as e:
        log.error("Cannot reach Ollama at %s — is it running? (ollama serve)",
                  settings.llm_base_url)
        raise RuntimeError("The local model server (Ollama) is not running") from e
    resp.raise_for_status()
    data = resp.json()
    _log_call(settings.llm_model, time.perf_counter() - t0,
              data.get("prompt_eval_count"), data.get("eval_count"),
              (data.get("load_duration") or 0) / 1e9,
              gen_s=(data.get("eval_duration") or 0) / 1e9 or None)
    return data["message"]["content"].strip()


def _openai_chat(messages: list[dict], temperature: float, json_mode: bool,
                 schema: dict | None = None) -> str:
    """One turn against any OpenAI-compatible /v1/chat/completions server."""
    payload: dict = {
        "model": settings.openai_model or settings.llm_model,
        "messages": messages,
        "temperature": temperature,
        "stream": False,
    }
    if schema is not None:
        # vLLM/TGI expose grammar-constrained decoding under this key; servers
        # that don't understand it fall back to plain JSON mode below.
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "result", "schema": schema,
                            "strict": True},
        }
    elif json_mode:
        payload["response_format"] = {"type": "json_object"}

    t0 = time.perf_counter()
    resp = httpx.post(f"{settings.openai_base_url}/chat/completions",
                      json=payload, headers=_openai_headers(), timeout=180)
    if resp.status_code == 400 and schema is not None:
        # Server doesn't support json_schema — degrade to plain JSON mode.
        payload["response_format"] = {"type": "json_object"}
        resp = httpx.post(f"{settings.openai_base_url}/chat/completions",
                          json=payload, headers=_openai_headers(), timeout=180)
    resp.raise_for_status()
    data = resp.json()
    usage = data.get("usage") or {}
    _log_call(payload["model"], time.perf_counter() - t0,
              usage.get("prompt_tokens"), usage.get("completion_tokens"))
    return data["choices"][0]["message"]["content"].strip()


def _openai_headers() -> dict:
    h = {"Content-Type": "application/json"}
    if settings.openai_api_key:
        h["Authorization"] = f"Bearer {settings.openai_api_key}"
    return h


def chat(prompt: str, system: str | None = None, temperature: float = 0.2,
         json_mode: bool = False, schema: dict | None = None) -> str:
    """Send a single-turn prompt to the local model and return the text reply.

    Args:
        prompt: the user message.
        system: optional system instruction.
        temperature: lower = more deterministic (good for classification).
        json_mode: ask the model to emit valid JSON (Ollama `format=json`; the
            MLX backend has no such flag and relies on the prompt asking for it).
        schema: a JSON schema to constrain decoding with. Stronger than
            json_mode — enum fields become unrepresentable when wrong.
            Ignored by the MLX backend.
    """
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    return chat_messages(messages, temperature, json_mode, schema)


def chat_messages(messages: list[dict], temperature: float = 0.2,
                  json_mode: bool = False, schema: dict | None = None) -> str:
    """chat() for a whole conversation (system/user/assistant turns)."""
    if settings.llm_backend == "mlx":
        return _mlx_chat(messages, temperature)
    if settings.llm_backend == "openai":
        return _openai_chat(messages, temperature, json_mode, schema)
    return _ollama_chat(messages, temperature, json_mode, schema)


def parse_json(raw: str) -> dict:
    """Parse a JSON reply, recovering an object wrapped in prose."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end != -1:
            return json.loads(raw[start : end + 1])
        raise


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
        t0 = time.perf_counter()
        for resp in stream_generate(
                model, tokenizer, full, max_tokens=512,
                sampler=make_sampler(temp=temperature)):
            yield resp.text
        _log_call(f"mlx:{settings.mlx_model.split('/')[-1]}",
                  time.perf_counter() - t0, None, None, streamed=True)
        return

    if settings.llm_backend == "openai":
        payload = {
            "model": settings.openai_model or settings.llm_model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }
        t0 = time.perf_counter()
        with httpx.stream("POST",
                          f"{settings.openai_base_url}/chat/completions",
                          json=payload, headers=_openai_headers(),
                          timeout=300) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    _log_call(payload["model"], time.perf_counter() - t0,
                              streamed=True)
                    return
                try:
                    delta = (json.loads(data)["choices"][0]
                             .get("delta", {}).get("content"))
                except (json.JSONDecodeError, KeyError, IndexError):
                    continue
                if delta:
                    yield delta
        return

    payload = {
        "model": settings.llm_model,
        "messages": _apply_no_think(messages),
        "stream": True,
        "keep_alive": settings.llm_keep_alive,
        "think": settings.llm_think,
        "options": {"temperature": temperature},
    }
    t0 = time.perf_counter()
    try:
        with httpx.stream("POST", f"{settings.llm_base_url}/api/chat",
                          json=payload, timeout=300) as r:
            r.raise_for_status()
            first = None
            for line in r.iter_lines():
                if not line:
                    continue
                piece = json.loads(line)
                delta = piece.get("message", {}).get("content", "")
                if delta:
                    if first is None:
                        first = time.perf_counter() - t0
                        log.debug("First token after %.1fs", first)
                    yield delta
                if piece.get("done"):
                    _log_call(settings.llm_model, time.perf_counter() - t0,
                              piece.get("prompt_eval_count"),
                              piece.get("eval_count"),
                              (piece.get("load_duration") or 0) / 1e9,
                              streamed=True,
                              gen_s=(piece.get("eval_duration") or 0) / 1e9
                              or None)
                    return
    except httpx.ConnectError as e:
        log.error("Cannot reach Ollama at %s — is it running? (ollama serve)",
                  settings.llm_base_url)
        raise RuntimeError("The local model server (Ollama) is not running") from e


def chat_json(prompt: str, system: str | None = None,
              schema: dict | None = None) -> dict:
    """Convenience wrapper that parses a JSON reply, with a safe fallback."""
    raw = chat(prompt, system=system, temperature=0.0, json_mode=True,
               schema=schema)
    return parse_json(raw)
