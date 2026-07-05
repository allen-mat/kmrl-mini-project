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
uvicorn app.main:app --reload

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
python scripts/evaluate_search.py        # 21 curated queries, hit@k + MRR
```

Uses the same chunker/embedder as the app against an ephemeral index.
Current numbers on the frozen set: **95.2% hit@1, 100% hit@3, MRR 0.976**
(default 1200/150 chunking; 600-char chunks drop to 85.7% hit@1).

## Tests

```bash
cd backend && .venv/bin/python -m pytest tests/ -q
```
