#!/usr/bin/env python3
"""KMRL Document Intelligence — abstract presentation (academic format).

Generates docs/KMRL_Abstract_Presentation.pptx (13 slides), in the required
order and nothing else:

    1  Title / Guide / Members (UID)      8  System Architecture
    2  Introduction                       9  Technology Stack
    3  Background                        10  Expected Outcome
    4  Problem Statement                 11  Application and Benefits
    5  Scope and Motivation              12  Future Scope
    6  Objectives                        13  Conclusion
    7  Proposed Methodology

House rules for this deck:
    * Formal academic register throughout — no contractions, no colloquialisms.
    * Every list item is a single phrase. No explanatory sub-line beneath it.
    * "and" is written out; the "&" symbol is not used.
    * One accent colour (teal). No decorative rules, markers or graphics —
      the only figure is the architecture diagram on slide 8.
    * The project name "KMRL Document Intelligence" is always set in one colour.
    * Slide 8 uses layered-architecture / UML component notation.

Run:
    backend/.venv/bin/python scripts/generate_abstract_presentation.py

To export a PDF (needs LibreOffice):
    soffice --headless --convert-to pdf --outdir docs \\
        docs/KMRL_Abstract_Presentation.pptx
"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
import os

CENTER = PP_ALIGN.CENTER; LEFT = PP_ALIGN.LEFT; RIGHT = PP_ALIGN.RIGHT
TOP = MSO_ANCHOR.TOP; MID = MSO_ANCHOR.MIDDLE; BOT = MSO_ANCHOR.BOTTOM

INK    = RGBColor(0x18, 0x22, 0x20)
TEAL   = RGBColor(0x0E, 0x5A, 0x54)
MUTE   = RGBColor(0x6C, 0x7B, 0x79)
HAIR   = RGBColor(0xDD, 0xE3, 0xE2)
PAPER  = RGBColor(0xFB, 0xFC, 0xFB)
WHITE  = RGBColor(0xFF, 0xFF, 0xFF)
WASH   = RGBColor(0xEE, 0xF3, 0xF2)
F = "Helvetica Neue"

BRAND = TEAL                      # the project name is always this one colour
PROJECT = "KMRL Document Intelligence"

prs = Presentation()
prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)
SW, SH = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]
LM = Inches(0.92); CW = SW - Inches(1.84); RX = SW - Inches(0.92)
TOTAL = 13

GUIDE = "Ancy CA"
GUIDE_TITLE = "Assistant Professor"
MEMBERS = [("Bharat Shain", "U2409022"), ("Benedict Shaji", "U2409019"),
           ("Hariprasad Sunilkumar", "U2409031"), ("Allen Mathew", "U2409008")]
DEPT = "Department of Computer Science and Business Systems"
INST = "Rajagiri School of Engineering and Technology (Autonomous)  ·  Semester 5"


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


def rect(s, x, y, w, h, color, line=None, lw=1.0, shape=MSO_SHAPE.RECTANGLE):
    sh = s.shapes.add_shape(shape, int(x), int(y), int(w), int(h))
    sh.fill.solid(); sh.fill.fore_color.rgb = color
    if line is None: sh.line.fill.background()
    else: sh.line.color.rgb = line; sh.line.width = Pt(lw)
    return _ns(sh)


def hline(s, x, y, w, color=HAIR, weight=1.0):
    ln = s.shapes.add_connector(2, int(x), int(y), int(x + w), int(y))
    ln.line.color.rgb = color; ln.line.width = Pt(weight); return _ns(ln)


def vline(s, x, y, h, color=HAIR, weight=1.0):
    ln = s.shapes.add_connector(2, int(x), int(y), int(x), int(y + h))
    ln.line.color.rgb = color; ln.line.width = Pt(weight); return _ns(ln)


def arrow(s, x1, y1, x2, y2, color=TEAL, weight=1.25, dashed=False, head="triangle"):
    """Directed connector. dashed + open head = UML dependency; solid = data flow."""
    c = s.shapes.add_connector(2, int(x1), int(y1), int(x2), int(y2))
    c.line.color.rgb = color; c.line.width = Pt(weight)
    ln = c.line._get_or_add_ln()
    if dashed:
        ln.append(ln.makeelement(qn('a:prstDash'), {'val': 'dash'}))
    ln.append(ln.makeelement(qn('a:tailEnd'), {'type': head, 'w': 'med', 'len': 'med'}))
    return _ns(c)


def T(s, x, y, w, h, paras, align=LEFT, anchor=TOP, ls=1.0, sa=3, wrap=True):
    tb = s.shapes.add_textbox(int(x), int(y), int(w), int(h)); tf = tb.text_frame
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


def label(s, x, y, w, text):
    """Small-caps section label."""
    return T(s, x, y, w, Inches(0.28), [[(text, 9.5, True, TEAL, 1.8)]])


def frame(title, idx):
    """Standard academic slide header: section title, index, rule, running foot."""
    s = prs.slides.add_slide(BLANK)
    rect(s, 0, 0, SW, SH, PAPER)
    T(s, LM, Inches(0.88), CW - Inches(1.2), Inches(0.6), [[(title, 28, True, INK, None)]])
    T(s, RX - Inches(2.0), Inches(0.98), Inches(2.0), Inches(0.3),
      [[(f"{idx:02d}", 11.5, True, TEAL, None), (f"  /  {TOTAL:02d}", 11.5, False, MUTE, None)]], align=RIGHT)
    hline(s, LM, Inches(1.66), CW, HAIR, 1.0)
    T(s, LM, Inches(7.06), Inches(6), Inches(0.25), [[(PROJECT, 8.5, True, BRAND, 0.4)]])
    T(s, RX - Inches(5), Inches(7.06), Inches(5), Inches(0.25),
      [[("Project Abstract  ·  2026", 8.5, False, MUTE, 0.4)]], align=RIGHT)
    return s


def bullets(s, x, y, w, items, gap=Inches(0.62), size=13, color=INK):
    for i, txt in enumerate(items):
        yy = y + gap * i
        T(s, x, yy, Inches(0.24), Inches(0.3), [[("–", 13, False, TEAL, None)]])
        T(s, x + Inches(0.26), yy, w - Inches(0.26), gap, [[(txt, size, False, color, None)]], ls=1.16)


def two_col_bullets(s, y, items, gap=Inches(0.62), size=13, colgap=Inches(0.9)):
    colw = (CW - colgap) / 2
    half = (len(items) + 1) // 2
    bullets(s, LM, y, colw, items[:half], gap, size)
    bullets(s, LM + colw + colgap, y, colw, items[half:], gap, size)


def numbered(s, x, y, w, items, gap=Inches(0.66), size=14.5):
    for i, txt in enumerate(items):
        yy = y + gap * i
        T(s, x, yy + Inches(0.01), Inches(0.5), Inches(0.32),
          [[(f"{i+1:02d}", 12.5, True, TEAL, None)]])
        T(s, x + Inches(0.62), yy, w - Inches(0.62), gap, [[(txt, size, False, INK, None)]], ls=1.16)


def label_rows(s, rows, x, w, top, row_h, label_w, size=12):
    """Two-column reference table. Rules here are tabular, not decorative."""
    hline(s, x, top, w, HAIR, 1.0)
    for i, (a, b) in enumerate(rows):
        y = top + row_h * i
        T(s, x, y + Inches(0.13), label_w, row_h, [[(a, size, True, TEAL, None)]])
        T(s, x + label_w + Inches(0.1), y + Inches(0.13), w - label_w - Inches(0.1), row_h,
          [[(b, size, False, MUTE, None)]])
        hline(s, x, y + row_h, w, HAIR, 1.0)


def node(s, x, y, w, h, stereo, name, detail=None, shape=MSO_SHAPE.RECTANGLE,
         fill=WHITE, line=TEAL, lw=1.0, pad=Inches(0.06), name_size=9, dy=0):
    """UML-style element: stereotype guillemets over the element name."""
    rect(s, x, y, w, h, fill, line, lw, shape=shape)
    paras = [[(stereo, 6.5, False, MUTE, 0.6)], [(name, name_size, True, INK, None)]]
    if detail:
        paras.append([(detail, 7, False, MUTE, None)])
    T(s, x + pad, y + Inches(0.05) + dy, w - 2*pad, h - Inches(0.10), paras,
      align=CENTER, anchor=MID, ls=1.02, sa=1)


# ============================================================ 1 — TITLE
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, SW, SH, PAPER)
T(s, LM, Inches(1.05), CW, Inches(0.3),
  [[("KOCHI METRO RAIL LIMITED", 11.5, True, TEAL, 2.5),
    ("   ·   MINI PROJECT 2026", 11.5, False, MUTE, 1.5)]], align=CENTER)
T(s, LM, Inches(1.95), CW, Inches(1.1), [[(PROJECT, 44, True, BRAND, None)]], align=CENTER, ls=1.0)
T(s, LM, Inches(3.25), CW, Inches(1.0),
  [[("An offline artificial-intelligence system for the retrieval, summarization and", 15, False, MUTE, None)],
   [("classification of institutional documents on a single local machine.", 15, False, MUTE, None)]],
  align=CENTER, ls=1.20)

hline(s, LM, Inches(4.85), CW, HAIR, 1.0)
GX = LM; MX = LM + Inches(6.5)
label(s, GX, Inches(5.05), Inches(5.4), "PROJECT GUIDE")
label(s, MX, Inches(5.05), RX - MX, "TEAM MEMBERS  (UID)")
T(s, GX, Inches(5.40), Inches(5.9), Inches(1.4),
  [[(GUIDE, 15.5, True, INK, None)],
   [(GUIDE_TITLE, 12.5, False, MUTE, None)],
   [(DEPT, 12.5, False, MUTE, None)]], ls=1.2, sa=5)
T(s, MX, Inches(5.40), RX - MX, Inches(1.5),
  [[(n, 13, True, INK, None), ("   (" + uid + ")", 12, False, TEAL, None)] for n, uid in MEMBERS],
  ls=1.1, sa=4)
T(s, LM, Inches(7.06), CW, Inches(0.3), [[(INST, 10.5, False, MUTE, None)]], align=CENTER)

# ============================================================ 2 — INTRODUCTION
s = frame("Introduction", 2)
T(s, LM, Inches(2.00), CW, Inches(1.0),
  [[(PROJECT, 19, True, BRAND, None),
    (" is an offline system for the document archive of Kochi Metro Rail Limited.",
     19, True, INK, None)]], ls=1.22)
two_col_bullets(s, Inches(3.35), [
    "Ingestion of heterogeneous document formats",
    "Automatic classification by department, type and date",
    "Automatic summarization of every document",
    "Semantic retrieval across the complete archive",
    "Non-destructive organization of existing folders",
    "Fully offline execution on a single machine",
], gap=Inches(0.62), size=13.5)
label(s, LM, Inches(5.62), CW, "PROCESSING SEQUENCE")
T(s, LM, Inches(6.02), CW, Inches(0.4),
  [[("Normalize", 14, True, INK, None), ("  →  ", 14, False, TEAL, None),
    ("Classify", 14, True, INK, None), ("  →  ", 14, False, TEAL, None),
    ("Summarize", 14, True, INK, None), ("  →  ", 14, False, TEAL, None),
    ("Index", 14, True, INK, None), ("  →  ", 14, False, TEAL, None),
    ("Retrieve", 14, True, INK, None), ("  →  ", 14, False, TEAL, None),
    ("Organize", 14, True, INK, None)]])

# ============================================================ 3 — BACKGROUND
s = frame("Background", 3)
T(s, LM, Inches(2.00), CW, Inches(0.9),
  [[("Documents have accumulated continuously since Kochi Metro operations began in 2017.",
     19, True, TEAL, None)]], ls=1.22)
two_col_bullets(s, Inches(3.50), [
    "Departmental filing practices were never standardized",
    "Much of the archive exists only as scanned images",
    "File naming conventions are inconsistent",
    "Retrieval depends on the familiarity of individual staff",
    "Institutional knowledge is lost when staff move on",
    "Existing document managers match keywords, not meaning",
], gap=Inches(1.14), size=13.5)

# ============================================================ 4 — PROBLEM STATEMENT
s = frame("Problem Statement", 4)
T(s, LM, Inches(2.00), CW, Inches(0.9),
  [[("Retrieval from the archive is slow, manual and unreliable. "
     "Confidentiality rules out any cloud-based solution.", 18.5, True, TEAL, None)]], ls=1.22)
bullets(s, LM, Inches(3.40), CW, [
    "Documents are spread across departments with no single access point",
    "Inconsistent naming defeats search by file name",
    "Scanned records are images, not searchable text",
    "Classification and filing are done entirely by hand",
    "Confidentiality rules out any cloud-hosted model",
], gap=Inches(0.68), size=15)

# ============================================================ 5 — SCOPE AND MOTIVATION
s = frame("Scope and Motivation", 5)
label(s, LM, Inches(2.05), Inches(5.3), "SCOPE")
bullets(s, LM, Inches(2.55), Inches(5.3), [
    "Ingestion of PDF, Word, Excel, scanned and email documents",
    "Automatic department, type and date classification",
    "Semantic search and document-grounded question answering",
    "Non-destructive reorganization of existing folders",
    "Indexing of CAD drawings by title-block metadata",
    "Single-machine deployment, no network",
], gap=Inches(0.70), size=13)
vline(s, Inches(6.62), Inches(2.05), Inches(4.55), HAIR, 1.0)
label(s, Inches(7.02), Inches(2.05), RX - Inches(7.02), "MOTIVATION")
bullets(s, Inches(7.02), Inches(2.55), RX - Inches(7.02), [
    "Staff spend substantial time locating and filing",
    "Scanned circulars cannot be searched by text",
    "Confidentiality precludes cloud processing",
    "Existing information cannot be retrieved on demand",
    "Consumer hardware can now host a capable language model",
    "Fine-tuning yields a measurable evaluation result",
], gap=Inches(0.70), size=13)

# ============================================================ 6 — OBJECTIVES
s = frame("Objectives", 6)
T(s, LM, Inches(2.00), CW, Inches(0.6),
  [[("Make every document ", 16.5, True, INK, None),
    ("retrievable, readable and correctly classified", 16.5, True, TEAL, None),
    (". Keep every record inside the organization.", 16.5, True, INK, None)]], ls=1.16)
numbered(s, LM, Inches(3.05), CW, [
    "Normalize every format to a common text form",
    "Recover text from scanned records using OCR",
    "Enable natural-language search over the archive",
    "Summarize every ingested document",
    "Tag department, type and date without altering originals",
    "Fine-tune and evaluate the classifier offline",
], gap=Inches(0.63), size=14.5)

# ============================================================ 7 — PROPOSED METHODOLOGY
s = frame("Proposed Methodology", 7)
T(s, LM, Inches(2.00), CW, Inches(0.6),
  [[("The work follows a sequential pipeline. Evaluation runs before and after fine-tuning.",
     16.5, True, INK, None)]], ls=1.16)
numbered(s, LM, Inches(3.10), CW, [
    "Convert every format to text before further processing",
    "Prioritize retrieval quality over model size",
    "Establish a baseline, fine-tune, then re-evaluate",
    "Train only on synthetic KMRL-style documents",
    "Develop in parallel, integrate weekly",
], gap=Inches(0.74), size=15)

# ============================================================ 8 — SYSTEM ARCHITECTURE
s = frame("System Architecture", 8)

BX = LM; BW = Inches(8.70)
RCX = Inches(10.113); RCW = Inches(2.30)
BH = Inches(1.06); GAP = Inches(0.26); Y0 = Inches(1.90)
CX0 = BX + Inches(2.05); CCW = Inches(6.47)
BAND_Y = [Y0 + i * (BH + GAP) for i in range(4)]


def band(i, name):
    y = BAND_Y[i]
    rect(s, BX, y, BW, BH, WASH)
    T(s, BX + Inches(0.18), y, Inches(1.72), BH, [[(name, 9, True, TEAL, 1.4)]],
      anchor=MID, ls=1.1, sa=0)
    return y


def row_nodes(i, specs, shape=MSO_SHAPE.RECTANGLE, name_size=9, dy=0):
    y = BAND_Y[i] + Inches(0.17); h = Inches(0.72); n = len(specs)
    g = Inches(0.22) if n <= 3 else Inches(0.18)
    w = (CCW - g * (n - 1)) / n
    for j, (stereo, nm, detail) in enumerate(specs):
        node(s, CX0 + j * (w + g), y, w, h, stereo, nm, detail, shape=shape,
             name_size=name_size, dy=dy)


def flow(i, text):
    """Downward data flow between layer i and layer i+1, with an interface label."""
    y = BAND_Y[i] + BH
    ax = CX0 + CCW / 2
    arrow(s, ax, y, ax, y + GAP)
    T(s, ax + Inches(0.14), y, Inches(3.0), GAP, [[(text, 7.5, False, MUTE, 0.3)]], anchor=MID, sa=0)


band(0, "PRESENTATION LAYER")
row_nodes(0, [("«component»", "Web Client", "React · Vite · Tailwind"),
              ("«component»", "Search Console", "natural-language query"),
              ("«component»", "Organizer Console", "review and confirm")])
flow(0, "HTTP / REST  (JSON)")

band(1, "APPLICATION LAYER")
row_nodes(1, [("«component»", "REST API Service", "FastAPI"),
              ("«component»", "Retrieval Service", "keyword and vector"),
              ("«component»", "Organizer Service", "copy-only filing")])
flow(1, "internal service interface")

band(2, "PROCESSING LAYER")
row_nodes(2, [("«component»", "Ingestion and OCR", "Docling · Tesseract"),
              ("«component»", "Classifier", "LoRA fine-tuned"),
              ("«component»", "Summarizer", "local inference"),
              ("«component»", "Embedding Generator", "bge-small")], name_size=8.5)
flow(2, "read / write")

band(3, "DATA LAYER")
row_nodes(3, [("«datastore»", "Vector Index", "ChromaDB"),
              ("«datastore»", "Metadata Store", "SQLite"),
              ("«datastore»", "Document Store", "local file system")],
          shape=MSO_SHAPE.FLOWCHART_MAGNETIC_DISK, name_size=8.5, dy=Inches(0.10))

# external elements, right rail
ry0 = BAND_Y[0] + Inches(0.17)
node(s, RCX, ry0, RCW, Inches(0.72), "«actor»", "KMRL Staff", "department users", fill=PAPER)
arrow(s, RCX, ry0 + Inches(0.36), BX + BW, ry0 + Inches(0.36))

ry2 = BAND_Y[2] + Inches(0.17)
node(s, RCX, ry2, RCW, Inches(0.72), "«device»", "Local Inference Runtime",
     "Ollama · Qwen3-8B 4-bit", fill=PAPER)
arrow(s, BX + BW, ry2 + Inches(0.36), RCX, ry2 + Inches(0.36), dashed=True, head="arrow")
T(s, BX + BW, ry2 + Inches(0.09), RCX - (BX + BW), Inches(0.22),
  [[("«uses»", 6.5, False, MUTE, 0.3)]], align=CENTER, anchor=MID, sa=0)

ry3 = BAND_Y[3] + Inches(0.17)
node(s, RCX, ry3, RCW, Inches(0.72), "«external»", "Source Documents",
     "PDF · DOCX · XLSX · scans · email", fill=PAPER)
arrow(s, RCX, ry3 + Inches(0.36), BX + BW, ry3 + Inches(0.36))

T(s, RCX, BAND_Y[1] + Inches(0.14), RCW, Inches(0.80),
  [[("NOTATION", 7.5, True, TEAL, 1.6)],
   [("──▶   data flow", 7.5, False, MUTE, None)],
   [("╌╌▷   «uses» dependency", 7.5, False, MUTE, None)],
   [("«  »   UML stereotype", 7.5, False, MUTE, None)]], ls=1.15, sa=1)

# ============================================================ 9 — TECHNOLOGY STACK
s = frame("Technology Stack", 9)
label(s, LM, Inches(2.05), Inches(4.6), "MINIMUM HARDWARE REQUIREMENT")
label_rows(s, [("Processor", "Apple Silicon, M1 or later"),
               ("Memory", "16 GB unified memory"),
               ("Free storage", "20 GB"),
               ("Graphics", "Integrated GPU; no discrete GPU"),
               ("Network", "Not required after installation"),
               ("Peripheral", "Flatbed scanner, optional"),
               ("Tested on", "MacBook Air M4, 16 GB")],
           LM, Inches(4.6), Inches(2.55), Inches(0.60), Inches(1.45), size=12)
vline(s, Inches(5.95), Inches(2.05), Inches(4.75), HAIR, 1.0)
label(s, Inches(6.35), Inches(2.05), RX - Inches(6.35), "SOFTWARE ENVIRONMENT")
label_rows(s, [("Operating system", "macOS 14 or later"),
               ("Runtime", "Python 3.12"),
               ("Backend", "FastAPI"),
               ("Local model", "Qwen3-8B · 4-bit · Ollama"),
               ("Embeddings", "bge-small, local"),
               ("Vector store", "ChromaDB"),
               ("Conversion", "Docling · MarkItDown · PyMuPDF"),
               ("Optical recognition", "Tesseract"),
               ("Fine-tuning", "LoRA via MLX"),
               ("Frontend", "React · Vite · Tailwind")],
           Inches(6.35), RX - Inches(6.35), Inches(2.55), Inches(0.42), Inches(1.95), size=11.5)

# ============================================================ 10 — EXPECTED OUTCOME
s = frame("Expected Outcome", 10)
two_col_bullets(s, Inches(2.45), [
    "A complete ingestion-to-retrieval pipeline, operating offline",
    "Natural-language search across the full document archive",
    "Automated folder organization that preserves the originals",
    "A fine-tuned classifier that outperforms the base model",
    "Quantitative measures of classification and retrieval",
    "A reproducible repository and documented results",
], gap=Inches(1.12), size=14)
hline(s, LM, Inches(6.05), CW, HAIR, 1.0)
T(s, LM, Inches(6.28), CW, Inches(0.5),
  [[("A searchable, measurable and fully offline document archive.", 15, True, TEAL, None)]], align=CENTER)

# ============================================================ 11 — APPLICATION AND BENEFITS
s = frame("Application and Benefits", 11)
label(s, LM, Inches(2.05), Inches(5.3), "APPLICATIONS")
bullets(s, LM, Inches(2.55), Inches(5.3), [
    "Immediate retrieval of circulars, tenders and correspondence",
    "Induction of new personnel through a searchable archive",
    "Responses to RTI requests and audit queries",
    "Deadlines found inside correspondence",
    "Consolidation of legacy departmental folder structures",
    "Location of engineering drawings by title-block metadata",
], gap=Inches(0.70), size=13)
vline(s, Inches(6.62), Inches(2.05), Inches(4.55), HAIR, 1.0)
label(s, Inches(7.02), Inches(2.05), RX - Inches(7.02), "BENEFITS")
bullets(s, Inches(7.02), Inches(2.55), RX - Inches(7.02), [
    "Reduction of staff time spent searching and filing",
    "No record leaves the premises",
    "No subscription, licensing or per-page processing cost",
    "Deployment on hardware the organization already owns",
    "Retention of institutional knowledge across staff changes",
    "Originals preserved unmodified",
], gap=Inches(0.70), size=13)

# ============================================================ 12 — FUTURE SCOPE
s = frame("Future Scope", 12)
bullets(s, LM, Inches(2.35), CW, [
    "Support for Malayalam and mixed-language documents",
    "Integration with existing mail servers and shared file stores",
    "Improved local models swapped in without pipeline changes",
    "Mobile access for personnel working on site",
    "Phased departmental rollout on a shared institutional server",
], gap=Inches(0.88), size=15)

# ============================================================ 13 — CONCLUSION
s = frame("Conclusion", 13)
T(s, LM, Inches(2.70), CW, Inches(2.0),
  [[(PROJECT, 16, True, BRAND, None),
    (" makes an unsearchable archive usable. Documents can be retrieved, summarized and "
     "organized. The system runs entirely on local hardware, so confidentiality is built into "
     "the design. Fine-tuning the classifier gives a measurable improvement over the baseline.",
     16, False, INK, None)]], ls=1.42)
hline(s, LM, Inches(5.75), CW, HAIR, 1.0)
T(s, LM, Inches(6.02), CW, Inches(0.6),
  [[("A searchable institutional archive, held entirely in-house.", 15, True, TEAL, None)]],
  align=CENTER)

out = os.path.expanduser("~/projects/kmrl-mini-project/docs")
path = os.path.join(out, "KMRL_Abstract_Presentation.pptx")
prs.save(path)
print("SAVED:", path, "| slides:", len(prs.slides._sldIdLst))
