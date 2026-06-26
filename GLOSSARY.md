# Glossary — plain English

Shared vocabulary for the team. No jargon without a translation. If a term
shows up in the code or in Claude's explanations and isn't here, add it.

## The big picture

- **LLM (Large Language Model)** — the "AI brain" (e.g. Qwen2.5-7B) that reads
  and writes text. We run one *locally* so no data leaves the machine.
- **Local / on-device / air-gapped** — runs entirely on your laptop, no internet.
  This is the whole point for KMRL's sensitive data.
- **Pipeline** — an assembly line for a document: each stage does one job
  (convert → classify → summarize → index) and passes the result to the next.

## Document handling

- **OCR (Optical Character Recognition)** — turning a *picture* of text (a scan or
  photo) into actual text the computer can read. Tool: **Tesseract**.
- **Markdown (.md)** — a simple text format with light styling (`# headings`,
  `- bullets`). We convert every file into Markdown so the rest of the code only
  has to understand one format.
- **Docling / MarkItDown** — libraries that convert PDFs, Word, Excel, etc. into
  Markdown. Docling is more accurate on tables; MarkItDown is faster.
- **Title block** (CAD) — the info box on an engineering drawing (drawing number,
  title, revision, date). We read this to catalogue drawings without altering them.

## Search & AI

- **Embedding** — a list of numbers that captures the *meaning* of a piece of
  text. Two texts with similar meaning have similar numbers. This is how the
  computer "understands" similarity. Model: **bge-small**.
- **Vector / vector database** — a vector is just that list of numbers (the
  embedding). A vector DB (**ChromaDB**) stores them and finds the closest
  matches fast — that's how semantic search works.
- **Semantic search** — searching by *meaning*, not exact keywords. "train brake
  issue" can find a doc titled "rolling stock pneumatic fault" even with no
  shared words.
- **RAG (Retrieval-Augmented Generation)** — the pattern of: (1) *retrieve* the
  most relevant document chunks via semantic search, then (2) feed them to the
  LLM to *generate* an answer grounded in your actual documents (not made up).
- **Chunk / chunking** — splitting a long document into smaller pieces before
  embedding, so search can point to the exact relevant part.
- **Classification** — automatically labelling a document (e.g. department =
  Engineering, type = Report). The part of this project we fine-tune.

## Model training

- **Fine-tuning** — taking a general pre-trained model and giving it extra
  training on *your* examples so it gets better at *your* specific task (here:
  classifying KMRL docs).
- **LoRA (Low-Rank Adaptation)** — an efficient way to fine-tune: instead of
  retraining the whole giant model, you train a tiny add-on ("adapter"). Far less
  memory and time — which is why it fits on a 16GB Mac.
- **QLoRA** — LoRA on top of a *quantized* (compressed) model. Even less memory.
- **Quantization** — compressing a model (e.g. 4-bit) so it uses less RAM/disk,
  with a small quality trade-off. "Q4" means 4-bit quantized.
- **Adapter** — the small file LoRA produces. You "snap it onto" the base model
  to get the fine-tuned behaviour. Tiny and portable.
- **MLX** — Apple's framework for running/training models efficiently on Apple
  Silicon (M-series chips). Best memory efficiency on your M4.
- **Synthetic data** — fake-but-realistic examples we *generate* for training, so
  we never have to put real sensitive KMRL documents into a training run.
- **Baseline** — the score before fine-tuning. You compare "after" against it to
  prove the fine-tune actually helped.

## Tools & infrastructure

- **Ollama** — the easiest way to download and run an LLM locally. One command to
  pull a model, then it serves it on `localhost`.
- **FastAPI** — the Python framework for our backend. It defines **endpoints**
  (URLs like `/upload`, `/search`) that the frontend calls.
- **Endpoint / route / API** — a URL the backend answers. The frontend sends a
  request (e.g. "search for X"), the backend replies with data.
- **React / Vite** — what we build the web interface (frontend) with. Vite is the
  fast dev server.
- **venv (virtual environment)** — an isolated Python sandbox for this project's
  libraries, so they don't clash with anything else on your machine.
- **Git / commit / branch** — version control. A *commit* is a saved snapshot; a
  *branch* is a parallel line of work so people don't overwrite each other.
- **Dry run** — running a process that *shows what it would do* without actually
  changing anything. Our archive organizer does this by default for safety.
