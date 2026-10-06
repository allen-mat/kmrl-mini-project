import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import *   # noqa

W, H = 1400, 916
d = Doc(W, H, "Fig. 3.1  System Architecture — KMRL Document Intelligence")

L0, R0 = 40, 1360          # outer boundary
LBL = 190                  # width of the layer-name column
X0 = L0 + LBL + 20         # first component x


def band(y, h, name, sub, fill):
    d.add(f'<rect x="{L0 + 12}" y="{y}" width="{R0 - L0 - 24}" height="{h}" '
          f'rx="6" fill="{fill}" stroke="#c9ced6" stroke-width="1"/>')
    d.add(lines(L0 + 12 + LBL / 2, y + h / 2, [name], 14.5, weight="bold",
                fill="#2b3440"))
    d.add(lines(L0 + 12 + LBL / 2, y + h / 2 + 22, sub, 11.5, fill="#5b6470",
                lh=14))


def comps(y, h, items, size=12.5, fill="#FFFFFF", stroke=UC_S, gap=14):
    """Evenly spaced component boxes across the band, left to right."""
    span = R0 - 24 - X0
    w = (span - gap * (len(items) - 1)) / len(items)
    out = []
    for i, it in enumerate(items):
        cx = X0 + i * (w + gap) + w / 2
        r = Rct(cx, y + h / 2, w, h - 30, it, size, fill=fill, stroke=stroke,
                rx=6)
        d.add(r)
        out.append(r)
    return out


# outer machine boundary
d.add(f'<rect x="{L0}" y="64" width="{R0 - L0}" height="{H - 84}" rx="10" '
      f'fill="none" stroke="#7b8592" stroke-width="1.6" stroke-dasharray="8 5"/>')
d.add(text(R0 - 16, 84, "Single local machine — no document, prompt or "
           "answer leaves it", 12.5, anchor="end", fill="#555", italic=True))

# 1. presentation
band(96, 120, "Presentation", ["React + Vite", "web client"], "#EEF4FB")
comps(96, 120, [["Search", "semantic + keyword"], ["Ask", "RAG chat (SSE)"],
                ["Upload", "background ingest"], ["Documents", "register, review"],
                ["Organize", "rename + sort"], ["RTI", "response drafts"],
                ["Insights / System", "analytics, audit"]], 12)

# 2. API
band(256, 120, "Application API", ["FastAPI · signed token", "role check per route"],
     "#F3F1FA")
comps(256, 120, [["/auth", "login, users, audit"], ["/upload", "accept → queue"],
                 ["/search", "hybrid retrieval"], ["/ask/stream", "grounded answer"],
                 ["/documents", "records, labels"], ["/organize · /rti", "plans, drafts"],
                 ["Inbox watcher", "data/inbox → ingest"]], 12,
      stroke="#6A5AA8")

# 3. processing
band(416, 150, "Processing pipeline", ["app/pipeline", "(one module per step)"],
     "#FFF7EC")
comps(416, 150, [["Convert", "Docling / MarkItDown", "OCR for scans"],
                 ["CAD catalogue", "DWG / DXF metadata", "(never converted)"],
                 ["Classify", "department, type,", "date, confidence"],
                 ["Summarise &", "Extract", "summary, entities"],
                 ["Chunk & Embed", "1200 / 150 chars", "bge-small"],
                 ["Retrieve & Rank", "vector ∪ BM25,", "cross-encoder rerank"],
                 ["Organize", "naming + folder", "plan"]], 12,
      fill=PR_F, stroke=PR_S)

# 4. models
band(606, 130, "Local models", ["on-device inference", ""], "#EEF7F0")
comps(606, 130, [["LLM runtime", "Ollama: qwen3:8b /", "qwen2.5:7b-instruct"],
                 ["MLX runtime", "Qwen2.5-7B-4bit", "+ LoRA adapter"],
                 ["Embedder", "BAAI/bge-small-en-v1.5"],
                 ["Reranker", "BAAI/bge-reranker-base"],
                 ["OCR engine", "Tesseract / RapidOCR"]], 12,
      fill=EX_F, stroke=EX_S)

# 5. storage
band(776, 110, "Storage", ["local files only", ""], "#F2F2F2")
y = 831
span = R0 - 24 - X0
sw = 200
sgap = (span - 5 * sw) / 4
for i, (tag, lab) in enumerate([("D1", ["Document store", "(SQLite)"]),
                                ("D2", ["Vector index", "(ChromaDB)"]),
                                ("D3", ["Users & audit", "(SQLite)"]),
                                ("D4", ["Conversations", "(SQLite)"]),
                                ("D5", ["File system", "inbox / organized"])]):
    d.add(Store(X0 + i * (sw + sgap) + sw / 2, y, sw, 56, tag, lab, 12))

# inter-layer connectors (one per boundary, centred in the gap)
for y1, y2, lab in [(216, 256, "HTTP / JSON, SSE stream · Bearer token"),
                    (376, 416, "background task / direct call"),
                    (566, 606, "prompts ⇄ labels, summaries, tokens · text ⇄ vectors"),
                    (736, 776, "records, chunks + embeddings, audit entries")]:
    x = 700
    d.add(poly([(x, y1 + 2), (x, y2 - 2)], "biflow"))
    d.add(text(x + 14, (y1 + y2) / 2 + 4, lab, 11.5, anchor="start",
               fill="#333", halo=True))

d.save("d7_architecture")
