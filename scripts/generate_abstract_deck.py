#!/usr/bin/env python3
"""KMRL Document Intelligence — abstract presentation generator.

Regenerates docs/KMRL_Document_Intelligence_Abstract.pptx (13 slides).

Run:
    python3 -m venv .venv-slides && source .venv-slides/bin/activate
    pip install python-pptx
    python scripts/generate_abstract_deck.py

To export a PDF (needs LibreOffice):
    soffice --headless --convert-to pdf --outdir docs \\
        docs/KMRL_Document_Intelligence_Abstract.pptx
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
import os

CENTER = PP_ALIGN.CENTER; LEFT = PP_ALIGN.LEFT; RIGHT = PP_ALIGN.RIGHT
TOP = MSO_ANCHOR.TOP; MID = MSO_ANCHOR.MIDDLE; BOT = MSO_ANCHOR.BOTTOM

INK    = RGBColor(0x18, 0x22, 0x20)
TEAL   = RGBColor(0x0E, 0x5A, 0x54)
TEAL_D = RGBColor(0x07, 0x33, 0x30)
AMBER  = RGBColor(0xE0, 0x9A, 0x33)
MUTE   = RGBColor(0x6C, 0x7B, 0x79)
HAIR   = RGBColor(0xDD, 0xE3, 0xE2)
PAPER  = RGBColor(0xFB, 0xFC, 0xFB)
WHITE  = RGBColor(0xFF, 0xFF, 0xFF)
WASH   = RGBColor(0xEE, 0xF3, 0xF2)
F = "Helvetica Neue"

prs = Presentation()
prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)
SW, SH = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]
LM = Inches(0.92); CW = SW - Inches(1.84); RX = SW - Inches(0.92)

TEAM = "Allen Mathew John    ·    Benedict Shaji    ·    Bharat Shain    ·    Hariprasad Sunilkumar"
INST = "Rajagiri School of Engineering & Technology  ·  Dept. of CSBS  ·  Semester 5"

def _ns(sp):
    el = sp._element
    for st in el.findall(qn('p:style')):   # theme style carries the shadow effectRef
        el.remove(st)
    sp.shadow.inherit = False
    spPr = el.spPr
    for tag in ('a:effectLst', 'a:effectDag'):
        for e in spPr.findall(qn(tag)):
            spPr.remove(e)
    spPr.append(spPr.makeelement(qn('a:effectLst'), {}))  # empty = no effects
    return sp

def rect(s, x, y, w, h, color, line=None, lw=1.0, rounded=False):
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE, x, y, w, h)
    if rounded:
        try: sh.adjustments[0] = 0.12
        except Exception: pass
    sh.fill.solid(); sh.fill.fore_color.rgb = color
    if line is None: sh.line.fill.background()
    else: sh.line.color.rgb = line; sh.line.width = Pt(lw)
    return _ns(sh)

def hline(s, x, y, w, color=HAIR, weight=1.0):
    ln = s.shapes.add_connector(2, x, y, x + w, y)
    ln.line.color.rgb = color; ln.line.width = Pt(weight); return _ns(ln)

def vline(s, x, y, h, color=HAIR, weight=1.0):
    ln = s.shapes.add_connector(2, x, y, x, y + h)
    ln.line.color.rgb = color; ln.line.width = Pt(weight); return _ns(ln)

def dot(s, cx, cy, d, fill, line=None, lw=2.0):
    o = s.shapes.add_shape(MSO_SHAPE.OVAL, cx - d/2, cy - d/2, d, d)
    o.fill.solid(); o.fill.fore_color.rgb = fill
    if line is None: o.line.fill.background()
    else: o.line.color.rgb = line; o.line.width = Pt(lw)
    return _ns(o)

def T(s, x, y, w, h, paras, align=LEFT, anchor=TOP, ls=1.0, sa=3, wrap=True):
    tb = s.shapes.add_textbox(x, y, w, h); tf = tb.text_frame
    tf.word_wrap = wrap; tf.vertical_anchor = anchor
    tf.margin_left = 0; tf.margin_right = 0; tf.margin_top = 0; tf.margin_bottom = 0
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; p.space_after = Pt(sa); p.space_before = Pt(0); p.line_spacing = ls
        for (t, sz, b, c, sp) in para:
            r = p.add_run(); r.text = t
            r.font.size = Pt(sz); r.font.bold = b; r.font.color.rgb = c; r.font.name = F
            if sp:
                r._r.get_or_add_rPr().set('spc', str(int(sp*100)))
    return tb

def frame(kicker, title, idx, total=13):
    s = prs.slides.add_slide(BLANK)
    rect(s, 0, 0, SW, SH, PAPER)
    T(s, LM, Inches(0.6), CW, Inches(0.3), [[(kicker.upper(), 11, True, AMBER, 2.2)]])
    T(s, LM, Inches(0.92), CW - Inches(1.2), Inches(0.7), [[(title, 30, True, INK, None)]])
    T(s, RX - Inches(2.0), Inches(0.62), Inches(2.0), Inches(0.3),
      [[(f"{idx:02d}", 12, True, TEAL, None), (f"  /  {total:02d}", 12, False, MUTE, None)]], align=RIGHT)
    hline(s, LM, Inches(1.72), CW, HAIR, 1.0)
    hline(s, LM, Inches(7.02), CW, HAIR, 0.75)
    T(s, LM, Inches(7.08), Inches(6), Inches(0.25), [[("KMRL Document Intelligence", 8.5, True, MUTE, 0.4)]])
    T(s, RX - Inches(5), Inches(7.08), Inches(5), Inches(0.25),
      [[("Project Abstract  ·  June 2026", 8.5, False, MUTE, 0.4)]], align=RIGHT)
    return s

def metro(s, x, y, w, stations, hub=None, label_above=None):
    n = len(stations)
    hline(s, x, y, w, TEAL, 3.0)
    xs = [x + w/2] if n == 1 else [x + (w * i / (n - 1)) for i in range(n)]
    spacing = (w / (n - 1)) if n > 1 else w
    if label_above:
        lw = min(Inches(2.5), int(spacing * 1.65))
    else:
        lw = min(Inches(2.2), int(spacing * 0.96))
    for i, (lab, sub) in enumerate(stations):
        cx = xs[i]
        if i == hub: dot(s, cx, y, Inches(0.30), AMBER, WHITE, 2.5)
        else:        dot(s, cx, y, Inches(0.20), WHITE, TEAL, 2.5)
        above = label_above[i] if label_above else False
        paras = [[(lab, 12, True, INK, None)]]
        if sub: paras.append([(sub, 9.5, False, MUTE, None)])
        if above:
            T(s, cx - lw/2, y - Inches(1.04), lw, Inches(0.92), paras, align=CENTER, anchor=BOT, ls=1.0, sa=1)
        else:
            T(s, cx - lw/2, y + Inches(0.24), lw, Inches(0.92), paras, align=CENTER, anchor=TOP, ls=1.0, sa=1)

def editorial_rows(s, items, top, row_h):
    hline(s, LM, top, CW, HAIR, 1.0)
    for i, (h, sub) in enumerate(items):
        y = top + row_h * i
        T(s, LM, y + Inches(0.10), Inches(0.9), Inches(0.6), [[(f"{i+1:02d}", 22, False, TEAL, None)]])
        T(s, LM + Inches(1.05), y + Inches(0.12), CW - Inches(1.05), row_h,
          [[(h, 16, True, INK, None)], [(sub, 12.5, False, MUTE, None)]], ls=1.08, sa=2)
        hline(s, LM, y + row_h, CW, HAIR, 1.0)

# ============================================================ 1 — TITLE
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, SW, SH, PAPER)
rect(s, 0, 0, Inches(0.14), SH, TEAL)
T(s, LM, Inches(0.8), CW, Inches(0.3),
  [[("KOCHI METRO RAIL LIMITED", 12, True, TEAL, 2.5), ("   ·   MINI PROJECT 2026", 12, False, MUTE, 1.5)]])
T(s, LM, Inches(1.95), CW, Inches(2.0), [[("KMRL Document", 50, True, INK, None)], [("Intelligence", 50, True, TEAL, None)]], ls=0.96)
hline(s, LM, Inches(4.05), Inches(2.2), AMBER, 3.0)
T(s, LM, Inches(4.3), Inches(11.0), Inches(0.9),
  [[("A local-first AI system that makes KMRL's document archive", 18, False, MUTE, None)],
   [("findable, summarized, classified and auto-organized.", 18, False, MUTE, None)]], ls=1.18)
metro(s, LM, Inches(5.55), CW - Inches(0.2),
      [("Normalize", None), ("Classify", None), ("Summarize", None), ("Search", None), ("Organize", None)], hub=1)
hline(s, LM, Inches(6.5), CW, HAIR, 1.0)
T(s, LM, Inches(6.62), CW, Inches(0.25), [[("PROJECT TEAM  ·  SEMESTER 5 CSBS", 9.5, True, AMBER, 2.0)]])
T(s, LM, Inches(6.85), CW, Inches(0.3), [[(TEAM, 12.5, True, INK, None)]])
T(s, LM, Inches(7.12), CW, Inches(0.3),
  [[("Rajagiri School of Engineering & Technology", 11, False, MUTE, None),
    ("        Guide  ", 11, False, MUTE, None), ("<faculty guide>", 11, True, INK, None)]])

# ============================================================ 2 — PROBLEM
s = frame("Context", "The Problem", 2)
T(s, LM, Inches(2.1), Inches(4.5), Inches(4.2),
  [[("KMRL runs on documents.", 22, True, TEAL, None)], [("", 9, False, INK, None)],
   [("Engineering reports, maintenance logs, safety circulars, vendor invoices, "
     "correspondence and CAD drawings — produced every day, across every department.",
     14.5, False, MUTE, None)]], ls=1.25, sa=4)
vline(s, Inches(5.95), Inches(2.1), Inches(4.4), HAIR, 1.0)
probs = [("Scattered & siloed", "No single point of access across departments"),
         ("Inconsistently named", "Finding a file means guessing what it was called"),
         ("Not truly searchable", "Keyword search misses meaning; scans aren't searchable at all"),
         ("Sorted by hand", "Staff time lost to manual classification and filing")]
top = Inches(2.1); rh = Inches(1.08); x = Inches(6.35)
hline(s, x, top, RX - x, HAIR, 1.0)
for i, (h, sub) in enumerate(probs):
    y = top + rh * i
    T(s, x, y + Inches(0.18), Inches(0.7), Inches(0.6), [[(f"{i+1:02d}", 19, False, AMBER, None)]])
    T(s, x + Inches(0.75), y + Inches(0.20), RX - x - Inches(0.75), rh,
      [[(h, 15.5, True, INK, None)], [(sub, 12, False, MUTE, None)]], ls=1.05, sa=2)
    hline(s, x, y + rh, RX - x, HAIR, 1.0)

# ============================================================ 3 — AIM
s = frame("Goal", "Aim & Objectives", 3)
T(s, LM, Inches(2.15), CW, Inches(1.3),
  [[("Turn KMRL's document chaos into a system where any file is instantly ", 23, True, INK, None),
    ("findable, summarized, classified and auto-organized", 23, True, TEAL, None),
    (" — running entirely on local hardware, so confidential data never leaves the premises.", 23, True, INK, None)]], ls=1.16)
editorial_rows(s, [
    ("Semantic search & retrieval", "Ask in plain English and get the right document back — not just keyword matches"),
    ("Automatic summarization", "A short summary and the key points for every document"),
    ("Auto-classification & organization", "Tag each document by department, type and date, then sort the archive without touching the originals"),
    ("On-premise, air-gapped operation", "Every inference runs on local hardware — a privacy guarantee you can actually audit"),
], Inches(4.0), Inches(0.72))

# ============================================================ 4 — SOLUTION
s = frame("What we build", "Proposed Solution", 4)
metro(s, LM + Inches(0.3), Inches(3.1), CW - Inches(0.6),
      [("Normalize", None), ("Classify", None), ("Summarize", None), ("Search", None), ("Organize", None)],
      hub=1, label_above=[True, False, True, False, True])
desc = [("Normalize", "Convert every format — PDF, DOCX, XLSX, scans, email — into clean Markdown, one common substrate."),
        ("Classify", "Automatically tag each document with its department, type and date — the part we fine-tune."),
        ("Summarize", "Produce a short summary and the key points, written by the local model."),
        ("Search", "Search the whole archive by meaning, using retrieval-augmented generation."),
        ("Organize", "Rename and sort a messy folder in bulk — always copying, never deleting.")]
top = Inches(4.25); rh = Inches(0.5)
hline(s, LM, top, CW, HAIR, 1.0)
for i, (h, sub) in enumerate(desc):
    y = top + rh * i
    T(s, LM, y + Inches(0.09), Inches(1.7), rh, [[(h, 13, True, TEAL, None)]])
    T(s, LM + Inches(1.85), y + Inches(0.10), CW - Inches(1.85), rh, [[(sub, 12, False, MUTE, None)]])
    hline(s, LM, y + rh, CW, HAIR, 1.0)

# ============================================================ 5 — ARCHITECTURE
s = frame("How it fits together", "System Architecture", 5)
metro(s, LM, Inches(3.05), CW,
      [("Raw documents", "PDF · DOCX · scans"), ("Convert + OCR", "Docling · Tesseract"),
       ("Markdown", "single substrate"), ("Classify · Summarize · Embed", None),
       ("ChromaDB", "vector store"), ("Web UI", "search · organize")],
      hub=2, label_above=[True, False, True, False, True, False])
T(s, LM, Inches(4.6), CW, Inches(0.4),
  [[("Engine   ", 12, True, AMBER, 1.5),
    ("Both classification and summarization run on a local model — Qwen2.5-7B-Instruct (4-bit), served through Ollama or MLX.", 13, False, INK, None)]])
hline(s, LM, Inches(5.2), CW, HAIR, 1.0)
T(s, LM, Inches(5.4), CW, Inches(1.2),
  [[("CAD / engineering drawings   ", 12, True, AMBER, 1.5),
    ("are catalogued, never converted. ", 13, True, TEAL, None),
    ("Instead we extract and index the title-block metadata and annotations, so a drawing stays searchable "
     "while the original file stays untouched — because lossy conversion of a safety-critical drawing is a risk we won't take.",
     13, False, MUTE, None)]], ls=1.22)

# ============================================================ 6 — STACK
s = frame("Tools & rationale", "Technology Stack", 6)
stack = [("Backend", "FastAPI (Python)", "Lightweight, async, automatic API docs"),
         ("Local LLM", "Qwen2.5-7B-Instruct · 4-bit · Ollama / MLX", "Strong 7B model, runs in ~5–6 GB RAM"),
         ("Embeddings", "bge-small (local, < 1 GB)", "Retrieval quality matters more than model size"),
         ("Vector store", "ChromaDB", "Simple, local, fast semantic search"),
         ("Convert / OCR", "Docling · MarkItDown · Tesseract · PyMuPDF", "Accurate tables and scanned-document OCR"),
         ("Frontend", "React · Vite · Tailwind", "Fast, modern, minimal UI"),
         ("Fine-tuning", "LoRA via MLX (Apple Silicon)", "Adapt the classifier on-device")]
top = Inches(2.0); rh = Inches(0.68)
hline(s, LM, top, CW, HAIR, 1.0)
for i, (a, b, c) in enumerate(stack):
    y = top + rh * i
    T(s, LM, y + Inches(0.17), Inches(2.4), rh, [[(a, 13.5, True, TEAL, None)]])
    T(s, LM + Inches(2.5), y + Inches(0.18), Inches(5.0), rh, [[(b, 13, True, INK, None)]])
    T(s, LM + Inches(7.7), y + Inches(0.19), CW - Inches(7.7), rh, [[(c, 11.5, False, MUTE, None)]])
    hline(s, LM, y + rh, CW, HAIR, 1.0)

# ============================================================ 7 — DESIGN DECISIONS
s = frame("What makes it distinctive", "Key Design Decisions", 7)
items = [("100% local, air-gapped inference", "Real KMRL data never goes online — a guarantee, not just a promise"),
         ("CAD drawings catalogued, never converted", "No lossy conversion that could corrupt engineering detail"),
         ("A fine-tuned classifier at the centre", "We fine-tune with LoRA on synthetic KMRL-style data, so even training stays offline"),
         ("Non-destructive by design", "The organizer only ever copies — it never moves or deletes an original"),
         ("Runs on commodity hardware", "An M4 MacBook Air with 16 GB — no GPU server, no cloud bill"),
         ("Benchmarked against Paperless-ngx", "We weighed up the obvious alternative first, so building our own is a deliberate choice")]
top = Inches(2.1); rh = Inches(0.8); colw = (CW - Inches(0.6)) / 2
for i, (h, sub) in enumerate(items):
    col = i % 2; rowi = i // 2
    x = LM + col * (colw + Inches(0.6)); y = top + rowi * (rh + Inches(0.42))
    hline(s, x, y, colw, HAIR, 1.0)
    T(s, x, y + Inches(0.14), Inches(0.55), rh, [[("—", 16, True, AMBER, None)]])
    T(s, x + Inches(0.45), y + Inches(0.14), colw - Inches(0.45), rh,
      [[(h, 14, True, INK, None)], [(sub, 11.5, False, MUTE, None)]], ls=1.06, sa=2)

# ============================================================ 8 — METHODOLOGY
s = frame("How we get there", "Methodology", 8)
editorial_rows(s, [
    ("Normalize first", "Every file becomes Markdown before we classify, summarize or embed it — so there's a single pipeline to build and debug"),
    ("Retrieval over raw model size", "We put the effort into chunking and embeddings: a 7B model with strong retrieval beats a far larger one with weak retrieval"),
    ("Fine-tune, then measure the gain", "Measure the base model first, fine-tune with LoRA, then measure again — a genuine before-and-after result"),
    ("Synthetic training data only", "We generate 200–500 labelled, KMRL-style documents, so real data never leaves the premises"),
    ("Iterative, role-based delivery", "Four of us build in parallel and integrate every week, with something to demo from Week 4"),
], Inches(2.1), Inches(0.86))

# ============================================================ 9 — FINETUNE
s = frame("Our measurable result", "The Fine-Tuned Classifier", 9)
metro(s, LM + Inches(0.5), Inches(3.3), CW - Inches(1.0),
      [("Baseline", "score base model"), ("Dataset", "synthetic, labelled"),
       ("LoRA fine-tune", "MLX, on-device"), ("Re-measure", "score again")],
      hub=2, label_above=[False, True, False, True])
rect(s, LM, Inches(4.7), CW, Inches(1.7), WASH, rounded=True)
T(s, LM + Inches(0.45), Inches(4.95), CW - Inches(0.9), Inches(1.25),
  [[("Why this is the heart of the project.  ", 15, True, TEAL, None),
    ("Search and summarization rely on the base model with good prompting and retrieval — no training "
     "required. The classifier is the one piece we actually fine-tune, which gives the project a "
     "concrete, reportable result: a model that measurably beats its own baseline.", 14, False, INK, None)]],
  anchor=MID, ls=1.25)

# ============================================================ 10 — TIMELINE
s = frame("6–8 week roadmap", "Project Timeline", 10)
weeks = [("W1  Setup", "toolchain · model · samples"), ("W2  Ingest", "every format → Markdown + OCR"),
         ("W3  Search", "embed → ChromaDB → RAG"), ("W4  UI", "summaries + first demo"),
         ("W5  Dataset", "label synthetic docs"), ("W6  Fine-tune", "LoRA the classifier"),
         ("W7  Evaluate", "accuracy · search · polish"), ("W8  Ship", "report · demo video")]
metro(s, LM + Inches(0.15), Inches(3.85), CW - Inches(0.3), weeks, hub=5,
      label_above=[True, False, True, False, True, False, True, False])
hline(s, LM, Inches(5.35), CW, HAIR, 1.0)
T(s, LM, Inches(5.55), CW, Inches(0.6),
  [[("Build", 12, True, TEAL, 1.0), ("  — weeks 1–4 deliver a working demo.        ", 13, False, MUTE, None),
    ("Result", 12, True, AMBER, 1.0), ("  — weeks 5–8 produce the fine-tuned, measured result.", 13, False, MUTE, None)]])

# ============================================================ 11 — OUTCOMES
s = frame("What we deliver", "Expected Outcomes", 11)
outs = [("End-to-end local pipeline", "Drop any file → Markdown → summary → tags, fully offline"),
        ("Semantic search over the archive", "Natural-language queries return the right documents"),
        ("Working auto-organizer", "A messy folder sorted into a clean structure, without altering the originals"),
        ("Classifier that beats its baseline", "A measurable accuracy gain — the headline result"),
        ("Reported metrics", "Classification accuracy, search relevance, estimated time saved"),
        ("Reproducible project", "Clean repository, documented results, demo video")]
top = Inches(2.1); rh = Inches(0.8); colw = (CW - Inches(0.6)) / 2
for i, (h, sub) in enumerate(outs):
    col = i % 2; rowi = i // 2
    x = LM + col * (colw + Inches(0.6)); y = top + rowi * (rh + Inches(0.42))
    hline(s, x, y, colw, HAIR, 1.0)
    T(s, x, y + Inches(0.12), Inches(0.5), rh, [[("✓", 15, True, TEAL, None)]])
    T(s, x + Inches(0.45), y + Inches(0.14), colw - Inches(0.45), rh,
      [[(h, 14, True, INK, None)], [(sub, 11.5, False, MUTE, None)]], ls=1.06, sa=2)

# ============================================================ 12 — TEAM
s = frame("Four parallel slices, integrated weekly", "Team & Roles", 12)
team = [("P1", "Ingestion / OCR", "Allen Mathew John", "Getting any file into clean Markdown — conversion and CAD cataloguing"),
        ("P2", "AI Core", "Benedict Shaji", "Classification, summarization and the LoRA fine-tune"),
        ("P3", "Search / RAG", "Bharat Shain", "Embeddings, vector search and the archive organizer"),
        ("P4", "Frontend / Integrator", "Hariprasad Sunilkumar", "React UI, API wiring and keeping the four slices fitting together")]
top = Inches(2.15); rh = Inches(1.13)
hline(s, LM, top, CW, HAIR, 1.0)
for i, (p, role, name, desc) in enumerate(team):
    y = top + rh * i
    T(s, LM, y + Inches(0.24), Inches(1.2), rh, [[(p, 26, True, TEAL, None)]])
    T(s, LM + Inches(1.4), y + Inches(0.22), Inches(4.0), rh,
      [[(role, 16, True, INK, None)], [(name, 12, True, AMBER, None)]], ls=1.12, sa=2)
    T(s, LM + Inches(5.7), y + Inches(0.22), CW - Inches(5.7), rh,
      [[(desc, 12.5, False, MUTE, None)]], ls=1.15)
    hline(s, LM, y + rh, CW, HAIR, 1.0)

# ============================================================ 13 — CLOSING (editorial, on-theme)
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, SW, SH, PAPER)
rect(s, 0, 0, Inches(0.14), SH, TEAL)
T(s, LM, Inches(0.85), CW, Inches(0.3), [[("KMRL DOCUMENT INTELLIGENCE", 11, True, AMBER, 2.2)]])
T(s, LM, Inches(2.25), Inches(11), Inches(1.2), [[("Thank you", 54, True, INK, None)]])
hline(s, LM, Inches(3.75), Inches(2.2), AMBER, 3.0)
T(s, LM, Inches(4.0), Inches(11), Inches(0.5), [[("Questions & discussion welcome.", 18, False, MUTE, None)]])
# terminus metro motif
metro(s, LM, Inches(5.45), Inches(8.2),
      [("Local-first", None), ("Private", None), ("Fine-tuned", None)], hub=2)
hline(s, LM, Inches(6.55), CW, HAIR, 1.0)
T(s, LM, Inches(6.68), CW, Inches(0.25), [[("PROJECT TEAM  ·  SEMESTER 5 CSBS", 9.5, True, AMBER, 2.0)]])
T(s, LM, Inches(6.9), CW, Inches(0.3), [[(TEAM, 12, True, INK, None)]])
T(s, LM, Inches(7.16), CW, Inches(0.3), [[(INST, 11, False, MUTE, None)]])

out = os.path.expanduser("~/projects/kmrl-mini-project/docs")
path = os.path.join(out, "KMRL_Document_Intelligence_Abstract.pptx")
prs.save(path)
print("SAVED:", path, "| slides:", len(prs.slides._sldIdLst))
