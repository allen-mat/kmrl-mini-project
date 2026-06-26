# Research & Foundation Check (June 2026)

Done before Week 1 to confirm we're on the right path: what to reuse, what to
build, and what to adjust. TL;DR: **our stack matches 2026 best-practice for
local RAG.** One real strategic decision below (build vs. build-on-Paperless).

---

## ✅ Validation: our stack is the right one

The current scaffold — **Ollama + ChromaDB + a small embedding model + LoRA
fine-tune** — is exactly what 2026 write-ups call the best performant *local*
RAG stack. "Ollama + Chroma is the fastest and most flexible stack." We didn't
pick anything exotic; we picked the boring, proven path. Good.

Also confirmed: **for RAG, retrieval quality matters more than model size.** A
good embedding model + clean chunking + a 7B model beats a huge model with poor
retrieval. So our effort belongs in chunking/embeddings (P3) more than chasing a
bigger LLM — which is lucky, because 16GB caps model size anyway.

---

## 🔑 The one big decision: build our own vs. build on Paperless-ngx

**[Paperless-ngx](https://docs.paperless-ngx.com/)** is a mature, open-source,
fully self-hosted document management system. It already does a lot of what we
want: Tesseract OCR, full-text + tag search, auto-tagging, a web UI, a REST API,
multi-user — **all local, data never leaves your server.** In 2026 it can also be
wired to a local LLM (via *Paperless-GPT* / *Paperless-AI* + Ollama) for smarter
tagging and classification.

So we must answer honestly: **why build our own?**

| | Build our own (current scaffold) | Build on Paperless-ngx |
|---|---|---|
| Learning | High — we write the pipeline, RAG, fine-tune | Lower — mostly configuring a big Django/Docker app |
| Time to "working" | Slower | Faster (lots is done) |
| The fine-tune milestone | Central, ours | Awkward to bolt on |
| "We built this" story | Strong | Weaker (we configured an existing tool) |
| Robustness out of the box | We earn it | High immediately |
| Codebase to learn | Small, ours | Large, someone else's |

**Recommendation:** for a *learning* project whose centrepiece is a
**fine-tuned classifier** and understanding the pipeline end-to-end, **building
our own (current path) is justified.** BUT:
1. **Install Paperless-ngx early as a benchmark.** It's the obvious "prior art."
   Being able to say *"we evaluated Paperless-ngx and here's why we built a
   focused, fine-tuned alternative"* makes the project look informed, not naive.
2. **Steal its good ideas** — its tag/correspondent/doc-type model, its
   "learn-from-corrections" loop (it retrains as you fix mistakes), its folder
   conventions. We can borrow the *concepts* without inheriting the codebase.
3. **Keep it as a fallback.** If our timeline slips badly, Paperless-ngx + a
   local-LLM plugin is a credible plan B.

> Action: add "evaluate Paperless-ngx" as a small Week-1/2 task for one person.

---

## 🔧 Adjustments to make (small, not blockers)

### 1. Conversion order — MarkItDown-first vs Docling-first
Research consensus: **MarkItDown is ~50–100× faster and supports more formats;
Docling is more accurate on tables/structure** (its TableFormer model handles
merged cells, multi-column). Common pattern: *try MarkItDown first, fall back to
Docling when output quality is poor.*

Our `convert.py` currently does **Docling-first**. For KMRL — which has lots of
**tables** (finance sheets, engineering specs, maintenance logs) — table accuracy
genuinely matters, so Docling-first is defensible. **Decision for the team:**
- Keep **Docling-first** if table fidelity is the priority (likely yes), **or**
- Switch to **MarkItDown-first** if ingestion speed becomes painful on the M4.
- Either way the fallback chain already exists; this is a one-line reorder.

### 2. We may NOT need Colab at all — fine-tune locally
Confirmed: **QLoRA (4-bit) fine-tuning of a 7B model fits in 16GB** via MLX, "but
it will be tight." Memory tricks: smaller batch size, `--num-layers` (fewer
trained layers), shorter sequences, `--grad-checkpoint`. CLI is genuinely simple:
`mlx_lm.lora --model <4bit-model> --train --data ./data --iters 1000`.

**Implication:** we can likely do the **entire fine-tune locally**, meaning *even
the synthetic data never goes online either.* That's the strongest possible
privacy story ("nothing, ever, touches the internet"). Plan: **try MLX-LoRA
locally first**; only fall back to Colab (synthetic data only) if the M4 can't
cope. → update Week 6.

### 3. Embedding model choice is fine, revisit if needed
`bge-small` is a solid, light default. If search quality is weak in Week 7, the
cheap upgrade is a larger embedding model (e.g. bge-base) before touching the LLM
— remember: retrieval quality > model size.

---

## Tools worth knowing (reuse candidates)

| Tool | What it gives us | Use it? |
|------|------------------|---------|
| **Paperless-ngx** | Full local DMS: OCR, search, tagging, UI, API | Benchmark + idea source + plan B |
| **Ollama** | Run the LLM locally, one command | ✅ Yes (core) |
| **ChromaDB** | Local vector DB for semantic search | ✅ Yes (core) |
| **Docling** | High-accuracy doc→Markdown (tables!) | ✅ Yes (primary convert) |
| **MarkItDown** | Fast doc→Markdown, many formats | ✅ Yes (fast path/fallback) |
| **MLX / mlx-lm** | Local LoRA fine-tuning on Apple Silicon | ✅ Yes (Week 6) |
| **AnythingLLM / Open WebUI** | Polished local-RAG *apps* | ❌ Not core — but try one to see "good UX" |
| **LangChain / Haystack** | RAG frameworks | ⚠️ Optional — our pipeline is simple enough to not need them yet; revisit only if it gets complex |

> Note on LangChain/Haystack: powerful but add abstraction/learning overhead. For
> 4 beginners, our explicit small pipeline is *easier to understand and debug*.
> Don't adopt a framework until the hand-rolled version actually hurts.

---

## Bottom line

- The architecture is sound and modern — proceed with confidence.
- Make the **build-vs-Paperless** call deliberately; evaluating Paperless-ngx
  early makes us look informed and gives a plan B.
- Two easy wins from research: **fine-tune locally** (likely no cloud needed) and
  keep the **MarkItDown↔Docling** order as a conscious, swappable choice.

### Sources
- Paperless-ngx docs — https://docs.paperless-ngx.com/
- Self-host Paperless-ngx with local AI — https://dev.to/signal-weekly/self-host-paperless-ngx-with-local-ai-private-documents-better-search-zero-cloud-3mim
- Best local RAG stack (Ollama + Chroma) — https://markaicode.com/best/best-local-rag-stack/
- 15 best open-source RAG frameworks 2026 — https://www.firecrawl.dev/blog/best-open-source-rag-frameworks
- Docling vs MarkItDown — https://www.danilchenko.dev/posts/markitdown-vs-docling-vs-marker/
- MLX LoRA on Apple Silicon — https://insiderllm.com/guides/fine-tuning-mac-lora-mlx/
- Fine-tuning Qwen 7B on a MacBook — https://ryankemmer.medium.com/fine-tuning-a-qwen-7b-llm-on-my-macbook-pro-db7a5a3db0cb
