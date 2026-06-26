# KMRL Document Intelligence — Roadmap & Task Breakdown

A shared plan for a **4-person team** over **6–8 weeks**, built with AI (Claude)
assistance. Nobody needs prior ML experience — the architecture is already
decided; this is about building, learning, and integrating piece by piece.

---

## 🔒 Hard rules (read first, never break)

1. **Real KMRL data NEVER goes online.** No real documents, quotes, or pricing
   to Colab, any API, or any cloud service. All inference runs locally.
2. **Fine-tuning uses SYNTHETIC / anonymized data only.** We generate
   KMRL-*style* fake documents to train on. Real docs are only ever processed
   locally. (This keeps the "air-gapped / on-prem" story intact.)
3. **CAD/engineering files are catalogued, never converted.** No lossy
   transforms on engineering drawings.
4. **The archive organizer copies, never moves/deletes** originals.

---

## Team roles

| Person | Owns | Files |
|--------|------|-------|
| **P1 — Ingestion / OCR** | Getting any file into clean Markdown | `pipeline/convert.py`, `pipeline/cad.py` |
| **P2 — AI core** | Classification + summarization + the fine-tune | `pipeline/classify.py`, `pipeline/summarize.py`, `pipeline/llm.py`, training |
| **P3 — Search / RAG** | Embeddings, vector search, the organizer | `pipeline/embed.py`, `pipeline/organize.py`, `scripts/organize_archive.py` |
| **P4 — Frontend / API** | UI + wiring the API together + demo | `frontend/`, `app/routes/`, `app/main.py` |

> Keep **P4 loosely as "integrator"** — the person who makes sure all four
> slices actually fit together each week.

---

## Week-by-week

### Week 1 — Setup & first contact
**Everyone:** install the toolchain, get the repo running, understand the layout.
- [ ] Install: `brew install ollama tesseract`, `ollama pull qwen2.5:7b-instruct`
- [ ] `pip install -r backend/requirements.txt` in a venv
- [ ] Run `uvicorn app.main:app --reload`, open `/docs`, hit `/health`
- [ ] **P1**: collect 10–15 varied sample docs (PDF, scan, DOCX, XLSX) into `data/samples/`
- [ ] **P2**: confirm the model responds — call `llm.chat("hello")` from a Python shell
- [ ] **P3**: read `embed.py`, understand chunk → embed → search
- [ ] **P4**: read `main.py` + routes, sketch the 4 screens on paper

**Milestone:** the API starts, `/health` says `llm_reachable: true`.

### Week 2 — Ingestion → Markdown for all formats
- [ ] **P1**: get `convert.to_markdown()` working on every sample format; fix the
      Docling/MarkItDown/OCR fallbacks (Tesseract quirks live here)
- [ ] **P1**: verify scanned PDFs route to OCR and produce text
- [ ] **P1**: `cad.py` — get DXF text/layer extraction working (`pip install ezdxf`)
- [ ] **P2**: start drafting classification prompts in `classify.py`
- [ ] **P3**: review `organize.py` naming/folder convention with the team — agree on it
- [ ] **P4**: stub the React app (`npm create vite`), get it talking to `/health`

**Milestone:** drop any sample file in, get clean Markdown out.

### Week 3 — RAG: make the archive searchable
- [ ] **P3**: `embed.index_document()` working end-to-end into ChromaDB
- [ ] **P3**: tune chunk size/overlap; test `search()` quality on samples
- [ ] **P2**: `summarize.py` producing usable summary + key points
- [ ] **P1**: harden ingestion on messy real-world-ish files (broken PDFs, etc.)
- [ ] **P4**: build the **Search screen** — query box + ranked results

**Milestone:** type a natural-language question, get the right document back.

### Week 4 — Summaries + a real UI
- [ ] **P4**: **Upload screen** — drag file → live convert→classify→summarize
- [ ] **P4**: **Document view** — Markdown render + summary + tags
- [ ] **P2**: classification via prompting returning consistent JSON
- [ ] **P3**: wire the organizer preview into the API for the UI
- [ ] **Everyone**: first full demo run — upload → summary → search

**Milestone:** a working demo of the core loop, end to end.

### Week 5 — Build the (synthetic) training dataset
- [ ] **P2 + P1**: generate **synthetic KMRL-style documents** across departments
      (fake reports, circulars, invoices) — label each with dept + doc_type
- [ ] Target ~200–500 labeled examples (more = better, within reason)
- [ ] **P3**: build the auto-organizer demo on a folder of synthetic docs
- [ ] **P2**: measure base-model classification accuracy on a held-out set
      (this is your "before" number)

**Milestone:** a labeled dataset + a baseline accuracy score to beat.

### Week 6 — Fine-tune the classifier
- [ ] **P2**: LoRA fine-tune on the **synthetic** dataset
      - Local path: MLX-LoRA on the M4 (slow but private)
      - Cloud path: Colab free T4 — **only because data is synthetic**
- [ ] **P2**: load the adapter, re-measure accuracy ("after" number)
- [ ] **P2**: swap `llm.py` / `classify.py` to use the fine-tuned model
- [ ] **Everyone**: sanity-check the improvement is real, not overfit

**Milestone:** fine-tuned classifier beats the Week-5 baseline — a measurable result.

### Week 7 — Evaluate, tune, polish
- [ ] **P3**: evaluate search relevance; tune embeddings/chunking
- [ ] **P2**: error analysis on misclassifications; refine categories
- [ ] **P4**: polish all four screens; loading states, error handling
- [ ] **P1**: final pass on format edge cases
- [ ] **Everyone**: write down the metrics (accuracy, search quality, time saved)

**Milestone:** numbers you can report + a UI that doesn't break in a demo.

### Week 8 — Buffer & writeup
- [ ] Fix whatever slipped (something always does)
- [ ] **Run the organizer on a big folder of synthetic docs** — the showcase moment
- [ ] Write the project report / README results section
- [ ] Record a demo video
- [ ] Retrospective: what each person learned

**Milestone:** shippable project + a clear story of what you built and why.

---

## Working agreements (for 4 beginners + AI)

- **Read the code you commit.** Ask Claude to explain anything unclear — don't
  black-box it. The learning *is* the point.
- **One feature branch per person per week.** Merge to `main` at the weekly sync.
- **Weekly sync (pick a day).** Each person demos their slice; P4 integrates.
- **When stuck >30 min, bring the exact error** to Claude rather than guessing.
- **Commit small and often.** Easier to debug, easier to review.

---

## Definition of done (the project has "substance")

By Week 8 you can show:
1. Any file format → searchable, summarized, classified — **running fully local**.
2. A **fine-tuned classifier** that measurably beats the base model.
3. An **auto-organizer** that turns a chaotic folder into a clean structure.
4. Real **numbers**: classification accuracy, search relevance, time saved.
