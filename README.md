# KMRL Document Intelligence — Mini Project

A local-first document intelligence system for **Kochi Metro Rail Limited (KMRL)**.
KMRL handles a large, messy archive of documents across many departments —
engineering reports, maintenance logs, safety circulars, vendor invoices,
correspondence, and CAD drawings. They are scattered, inconsistently named, and
hard to search. This project ingests that chaos and makes it **findable,
summarized, classified, and auto-organized** — running locally on an M4 MacBook
Air (16 GB), with one cloud GPU run for fine-tuning.

## What it does

1. **Normalize** — converts heterogeneous formats (PDF, DOCX, XLSX, scans, email)
   into clean Markdown, the common substrate for everything downstream.
   *(CAD/DWG is the exception — see below.)*
2. **Classify** — auto-tags each document with `{department, doc-type, date}`.
   This is the part we **fine-tune** (LoRA) on a KMRL-specific dataset.
3. **Summarize** — short summary + key points via a local LLM.
4. **Search** — semantic search (RAG) across the whole archive via embeddings.
5. **Auto-organize** — a batch job that renames + sorts an existing messy folder
   into a consistent structure.
6. **Ask by voice** — the Ask box has a Speak button. The recording is
   transcribed on this machine by Whisper base.en on the CPU (~150 MB, 7 s of
   speech in under 1 s on the M4 Air); nothing goes to a cloud speech API.
   Turn it off with `KMRL_WHISPER_MODEL=""`.

### CAD / engineering drawings — catalogue, don't convert
DWG/CAD files are **not** converted to Markdown (lossy conversion on engineering
drawings is dangerous). Instead we extract title-block metadata + annotations,
generate a preview, and index *that* so the drawing is queryable. The original
file is never transformed.

## Stack

- **Backend:** FastAPI (Python)
- **LLM:** local — Qwen2.5-7B-Instruct (4-bit) via Ollama or MLX
- **Embeddings:** bge-small (local, <1 GB)
- **Vector store:** ChromaDB
- **Convert:** Docling / MarkItDown + Tesseract OCR (English) + PyMuPDF
- **Frontend:** React + Vite + Tailwind (skeleton)

## Hardware reality (M4 Air, 16 GB, 256 GB)
- Running a 7–8B model (Q4): fine (~5–6 GB RAM). Use **MLX** for best efficiency.
- LoRA fine-tuning: tight locally — do the one training run on **Google Colab (free T4)**,
  bring the adapter back, run inference 100% locally.
- Storage is a real limit — manage model files and datasets carefully.

## 6–8 week roadmap

| Week | Goal |
|------|------|
| 1 | Setup + local model running + extract text from sample docs |
| 2 | OCR + convert-to-Markdown pipeline for all formats |
| 3 | RAG: chunk → embeddings → ChromaDB → semantic search |
| 4 | Summarization + minimal React/FastAPI UI |
| 5 | Classification via prompting + build labeled dataset |
| 6 | LoRA fine-tune the classifier (Colab), load adapter locally |
| 7 | Evaluate (accuracy, search quality), tune, polish |
| 8 | Buffer: hardening, edge cases, writeup |

## Getting started

**Demo in one command** (checks the LLM, seeds samples, starts everything):

```bash
scripts/demo.sh            # then open http://localhost:4173
# sign in: admin/admin@2026 · officer/officer@2026 · viewer/viewer@2026
# drop any PDF/DOCX/TXT into data/inbox/ — it ingests itself
```

Manual setup:

```bash
# 1. Local model (option A: Ollama — simplest)
brew install ollama
ollama serve &
ollama pull qwen2.5:7b-instruct

# 2. Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_models.py   # once, online: embedder, reranker, Docling
uvicorn app.main:app --reload       # runs fully offline from here on

# 3. Try the pipeline on a sample
#   drop files into data/samples/ then:
python scripts/organize_archive.py data/samples
```

## Layout

```
kmrl-mini-project/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI entrypoint
│   │   ├── config.py          # settings (model, paths, taxonomy)
│   │   ├── store.py           # SQLite document store (records, stats)
│   │   ├── routes/            # upload, search, documents, organize
│   │   └── pipeline/          # convert, classify, summarize, embed, cad, llm
│   ├── scripts/
│   │   ├── organize_archive.py     # batch rename + sort (CLI)
│   │   ├── generate_dataset.py     # synthetic labeled dataset (Week 5)
│   │   ├── export_finetune_data.py # dataset -> MLX-LM chat format (Week 6)
│   │   └── evaluate_classifier.py  # baseline/after accuracy + confusion
│   └── tests/                 # pytest suite (no LLM needed)
├── frontend/                  # React + Vite + Tailwind — 7 screens:
│                              #   Search / Ask / Upload / Documents /
│                              #   Organize / Insights / System
└── data/
    ├── samples/               # test docs
    ├── archive/               # raw messy input
    ├── organized/             # auto-sorted output (copies only)
    ├── dataset/               # synthetic train/test JSONL (generated)
    └── results/               # evaluation reports (generated)
```

## API

| Endpoint | What it does |
|---|---|
| `POST /upload` | file → convert → classify → summarize → index |
| `GET /search?q=` | semantic search, grouped per document |
| `POST /ask` | RAG Q&A: grounded answer with numbered citations |
| `POST /ask/stream` | same, streamed token-by-token (SSE) |
| `GET/DELETE /ask/conversations…` | per-user chat threads with history |
| `POST /ask/transcribe` | spoken question → text (local Whisper base.en, CPU) |
| `POST /rti/stream` | RTI reply draft with citations, streamed (SSE) |
| `POST /auth/login` | role-based login (viewer / officer / admin) |
| `GET /auth/audit` | who did what, when (admin) |
| `GET /documents` | list processed docs (filter by dept/type) |
| `GET /documents/{id}` | full record: summary, key points, markdown |
| `GET /documents/stats` | totals, monthly timeline, confidence, corrections |
| `POST /organize/plan` | dry-run rename/sort plan for a folder |
| `POST /organize/apply` | execute the plan (copies, never moves) |
| `GET /documents/duplicates` | near-duplicate pairs (embedding cosine) |
| `GET /documents/export.csv` | archive inventory as CSV |
| `GET /documents/{id}/markdown` | normalized Markdown as a download |
| `GET /documents/{id}/similar` | related documents by embedding |
| `GET /documents/actions` | deadlines extracted across the archive |
| `GET /documents/review` | low-confidence docs awaiting human review |
| `PATCH /documents/{id}/labels` | human label fix (store + index metadata) |
| `GET /documents/corrections/export.jsonl` | corrections as training-format JSONL |
| `GET /system` | backend/model/adapter/index — proves local-only |

## The fine-tune loop (Weeks 5–6)

```bash
cd backend
python scripts/generate_dataset.py --per-class 8   # synthetic labeled corpus
python scripts/evaluate_classifier.py --label baseline   # "before" number
python scripts/export_finetune_data.py             # MLX chat-format JSONL
scripts/train_and_eval.sh                          # train LoRA + eval base & adapter
```

`train_and_eval.sh` trains with `mlx_lm lora` (~70 min on the M4 Air), then
measures the base 4-bit model and the adapter on the same frozen test set as
the Ollama baseline — apples-to-apples numbers.

### Results (frozen 21-doc hard test set)

| metric | base 4-bit | v1 adapter (19 examples) | v2 adapter (152 examples) |
|---|---|---|---|
| department | 85.7% | 85.7% | **100.0%** |
| doc type | **95.2%** | 95.2% | 90.5% |
| joint | 81.0% | 81.0% | **90.5%** |

Two lessons the numbers teach: (1) 19 training examples fine-tune nothing —
v1 memorized its tiny train set (train loss 0.019) and transferred zero;
(2) with 152 examples the adapter generalizes, and *early stopping picks the
win* — val loss bottomed at iter 300 (0.637) and was already degrading by
iter 400 (0.702), so the shipped `data/adapters/hard_v2` is the iter-300
checkpoint, not the last one. Full reports in `data/results/`.

To serve the fine-tuned classifier in the app:

```bash
KMRL_LLM_BACKEND=mlx KMRL_MLX_ADAPTER_PATH=data/adapters/hard_v2 \
    uvicorn app.main:app --port 8000
```

## Search relevance (Week 7)

```bash
python scripts/evaluate_search.py --mode pipeline   # the number to quote
python scripts/evaluate_search.py                   # embedder/chunker only
```

Two modes, because they answer different questions. `--mode pipeline` runs the
retrieval the app actually performs (query prefix → vector ∪ BM25 → blend →
cross-encoder rerank). Plain `--mode vector` isolates the embedder and
chunker, which is what you want when sweeping chunk sizes.

Measured on the frozen 21-query set (42 docs):

| | hit@1 | hit@3 | MRR |
|---|---|---|---|
| vector only | 85.7% | 100% | 0.921 |
| **full pipeline** | **90.5%** | **100%** | **0.952** |

The hybrid + rerank stack is worth about one document out of 21 here — a real
but unproven gain, since one document is well inside the noise of a 21-query
set. Do not read it as validation of the reranker; read it as "this test set
is too small to validate anything", and grow the query set before tuning
retrieval further.

> An earlier README quoted **95.2% hit@1**. That number was measured in
> vector-only mode against the *pre-overhaul* chunker and no longer
> reproduces on this code (the same mode now scores 85.7%). It has been
> replaced above rather than carried forward.

## Choosing a model

```bash
python scripts/compare_models.py                     # default candidates
python scripts/compare_models.py --models a b c      # your own shortlist
```

Runs the frozen test set through several models back-to-back and reports
accuracy *and* median latency together, because model choice is a two-axis
decision. Every score comes with a 95% Wilson interval — on a 21-document set
one document is 4.8 points, so two models that look separated usually are not.

Measured on this M4 Air (16 GB), thinking disabled, schema-constrained, on the
frozen 21-document test set:

| model | dept | doc type | joint | 95% CI (joint) | median s/doc | disk |
|---|---|---|---|---|---|---|
| **qwen3:8b** | **100.0%** | 90.5% | **90.5%** | 71–97% | 5.06 | 5.2 GB |
| qwen3:4b | 90.5% | **95.2%** | 85.7% | 65–95% | 6.79 | 2.5 GB |
| qwen2.5:7b-instruct *(previous default)* | 85.7% | 95.2% | 81.0% | 60–92% | 4.56 | 4.7 GB |
| granite4.2:3b | 76.2% | 85.7% | 61.9% | 41–79% | 2.68 | 2.2 GB |

**The result worth reading twice:** base `qwen3:8b` scores 100.0 / 90.5 / 90.5
— identical to the LoRA-fine-tuned `hard_v2` adapter, with no training at all.
The entire measured gain of the fine-tune is available by changing one model
name. That does not make the fine-tune worthless, but it does relocate its
value: the honest comparison is now *fine-tuned qwen3:8b* against *base
qwen3:8b*, and the old base (qwen2.5-7b) is simply an outdated starting point.

Read the intervals before acting on the ranking: 90.5% and 81.0% are two
documents apart on a 21-document set, and every interval here overlaps every
other. The table is a shortlist. Grow the test set (`generate_dataset.py
--append`) before treating any of it as a ranking.

Three things this measurement changed:

**Turn thinking off.** Qwen3 and Granite 4.2 reason before answering by
default. On classification that is pure latency — granite4.2:3b took **43 s
per document** with thinking on and **2.7 s** with it off, for the same
labels. `KMRL_LLM_THINK=false` is the default for this reason. The switch is
not one mechanism: Granite honours the API's `think: false`, Qwen3 ignores it
and reads a `/no_think` marker in the prompt. Both are applied.

**Constrain the decoding, don't validate the output.** `classify()` now sends
a JSON schema whose `department` and `doc_type` are enums, so a label outside
the taxonomy is unrepresentable rather than caught-and-retried. The retry path
remains for backends that ignore schemas (MLX).

**Send the tail, not just the head.** The classifier excerpted the first 4000
characters. On a long letter the department is often identifiable only from
the signature block at the very end ("for Chief Safety Officer"), so the
excerpt is now head + tail.

## Tests

```bash
cd backend && .venv/bin/python -m pytest tests/ -q
```
