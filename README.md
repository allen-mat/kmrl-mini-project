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
│   │   ├── config.py          # settings (model, paths)
│   │   ├── routes/            # upload, search, documents
│   │   └── pipeline/          # convert, classify, summarize, embed, cad, llm
│   └── scripts/
│       └── organize_archive.py  # batch rename + sort existing files
├── frontend/                  # React + Vite (skeleton)
└── data/
    ├── samples/               # test docs
    ├── archive/               # raw messy input
    └── organized/             # auto-sorted output
```
