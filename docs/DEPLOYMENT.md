# Where this system runs — laptop, KMRL server, or cloud

The M4 Air is a *development* constraint, not the product's constraint. KMRL
runs central computing; the deployment target is a server, and the model
should be sized for that server rather than for the laptop it was written on.
This document explains the one switch that makes that true, and what changes
at each rung.

## The rule that decides everything

There is exactly one hard constraint, and it is about **data**, not about
hardware:

> Real KMRL documents may only reach hardware KMRL controls.
> Synthetic documents may go anywhere.

"Cloud" is not one thing, and collapsing it into one thing is what makes this
question feel harder than it is. Three different things get called cloud here:

| | Who owns the hardware | Real KMRL docs allowed? | What it's for |
|---|---|---|---|
| **A. On-prem GPU server** | KMRL | **Yes** | The actual production deployment |
| **B. Rented GPU** (RunPod, Lambda, Colab) | A vendor | **No** — synthetic only | Fine-tuning, evaluation, experiments |
| **C. Hosted LLM API** (Claude, GPT, Gemini) | A vendor | **No** — synthetic only | Measuring the quality ceiling |

A GPU box sitting in a KMRL server room is "cloud" in the sense the question
usually means — someone else's much better machine — while remaining fully
on-prem for data-governance purposes. That is the deployment target. It is not
a compromise of the air-gapped story; it *is* the air-gapped story, just on
hardware that isn't a laptop.

## The switch

`llm_backend` selects where inference happens. Nothing else in the pipeline
knows or cares.

```bash
# 1. Laptop (default) — Ollama on this machine
uvicorn app.main:app

# 2. KMRL GPU server — vLLM, any model that fits the card
KMRL_LLM_BACKEND=openai \
KMRL_OPENAI_BASE_URL=http://kmrl-gpu.internal:8000/v1 \
KMRL_OPENAI_MODEL=Qwen/Qwen3-32B-Instruct \
    uvicorn app.main:app

# 3. Fine-tuned adapter, in-process on Apple silicon
KMRL_LLM_BACKEND=mlx KMRL_MLX_ADAPTER_PATH=data/adapters/hard_v2 \
    uvicorn app.main:app
```

On the server side, that endpoint is one command:

```bash
vllm serve Qwen/Qwen3-32B-Instruct --port 8000
```

vLLM, llama.cpp's server, TGI, LM Studio and Ollama itself all speak the
OpenAI wire format, so option 2 covers every self-hosted runtime without
further code. The same env vars also point at a rented GPU or a hosted API —
which is why the *data* rule above, not the code, is what keeps the deployment
honest.

## What actually gets faster on a server

Measured on this M4 Air (16 GB), qwen3:8b via Ollama, on the 15-document
demo corpus (mixed PDF / DOCX / TXT / MD, so every file pays a real
conversion cost):

| Stage | Laptop | Why |
|---|---|---|
| Classify one document | ~5 s | median over the frozen 21-doc set, thinking off |
| **Per document, end to end** | **~37 s** | convert + classify + summarize + embed, serialized |
| First search after startup | ~27 s | embedder + reranker cold load |
| Warm search | ~1.5 s | mostly cross-encoder rerank |
| Grounded answer (Ask) | ~10 s | retrieval + generation |

The end-to-end figure is the one that matters for the archive job: a
10,000-document backlog is about **100 hours** of wall clock on the laptop,
single-threaded, because `_WORK_LOCK` in `routes/upload.py` serializes the
pipeline and the local model can only serve one request at a time anyway.

**These numbers assume the machine is not swapping.** On 16 GB, running a
second demo alongside this one pushed an Ask from 10 s to 1,125 s. Check
`sysctl vm.swapusage` before trusting any timing taken on a busy laptop.

A single A100/H100-class card running vLLM changes two things at once:
continuous batching (dozens of documents in flight instead of one) and far
faster prefill. That turns a multi-day backlog into a lunch break. **This, not
model quality, is the strongest argument for a server** — quality gains from a
bigger model are worth a few points; throughput gains are worth two orders of
magnitude.

To exploit it, raise the concurrency that the laptop deliberately caps:
`_WORK_LOCK` exists because one local model serializes anyway, so on a batched
server it becomes the bottleneck rather than a protection.

## What to run on which rung

| Deployment | Model | RAM/VRAM | Notes |
|---|---|---|---|
| Laptop (dev) | granite4.2:3b or qwen3:8b | ~3–6 GB | What we measure against |
| Small on-prem box (no GPU) | granite4.2:3b | ~3 GB | CPU-only viable |
| On-prem, 1× 24 GB GPU | Qwen3-14B / Granite 4.2 30B (4-bit) | ~18 GB | The realistic KMRL target |
| On-prem, 1× 80 GB GPU | Qwen3-32B+ | ~40 GB | Comfortable headroom, big batches |

## Fine-tuning is the one place to rent a GPU today

Training is a *synthetic-data* activity, so rung B is unambiguously allowed —
and it's where the laptop hurts most. The current LoRA run takes ~70 minutes
on this machine, which is slow enough that the training set has stayed small
(152 examples) and the hyperparameters have effectively gone untuned. An hour
of rented A100 is a few dollars and removes both limits at once. Bring the
adapter back and serve it locally; nothing about the inference story changes.

## What NOT to move to a hosted API

Routing production inference through a hosted API would trade away the single
property that makes this project defensible for a public transit authority:
documents never leave the premises. Keep hosted models for one narrow,
genuinely useful job — **measuring the ceiling**. Run the frozen *synthetic*
test set through a frontier model and record the number. It tells you how much
accuracy the local deployment is actually giving up, which is the difference
between "our local model scores 90%" and "our local model scores 90% where the
best available model scores 94%, at zero marginal cost and full data
sovereignty". The second sentence is a much stronger result, and you can only
write it if you measured it.
