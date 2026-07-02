# KMRL Document Intelligence

*A local-first AI system that makes KMRL's document archive findable, summarized, classified and auto-organized.*

Allen Mathew John (U2409008) · Benedict Shaji (U2409019) · Bharat Shain (U2409022) · Hariprasad Sunilkumar (U2409031)  
Dept. of CSBS, Semester 5 · Rajagiri School of Engineering & Technology

---


## 01. Project Title

A local-first AI system for automated search, classification and organization of KMRL's institutional documents.

In association with Kochi Metro Rail Limited (KMRL).

Dept. of CSBS, Semester 5 · Rajagiri School of Engineering & Technology.

Allen Mathew John (U2409008) · Benedict Shaji (U2409019) · Bharat Shain (U2409022) · Hariprasad Sunilkumar (U2409031).


## 02. Problem Statement & Need

KMRL's archive spans many departments — reports, maintenance logs, safety circulars, invoices, correspondence and CAD drawings.

• Scattered, inconsistently named and hard to search.

• Key information locked inside scanned PDFs keyword search can't read.

• Documents are confidential — cloud AI is not an option.

The need: make it all findable and organized, fully offline.


## 03. Proposed Solution

A local-first system on commodity hardware (M4 Air, 16 GB) — data never leaves the premises. Five capabilities:

• Normalize — every format (PDF, DOCX, XLSX, scans, email) → clean Markdown.

• Classify — auto-tag {department, type, date} with a fine-tuned model.

• Summarize — short summary + key points via a local LLM.

• Search — semantic (RAG) search across the whole archive.

• Auto-organize — batch-rename and sort messy folders.

CAD drawings are catalogued, never converted — originals stay untouched.


## 04. Methodology / Technologies

Pipeline: ingest → normalize → chunk → embed → store → classify + summarize → search & auto-organize.

• Backend: FastAPI (Python).

• Local LLM: Qwen2.5-7B (4-bit) via Ollama / MLX.

• Embeddings: bge-small · Vector store: ChromaDB.

• Convert: Docling + MarkItDown + Tesseract OCR + PyMuPDF.

• Fine-tune: QLoRA via MLX locally (Colab fallback).

• Frontend: React + Vite + Tailwind.


## 05. Novelty & Expected Outcome

**Novelty**

• Local-first, zero-cloud privacy — nothing ever touches the internet.

• A domain-specific fine-tuned classifier, not generic tagging.

• Catalogue-don't-convert handling of CAD drawings.

• Retrieval-first design — invest in embeddings over a bigger model.

**Expected outcome**

• A chaotic archive becomes a findable, auto-organized, semantically searchable knowledge base — evaluated, and running fully offline.


## 06. Feasibility & References

**Feasibility**

• Hardware-proven: 7–8B runs in ~5–6 GB; QLoRA fits in 16 GB via MLX.

• Proven stack: Ollama + ChromaDB + embeddings + LoRA (2026 best practice).

• Realistic 6–8 week roadmap; Paperless-ngx evaluated as plan B.

**References**

• Paperless-ngx — docs.paperless-ngx.com

• Local RAG stack — markaicode.com/best/best-local-rag-stack

• Docling vs MarkItDown — danilchenko.dev

• MLX LoRA — insiderllm.com
