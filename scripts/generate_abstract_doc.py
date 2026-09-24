#!/usr/bin/env python3
"""KMRL Document Intelligence — written abstract (academic format).

Regenerates docs/KMRL_Document_Intelligence_Abstract.docx as the written
companion to docs/KMRL_Abstract_Presentation.pptx: same title block, same
section order, same phrasing, same single-accent typography.

Run:
    backend/.venv/bin/python scripts/generate_abstract_doc.py

To export a PDF (needs LibreOffice):
    soffice --headless --convert-to pdf --outdir docs \\
        docs/KMRL_Document_Intelligence_Abstract.docx
"""
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import os

TEAL = RGBColor(0x0E, 0x5A, 0x54)
INK  = RGBColor(0x18, 0x22, 0x20)
MUTE = RGBColor(0x6C, 0x7B, 0x79)
HAIR = "DDE3E2"
FONT = "Calibri"

PROJECT = "KMRL Document Intelligence"
GUIDE = "Ancy CA"
GUIDE_TITLE = "Assistant Professor"
MEMBERS = [("Bharat Shain", "U2409022"), ("Benedict Shaji", "U2409019"),
           ("Hariprasad Sunilkumar", "U2409031"), ("Allen Mathew", "U2409008")]
DEPT = "Department of Computer Science and Business Systems"
INST = "Rajagiri School of Engineering and Technology (Autonomous)"

doc = Document()
for sec in doc.sections:
    sec.top_margin = Inches(0.9); sec.bottom_margin = Inches(0.9)
    sec.left_margin = Inches(1.0); sec.right_margin = Inches(1.0)

normal = doc.styles["Normal"]
normal.font.name = FONT; normal.font.size = Pt(11); normal.font.color.rgb = INK
normal.paragraph_format.space_after = Pt(0)


def para(text=None, size=11, bold=False, color=INK, align=WD_ALIGN_PARAGRAPH.LEFT,
         before=0, after=6, ls=1.15, style=None, spc=None):
    p = doc.add_paragraph(style=style) if style else doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(before); pf.space_after = Pt(after); pf.line_spacing = ls
    if text:
        r = p.add_run(text)
        r.bold = bold; r.font.size = Pt(size); r.font.color.rgb = color; r.font.name = FONT
        if spc:
            r._r.get_or_add_rPr().set(qn('w:spacing'), str(int(spc * 20)))
    return p


def rule(before=8, after=10, color=HAIR, sz=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before); p.paragraph_format.space_after = Pt(after)
    pPr = p._p.get_or_add_pPr()
    pbdr = OxmlElement('w:pBdr'); b = OxmlElement('w:bottom')
    b.set(qn('w:val'), 'single'); b.set(qn('w:sz'), str(sz))
    b.set(qn('w:space'), '1'); b.set(qn('w:color'), color)
    pbdr.append(b); pPr.append(pbdr)
    return p


def heading(n, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(14); pf.space_after = Pt(5); pf.keep_with_next = True
    r = p.add_run(f"{n}.  "); r.bold = True; r.font.size = Pt(12); r.font.color.rgb = MUTE
    r = p.add_run(text); r.bold = True; r.font.size = Pt(13); r.font.color.rgb = TEAL
    return p


def sublabel(text):
    return para(text, size=9.5, bold=True, color=TEAL, before=8, after=4, spc=0.9)


def body(text, after=7):
    return para(text, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=after, ls=1.25)


def bullets(items, size=11):
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        pf = p.paragraph_format
        pf.space_after = Pt(3); pf.line_spacing = 1.15
        r = p.add_run(it); r.font.size = Pt(size); r.font.color.rgb = INK; r.font.name = FONT


def numbers(items, size=11):
    for i, it in enumerate(items, 1):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Inches(0.34); pf.first_line_indent = Inches(-0.34)
        pf.space_after = Pt(3); pf.line_spacing = 1.15
        pf.tab_stops.add_tab_stop(Inches(0.34))
        r = p.add_run(f"{i}.\t")
        r.bold = True; r.font.size = Pt(size); r.font.color.rgb = TEAL; r.font.name = FONT
        r = p.add_run(it); r.font.size = Pt(size); r.font.color.rgb = INK; r.font.name = FONT


def _borders(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for edge, val in (('top', 'single'), ('bottom', 'single'), ('insideH', 'single'),
                      ('left', 'none'), ('right', 'none'), ('insideV', 'none')):
        e = OxmlElement(f'w:{edge}')
        e.set(qn('w:val'), val); e.set(qn('w:sz'), '4')
        e.set(qn('w:space'), '0'); e.set(qn('w:color'), HAIR)
        borders.append(e)
    tblPr.append(borders)


def table(rows, label_w, value_w, label_size=10.5, value_size=10.5):
    t = doc.add_table(rows=0, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = False
    _borders(t)
    for a, b in rows:
        cells = t.add_row().cells
        cells[0].width = Inches(label_w); cells[1].width = Inches(value_w)
        for cell, txt, bold, color, size in ((cells[0], a, True, TEAL, label_size),
                                             (cells[1], b, False, INK, value_size)):
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(3); p.paragraph_format.space_after = Pt(3)
            r = p.add_run(txt)
            r.bold = bold; r.font.size = Pt(size); r.font.color.rgb = color; r.font.name = FONT
    return t


# ============================================================ TITLE BLOCK
C = WD_ALIGN_PARAGRAPH.CENTER
para("KOCHI METRO RAIL LIMITED  ·  MINI PROJECT 2026", size=9.5, bold=True,
     color=TEAL, align=C, after=8, spc=1.6)
para(PROJECT, size=24, bold=True, color=TEAL, align=C, after=6)
para("An offline artificial-intelligence system for the retrieval, summarization and "
     "classification of institutional documents on a single local machine.",
     size=11.5, color=MUTE, align=C, after=10, ls=1.25)
para(f"Project Guide:  {GUIDE},  {GUIDE_TITLE}", size=10.5, color=INK, align=C, after=3)
for pair in (MEMBERS[:2], MEMBERS[2:]):
    para("  ·  ".join(f"{n} ({uid})" for n, uid in pair), size=10.5, color=INK, align=C, after=2)
para(f"{DEPT}  ·  Semester 5", size=10.5, color=MUTE, align=C, after=2)
para(INST, size=10.5, color=MUTE, align=C, after=0)
rule()

# ============================================================ ABSTRACT
para("ABSTRACT", size=9.5, bold=True, color=TEAL, before=0, after=5, spc=1.6)
body(
    "Kochi Metro Rail Limited has accumulated documents continuously since operations began in "
    "2017. The archive holds engineering reports, maintenance records, safety circulars, "
    "tenders, invoices, correspondence and drawings. These are spread across departments and "
    "named inconsistently. Much of the material exists only as scanned images. Retrieval "
    "therefore depends on the familiarity of individual staff. The records are confidential, so "
    "no cloud service may process them. This project proposes an offline document-intelligence "
    "system. It makes the archive retrievable, readable and correctly classified, and it runs on "
    "a single local machine.")
body(
    "Every supported format is normalized to a common text representation. Optical character "
    "recognition recovers the text of scanned records. On that representation the system "
    "classifies each document by department, type and date. It also summarizes each document "
    "and indexes it for semantic retrieval. A non-destructive organizer copies files into a "
    "clean structure, so the originals are never moved. Engineering drawings are indexed by "
    "their title-block metadata rather than converted. This avoids lossy transformation of "
    "safety-critical information. All inference runs locally on a quantized Qwen3-8B "
    "model.")
body(
    "The principal contribution is a fine-tuned classifier. A low-rank adapter is trained only "
    "on synthetic KMRL-style documents, so no real record is used in training. The base model is "
    "measured first to establish a baseline. Fine-tuning is then applied and the model is "
    "re-evaluated on the same test set. The improvement is therefore measured and reported, not "
    "merely described.", after=10)

p = doc.add_paragraph()
p.paragraph_format.space_after = Pt(2); p.paragraph_format.line_spacing = 1.2
r = p.add_run("Keywords:  "); r.bold = True; r.font.size = Pt(10.5); r.font.color.rgb = TEAL
r = p.add_run("document intelligence · local large language model · retrieval-augmented "
              "generation · optical character recognition · text classification · LoRA "
              "fine-tuning · on-premise artificial intelligence · Kochi Metro Rail Limited")
r.font.size = Pt(10.5); r.font.color.rgb = INK
rule(before=10, after=4)

# ============================================================ 1 — INTRODUCTION
heading(1, "Introduction")
body(f"{PROJECT} is an offline system for the document archive of Kochi Metro Rail Limited. "
     "It provides:")
bullets([
    "Ingestion of heterogeneous document formats",
    "Automatic classification by department, type and date",
    "Automatic summarization of every document",
    "Semantic retrieval across the complete archive",
    "Non-destructive organization of existing folders",
    "Fully offline execution on a single machine",
])
para("Processing sequence:  Normalize → Classify → Summarize → Index → Retrieve → Organize",
     size=10.5, color=MUTE, before=6, after=4)

# ============================================================ 2 — BACKGROUND
heading(2, "Background")
body("Documents have accumulated continuously since operations began in 2017. The archive has "
     "the following characteristics:")
bullets([
    "Departmental filing practices were never standardized",
    "Much of the archive exists only as scanned images",
    "File naming conventions are inconsistent",
    "Retrieval depends on the familiarity of individual staff",
    "Institutional knowledge is lost when staff move on",
    "Existing document managers match keywords, not meaning",
])

# ============================================================ 3 — PROBLEM STATEMENT
heading(3, "Problem Statement")
body("Retrieval from the archive is slow, manual and unreliable. Confidentiality rules out any "
     "cloud-based solution.")
bullets([
    "Documents are spread across departments with no single access point",
    "Inconsistent naming defeats search by file name",
    "Scanned records are images, not searchable text",
    "Classification and filing are done entirely by hand",
    "Confidentiality rules out any cloud-hosted model",
])

# ============================================================ 4 — SCOPE AND MOTIVATION
heading(4, "Scope and Motivation")
sublabel("SCOPE")
bullets([
    "Ingestion of PDF, Word, Excel, scanned and email documents",
    "Automatic department, type and date classification",
    "Semantic search and document-grounded question answering",
    "Non-destructive reorganization of existing folders",
    "Indexing of CAD drawings by title-block metadata",
    "Single-machine deployment, no network",
])
sublabel("MOTIVATION")
bullets([
    "Staff spend substantial time locating and filing",
    "Scanned circulars cannot be searched by text",
    "Confidentiality precludes cloud processing",
    "Existing information cannot be retrieved on demand",
    "Consumer hardware can now host a capable language model",
    "Fine-tuning yields a measurable evaluation result",
])

# ============================================================ 5 — OBJECTIVES
heading(5, "Objectives")
body("Make every document retrievable, readable and correctly classified. Keep every record "
     "inside the organization.")
numbers([
    "Normalize every format to a common text form",
    "Recover text from scanned records using OCR",
    "Enable natural-language search over the archive",
    "Summarize every ingested document",
    "Tag department, type and date without altering originals",
    "Fine-tune and evaluate the classifier offline",
])

# ============================================================ 6 — PROPOSED METHODOLOGY
heading(6, "Proposed Methodology")
body("The work follows a sequential pipeline. Evaluation runs before and after fine-tuning.")
numbers([
    "Convert every format to text before further processing",
    "Prioritize retrieval quality over model size",
    "Establish a baseline, fine-tune, then re-evaluate",
    "Train only on synthetic KMRL-style documents",
    "Develop in parallel, integrate weekly",
])

# ============================================================ 7 — SYSTEM ARCHITECTURE
heading(7, "System Architecture")
body("The system is organized as four layers. Each layer depends only on the layer beneath it.")
table([
    ("Presentation layer", "Web Client (React · Vite · Tailwind) · Search Console · Organizer Console"),
    ("Application layer", "REST API Service (FastAPI) · Retrieval Service · Organizer Service"),
    ("Processing layer", "Ingestion and OCR (Docling · Tesseract) · Classifier · Summarizer · Embedding Generator"),
    ("Data layer", "Vector Index (ChromaDB) · Metadata Store (SQLite) · Document Store (local file system)"),
], 1.45, 4.85)
para(None, after=4)
body("The presentation layer talks to the application layer over HTTP/REST using JSON. The "
     "application layer invokes the processing layer through an internal service interface. The "
     "processing layer reads from and writes to the data layer. Three external elements sit "
     "outside the stack. Departmental staff act on the presentation layer. The local inference "
     "runtime — Ollama serving Qwen3-8B at 4-bit — is used by the processing "
     "layer. Source documents are deposited into the document store. No part of the architecture "
     "needs a network connection.", after=4)

# ============================================================ 8 — TECHNOLOGY STACK
heading(8, "Technology Stack")
sublabel("MINIMUM HARDWARE REQUIREMENT")
table([
    ("Processor", "Apple Silicon, M1 or later"),
    ("Memory", "16 GB unified memory"),
    ("Free storage", "20 GB"),
    ("Graphics", "Integrated GPU; no discrete GPU"),
    ("Network", "Not required after installation"),
    ("Peripheral", "Flatbed scanner, optional"),
    ("Tested on", "MacBook Air M4, 16 GB"),
], 1.45, 4.85)
sublabel("SOFTWARE ENVIRONMENT")
table([
    ("Operating system", "macOS 14 or later"),
    ("Runtime", "Python 3.12"),
    ("Backend", "FastAPI"),
    ("Local model", "Qwen3-8B · 4-bit · Ollama"),
    ("Embeddings", "bge-small, local"),
    ("Vector store", "ChromaDB"),
    ("Conversion", "Docling · MarkItDown · PyMuPDF"),
    ("Optical recognition", "Tesseract"),
    ("Fine-tuning", "LoRA via MLX"),
    ("Frontend", "React · Vite · Tailwind"),
], 1.45, 4.85)
para(None, after=4)

# ============================================================ 9 — EXPECTED OUTCOME
heading(9, "Expected Outcome")
bullets([
    "A complete ingestion-to-retrieval pipeline, operating offline",
    "Natural-language search across the full document archive",
    "Automated folder organization that preserves the originals",
    "A fine-tuned classifier that outperforms the base model",
    "Quantitative measures of classification and retrieval",
    "A reproducible repository and documented results",
])
para("A searchable, measurable and fully offline document archive.",
     size=11, bold=True, color=TEAL, before=6, after=4)

# ============================================================ 10 — APPLICATION AND BENEFITS
heading(10, "Application and Benefits")
sublabel("APPLICATIONS")
bullets([
    "Immediate retrieval of circulars, tenders and correspondence",
    "Induction of new personnel through a searchable archive",
    "Responses to RTI requests and audit queries",
    "Deadlines found inside correspondence",
    "Consolidation of legacy departmental folder structures",
    "Location of engineering drawings by title-block metadata",
])
sublabel("BENEFITS")
bullets([
    "Reduction of staff time spent searching and filing",
    "No record leaves the premises",
    "No subscription, licensing or per-page processing cost",
    "Deployment on hardware the organization already owns",
    "Retention of institutional knowledge across staff changes",
    "Originals preserved unmodified",
])

# ============================================================ 11 — FUTURE SCOPE
heading(11, "Future Scope")
bullets([
    "Support for Malayalam and mixed-language documents",
    "Integration with existing mail servers and shared file stores",
    "Improved local models swapped in without pipeline changes",
    "Mobile access for personnel working on site",
    "Phased departmental rollout on a shared institutional server",
])

# ============================================================ 12 — CONCLUSION
heading(12, "Conclusion")
body(f"{PROJECT} makes an unsearchable archive usable. Documents can be retrieved, summarized "
     "and organized. The system runs entirely on local hardware, so confidentiality is built "
     "into the design. Fine-tuning the classifier gives a measurable improvement over the "
     "baseline. The result is a searchable institutional archive, held entirely in-house.",
     after=4)

out = os.path.expanduser("~/projects/kmrl-mini-project/docs")
os.makedirs(out, exist_ok=True)
path = os.path.join(out, "KMRL_Document_Intelligence_Abstract.docx")
doc.save(path)
print("SAVED:", path)
