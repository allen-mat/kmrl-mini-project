"""Build the KMRL Document Intelligence SRS in the sample's exact format."""
import json
import shutil
import struct
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Inches, Mm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
DIAG = HERE / "diagrams" / "rot"
SAMPLE = Path("/Users/allen/Downloads/Mini_Project_SRS Sample.docx")
OUT = HERE / "KMRL_Document_Intelligence_SRS.docx"

TITLE = ("KMRL Document Intelligence — A Local-First Classification, "
         "Search and Question-Answering System for the Kochi Metro "
         "Document Archive")
SHORT_TITLE = "KMRL Document Intelligence"

# Figure pages stay A4 PORTRAIT so the running head and foot read the same
# way as on every other page; only the diagram itself is turned sideways
# (the PNGs in diagrams/rot are pre-rotated 90 deg counter-clockwise).
# The image is allowed to reach into the side margins via a negative indent,
# which costs nothing in print and keeps the diagrams as large as possible.
FIG_W, FIG_H = 6.90, 9.35
FIG_BLEED = 0.72

COL = 5.72          # A4 width minus the sample's 1.25in side margins

PAGES = {}
if len(sys.argv) > 1 and Path(sys.argv[1]).exists():
    PAGES = json.loads(Path(sys.argv[1]).read_text())


# ---------------------------------------------------------------- helpers
def png_size(p):
    d = Path(p).read_bytes()[16:24]
    return struct.unpack(">II", d)


def clear_body(doc):
    body = doc.element.body
    for child in list(body):
        if not child.tag.endswith("}sectPr"):
            body.remove(child)


def keep(p, with_next=None, lines=None):
    """Stop Word breaking a block across a page boundary."""
    pf = p.paragraph_format
    if with_next is not None:
        pf.keep_with_next = with_next
    if lines is not None:
        pf.keep_together = lines          # w:keepLines
    return p


def para(doc, txt="", style=None, size=None, bold=False, italic=False,
         align=None, before=None, after=None, indent=None, color=None,
         keep_next=False, keep_lines=False):
    p = doc.add_paragraph(style=style)
    if txt:
        r = p.add_run(txt)
        r.bold = bold
        r.italic = italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = RGBColor(*color)
    pf = p.paragraph_format
    if align is not None:
        p.alignment = align
    if before is not None:
        pf.space_before = Pt(before)
    if after is not None:
        pf.space_after = Pt(after)
    if indent is not None:
        pf.left_indent = Inches(indent)
    return keep(p, keep_next, keep_lines)


def rich(doc, parts, size=None, align=None, after=None, indent=None,
         style=None, keep_next=False, keep_lines=True):
    """parts: list of (text, bold, italic) tuples rendered in one paragraph."""
    p = doc.add_paragraph(style=style)
    for t, b, i in parts:
        r = p.add_run(t)
        r.bold, r.italic = b, i
        if size:
            r.font.size = Pt(size)
    if align is not None:
        p.alignment = align
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    if indent is not None:
        p.paragraph_format.left_indent = Inches(indent)
    return keep(p, keep_next, keep_lines)


def bullets(doc, items, size=10.5, indent=0.3):
    for it in items:
        if isinstance(it, tuple):
            p = rich(doc, [("•  ", True, False), (it[0], True, False),
                           (it[1], False, False)], size=size, after=2,
                     indent=indent)
        else:
            p = para(doc, "•  " + it, size=size, after=2, indent=indent,
                     keep_lines=True)
        p.paragraph_format.space_before = Pt(0)


def req(doc, tag, name, points):
    """A functional requirement: its title and clauses travel as one block."""
    rich(doc, [(tag + ": ", True, False), (name, True, False)],
         size=11, after=2, keep_next=True)
    last = len(points) - 1
    for i, pt in enumerate(points):
        para(doc, "–  " + pt, size=10.5, after=1, indent=0.32,
             keep_next=(i != last), keep_lines=True)
    para(doc, "", size=4, after=0)


def _tr_flag(row, tag):
    row._tr.get_or_add_trPr().append(OxmlElement(tag))


def table(doc, headers, rows, widths=None, size=9.5):
    # never strand a heading or lead-in sentence above the table
    if doc.paragraphs:
        keep(doc.paragraphs[-1], with_next=True)
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.autofit = False
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    t._tbl.tblPr.append(lay)
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        r = hdr[i].paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(size)
        hp = hdr[i].paragraphs[0].paragraph_format
        hp.space_before = hp.space_after = Pt(0)
        hp.line_spacing = 1.0
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(size)
            cp = cells[i].paragraphs[0].paragraph_format
            cp.space_before = cp.space_after = Pt(0)
            cp.line_spacing = 1.0
    if widths:
        scale = COL / sum(widths)          # never wider than the text column
        widths = [w * scale for w in widths]
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    for i, row in enumerate(t.rows):
        _tr_flag(row, "w:cantSplit")       # a row stays whole on one page
        if i == 0:
            _tr_flag(row, "w:tblHeader")   # the head repeats if it runs on
    para(doc, "", size=5, after=0)
    return t


# A4: 210 x 297 mm
A4_W, A4_H = Mm(210), Mm(297)


def set_portrait(sec):
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.page_width, sec.page_height = A4_W, A4_H
    sec.left_margin = sec.right_margin = Inches(1.25)
    sec.top_margin = sec.bottom_margin = Inches(1.0)
    sec.header_distance = sec.footer_distance = Inches(0.5)


def figure(doc, name, caption, note=None):
    """A sideways diagram on its own A4 portrait page.

    The page is never rotated, so the header and footer print upright exactly
    as they do on the text pages; the diagram is turned 90 deg so the sheet is
    read by turning it clockwise. The caption stays upright beneath it.
    """
    png = DIAG / f"{name}.png"
    w, h = png_size(png)
    scale = min(FIG_W / (w / 3 / 96), FIG_H / (h / 3 / 96))
    iw = (w / 3 / 96) * scale
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.page_break_before = True
    pf.left_indent = pf.right_indent = Inches(-FIG_BLEED)
    pf.space_before = Pt(0)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.0          # 1.15 would inflate the image's line box
    p.add_run().add_picture(str(png), width=Inches(iw))
    cap = para(doc, caption, size=10, bold=True,
               align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
    cf = cap.paragraph_format
    cf.line_spacing = 1.0
    cf.left_indent = cf.right_indent = Inches(-FIG_BLEED)
    if note:
        n = para(doc, note, size=9, italic=True,
                 align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
        n.paragraph_format.line_spacing = 1.0
    # push whatever follows onto a fresh page
    tail = doc.add_paragraph()
    tf = tail.paragraph_format
    tf.page_break_before = True
    tf.space_before = tf.space_after = Pt(0)
    tf.line_spacing = 1.0
    tail.add_run().font.size = Pt(1)
    return cap


def toc_line(doc, label, key, level=0):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_after = Pt(3)
    pf.left_indent = Inches(0.25 + 0.3 * level)
    pf.tab_stops.add_tab_stop(Inches(COL - 0.02), WD_TAB_ALIGNMENT.RIGHT,
                              WD_TAB_LEADER.DOTS)
    r = p.add_run(label)
    r.bold = (level == 0)
    r.font.size = Pt(11.5 if level == 0 else 10.5)
    n = p.add_run("\t" + str(PAGES.get(key, "")))
    n.font.size = Pt(11.5 if level == 0 else 10.5)
    n.bold = (level == 0)


# ------------------------------------------------------------------ build
shutil.copy(SAMPLE, OUT)
doc = Document(str(OUT))
clear_body(doc)
set_portrait(doc.sections[0])
doc.styles["Normal"].paragraph_format.widow_control = True

# footer: name the project, and make "Page No." an actual PAGE field
def add_page_field(par):
    r = par.add_run()._r
    for tag, attr, val, txt in (
            ("w:fldChar", "w:fldCharType", "begin", None),
            ("w:instrText", "xml:space", "preserve", " PAGE "),
            ("w:fldChar", "w:fldCharType", "separate", None),
            ("w:t", None, None, "1"),
            ("w:fldChar", "w:fldCharType", "end", None)):
        el = OxmlElement(tag)
        if attr:
            el.set(qn(attr), val)
        if txt is not None:
            el.text = txt
        r.append(el)


for p in doc.sections[0].footer.paragraphs:
    hit = False
    for r in p.runs:
        if "Mini Project Title" in r.text:
            r.text = r.text.replace("Mini Project Title", SHORT_TITLE)
        if "Page No" in r.text:
            hit = True
    if hit:
        add_page_field(p)

# ---------------------------------------------------------- title page
h = doc.add_paragraph("SOFTWARE REQUIREMENT SPECIFICATION DOCUMENT",
                      style="Heading 1")
h.alignment = WD_ALIGN_PARAGRAPH.CENTER
para(doc, "", size=6, after=0)

rich(doc, [("Mini Project Title:  ", True, False), (TITLE, False, False)],
     size=12, after=8)
rich(doc, [("Course Code & Course Name:  ", True, False),
           ("CU522T  Mini Project", False, False)], size=12, after=8)
rich(doc, [("Batch:  ", True, False),
           ("________________________", False, False)], size=12, after=8)
rich(doc, [("Institution:  ", True, False),
           ("Rajagiri School of Engineering & Technology", False, False)],
     size=12, after=8)
rich(doc, [("Department:  ", True, False),
           ("Computer Science and Business Systems", False, False)],
     size=12, after=8)

for _ in range(6):
    para(doc, "", size=11, after=0)

t = doc.add_table(rows=4, cols=2)
t.autofit = False
data = [("Submitted By:", "Verified By"),
        ("Name 1 – Register No", "Guide Name"),
        ("Name 2 – Register No", "Designation"),
        ("", "")]
for i, (a, b) in enumerate(data):
    for j, v in enumerate((a, b)):
        c = t.rows[i].cells[j]
        c.text = ""
        r = c.paragraphs[0].add_run(v)
        r.font.size = Pt(12)
        r.bold = (i == 0)
        c.paragraphs[0].paragraph_format.space_after = Pt(4)
        c.width = Inches(COL / 2)

# ------------------------------------------------------- table of contents
doc.add_page_break()
h = doc.add_paragraph(style="Heading 1")
h.add_run("Table of Contents")
pf = h.paragraph_format
pf.tab_stops.add_tab_stop(Inches(COL - 0.02), WD_TAB_ALIGNMENT.RIGHT)
h.add_run("\tPage No")
para(doc, "", size=6, after=0)

TOC = [
    ("1.  Introduction", "1", 0),
    ("1.1  Purpose", "1.1", 1),
    ("1.2  Scope", "1.2", 1),
    ("1.3  Definitions, Acronyms and Abbreviations", "1.3", 1),
    ("1.4  References", "1.4", 1),
    ("1.5  Overview", "1.5", 1),
    ("2.  Overall Description", "2", 0),
    ("2.1  Product Perspective", "2.1", 1),
    ("2.2  Product Functions", "2.2", 1),
    ("2.3  User Classes and Characteristics", "2.3", 1),
    ("2.4  Operating Environment", "2.4", 1),
    ("2.5  Design Constraints", "2.5", 1),
    ("2.6  Assumptions and Dependencies", "2.6", 1),
    ("3.  Specific Requirements", "3", 0),
    ("3.1  Functional Requirements", "3.1", 1),
    ("3.2  Non-Functional Requirements", "3.2", 1),
    ("3.3  External Interface Requirements", "3.3", 1),
    ("4.  System Models", "4", 0),
    ("4.1  Use Case Diagram", "4.1", 1),
    ("4.2  Class Diagram", "4.2", 1),
    ("4.3  Sequence Diagrams", "4.3", 1),
    ("4.4  Data Flow Diagrams", "4.4", 1),
    ("5.  Other Requirements", "5", 0),
]
for label, key, lvl in TOC:
    toc_line(doc, label, key, lvl)

# ------------------------------------------------------------ 1. INTRO
doc.add_page_break()
doc.add_paragraph("1. Introduction", style="Heading 1")

doc.add_paragraph("1.1 Purpose", style="Heading 2")
para(doc, "This Software Requirements Specification (SRS) gives an overview "
     "of the complete KMRL Document Intelligence system — its purpose, "
     "scope, definitions, acronyms, abbreviations and references. The aim of "
     "the document is to gather, analyse and give an in-depth insight into "
     "the system by defining the problem statement in detail. It also "
     "concentrates on the capabilities required by the stakeholders and "
     "their needs while defining the high-level product features. The "
     "detailed requirements of the KMRL Document Intelligence system are "
     "provided in this document, which is intended for the project guide, "
     "the evaluation committee and the developers of the system.", size=11)

doc.add_paragraph("1.2 Scope", style="Heading 2")
para(doc, "Kochi Metro Rail Limited (KMRL) accumulates a large, "
     "inconsistently named archive of documents across many departments "
     "— engineering reports, maintenance logs, safety circulars, vendor "
     "invoices, tenders, correspondence, minutes of meetings and CAD "
     "drawings. The files are scattered across folders and mailboxes, are "
     "named inconsistently and are effectively unsearchable, so officers "
     "spend significant time locating a document they know exists.", size=11)
para(doc, "KMRL Document Intelligence is a local-first web application that "
     "ingests this archive and makes it findable. It normalises "
     "heterogeneous formats into Markdown, auto-tags every document with a "
     "department, a document type and a date using a LoRA fine-tuned local "
     "language model, produces a short summary with key points and extracted "
     "entities, indexes the content for semantic search, answers "
     "natural-language questions with numbered citations back to the source "
     "chunk, and can batch-rename and sort an existing messy folder into a "
     "consistent structure. CAD drawings are catalogued rather than "
     "converted, so the original engineering file is never transformed.",
     size=11)
para(doc, "The defining constraint is privacy: the system runs entirely on "
     "one machine. The language model, the embedding model and the reranker "
     "are all local, the databases are local files, and no document, prompt "
     "or answer is transmitted to any external service. The intended users "
     "are KMRL officers and administrative staff in three roles — "
     "viewer, officer and administrator. Out of scope for this mini project "
     "are integration with KMRL’s live enterprise systems, multi-user "
     "concurrent deployment on a server, and mobile clients.", size=11)

doc.add_paragraph("1.3 Definitions, Acronyms and Abbreviations",
                  style="Heading 2")
table(doc, ["Term", "Expansion / meaning"], [
    ("SRS", "Software Requirements Specification"),
    ("UI", "User Interface"),
    ("API", "Application Programming Interface"),
    ("DB", "Database"),
    ("KMRL", "Kochi Metro Rail Limited"),
    ("LLM", "Large Language Model"),
    ("RAG", "Retrieval-Augmented Generation — answering a question "
            "from retrieved source passages instead of model memory"),
    ("LoRA", "Low-Rank Adaptation — a parameter-efficient method of "
             "fine-tuning a large model by training a small adapter"),
    ("Adapter", "The small set of LoRA weights loaded on top of the base "
                "model to specialise it for KMRL classification"),
    ("OCR", "Optical Character Recognition — extracting text from a "
            "scanned page image"),
    ("Embedding", "A fixed-length numeric vector representing the meaning "
                  "of a text chunk"),
    ("Chunk", "A passage of a document, indexed and retrieved as a unit"),
    ("BM25", "A classical lexical ranking function used for keyword search"),
    ("Cross-encoder", "A model that reads the query and a candidate chunk "
                      "together to re-score relevance"),
    ("hit@k / MRR", "Retrieval metrics — whether the correct document "
                    "appears in the top k results, and the mean reciprocal "
                    "rank of the first correct result"),
    ("CAD / DWG / DXF", "Computer-Aided Design, and its drawing file formats"),
    ("SSE", "Server-Sent Events — the one-way HTTP stream used to "
            "deliver the answer token by token"),
    ("Ollama / MLX", "The two local model runtimes the system can use; MLX "
                     "runs the fine-tuned adapter on Apple silicon"),
    ("ChromaDB", "The local vector database holding chunk embeddings"),
    ("RTI", "Right to Information — a statutory public information "
            "request the system helps draft a response to"),
], widths=[1.3, 4.5])

doc.add_paragraph("1.4 References", style="Heading 2")
refs = [
    "ISO/IEC/IEEE 29148:2018, Systems and software engineering — Life "
    "cycle processes — Requirements engineering. (Supersedes IEEE Std "
    "830-1998, Recommended Practice for Software Requirements "
    "Specifications.)",
    "P. Lewis, E. Perez, A. Piktus, F. Petroni, V. Karpukhin, N. Goyal et "
    "al., “Retrieval-Augmented Generation for Knowledge-Intensive NLP "
    "Tasks,” in Advances in Neural Information Processing Systems "
    "(NeurIPS), 2020.",
    "E. J. Hu, Y. Shen, P. Wallis, Z. Allen-Zhu, Y. Li, S. Wang, L. Wang "
    "and W. Chen, “LoRA: Low-Rank Adaptation of Large Language "
    "Models,” in Proc. International Conference on Learning "
    "Representations (ICLR), 2022.",
    "S. Xiao, Z. Liu, P. Zhang and N. Muennighoff, “C-Pack: Packed "
    "Resources for General Chinese Embeddings,” arXiv:2309.07597, 2023. "
    "(The BGE embedding and reranker family used by this project.)",
    "S. Robertson and H. Zaragoza, “The Probabilistic Relevance "
    "Framework: BM25 and Beyond,” Foundations and Trends in Information "
    "Retrieval, vol. 3, no. 4, pp. 333–389, 2009.",
    "Qwen Team, Alibaba Group, “Qwen2.5 Technical Report,” "
    "arXiv:2412.15115, 2024.",
    "R. Smith, “An Overview of the Tesseract OCR Engine,” in Proc. "
    "Ninth International Conference on Document Analysis and Recognition "
    "(ICDAR), 2007, pp. 629–633.",
    "N. Livathinos, C. Auer, M. Lysak et al., “Docling Technical "
    "Report,” IBM Research, arXiv:2408.09869, 2024.",
    "[ Base paper — to be inserted by the team: author(s), title, "
    "journal / conference, volume, pages, month and year. ]",
]
for i, r in enumerate(refs, 1):
    para(doc, f"[{i}]  {r}", size=10.5, after=4, indent=0.32)

doc.add_paragraph("1.5 Overview", style="Heading 2")
para(doc, "The remainder of this document is organised as follows. "
     "Section 2 gives an overall description of the product — how it "
     "fits into its environment, what it does, who uses it, what it runs on, "
     "and the constraints and assumptions under which it was built. "
     "Section 3 states the specific requirements: the functional "
     "requirements FR-1 to FR-13, the non-functional requirements covering "
     "performance, usability, reliability, security, accuracy and "
     "maintainability, and the external interface requirements. Section 4 "
     "presents the system models — the use case diagram, the class "
     "diagram, two sequence diagrams for the system’s two principal "
     "flows, and the level-0 and level-1 data flow diagrams. Section 5 "
     "records the remaining requirements: the database schema, error "
     "handling, backup and recovery, the evaluation and testing approach, "
     "and future enhancements.", size=11)

# ------------------------------------------------- 2. OVERALL DESCRIPTION
doc.add_page_break()
doc.add_paragraph("2. Overall Description", style="Heading 1")

doc.add_paragraph("2.1 Product Perspective", style="Heading 2")
para(doc, "KMRL Document Intelligence is a new, self-contained product "
     "rather than a component of a larger system. It is a single-machine "
     "web application in three layers: a React single-page front end, a "
     "FastAPI back end exposing a REST API, and a processing pipeline that "
     "converts, classifies, summarises and indexes documents. Persistence "
     "is split between a SQLite database, which holds document records, "
     "users, the audit log and conversation threads, and a ChromaDB vector "
     "store, which holds chunk embeddings. All inference is served by a "
     "local model runtime — Ollama by default, or MLX when the "
     "fine-tuned LoRA adapter is in use.", size=11)
para(doc, "The system replaces a manual process in which an officer browses "
     "shared folders and mailboxes by eye. It does not integrate with, or "
     "depend on, any existing KMRL enterprise system; documents enter either "
     "by upload through the browser or by being dropped into a watched inbox "
     "folder. A scale-up path is designed in but not part of this project: "
     "because the inference layer is addressed through an "
     "OpenAI-compatible interface, the same code can be pointed at a KMRL "
     "GPU server by setting two environment variables, with no change to "
     "the pipeline.", size=11)

doc.add_paragraph("2.2 Product Functions", style="Heading 2")
bullets(doc, [
    ("Role-based login — ", "three ordered roles (viewer, officer, "
     "administrator) with an audit trail of every write action."),
    ("Format normalisation — ", "PDF, DOCX, XLSX, plain text, email and "
     "scanned images are converted into clean Markdown, with OCR applied to "
     "pages that carry no text layer."),
    ("CAD cataloguing — ", "DWG and DXF files are not converted; "
     "title-block metadata and annotations are extracted, a preview is "
     "generated, and that description is indexed instead."),
    ("Automatic classification — ", "each document is tagged with one "
     "of nine departments, one of nine document types, a date and a subject, "
     "together with a confidence score."),
    ("Summarisation and entity extraction — ", "a short summary, key "
     "points, and extracted references, dates and deadlines."),
    ("Semantic indexing — ", "documents are chunked, embedded and "
     "stored in a vector index."),
    ("Search — ", "hybrid retrieval combining vector similarity with "
     "BM25 keyword matching, re-scored by a cross-encoder."),
    ("Question answering — ", "multi-turn, streamed, grounded answers "
     "with numbered citations to the source chunks."),
    ("Archive auto-organisation — ", "a dry-run plan that renames and "
     "sorts a messy folder into a consistent structure, applied only on "
     "confirmation and only by copying."),
    ("Review and correction — ", "a queue of low-confidence documents "
     "whose labels a human can fix; corrections are exported in training "
     "format."),
    ("Duplicate detection — ", "near-duplicate pairs surfaced by "
     "embedding similarity, with a keep-both or hide decision."),
    ("Insights, export and audit — ", "totals, a monthly timeline, "
     "confidence distribution, extracted deadlines across the archive, CSV "
     "inventory export, and the administrator audit log."),
])

doc.add_paragraph("2.3 User Classes and Characteristics", style="Heading 2")
table(doc, ["User class", "Characteristics", "What they may do"], [
    ("Viewer", "KMRL staff who need to find information but not change the "
     "archive. Basic web literacy; no technical background assumed.",
     "Log in; search; ask questions; browse documents and view insights."),
    ("Officer", "Departmental officers responsible for the documents of "
     "their section. Familiar with the departmental taxonomy and able to "
     "judge whether a label is right.",
     "Everything a viewer may do, plus upload documents, organise a folder, "
     "review and correct low-confidence labels, resolve duplicates and draft "
     "RTI responses."),
    ("Administrator", "The person who installs and maintains the "
     "deployment. Comfortable with a terminal and with environment "
     "configuration.",
     "Everything an officer may do, plus manage user accounts, read the "
     "audit log and inspect system and model status."),
], widths=[1.0, 2.4, 2.4])
para(doc, "The roles are strictly ordered — viewer < officer < "
     "administrator — so every permission held by a lower role is also "
     "held by a higher one.", size=10.5, italic=True)

doc.add_paragraph("2.4 Operating Environment", style="Heading 2")
table(doc, ["Element", "Requirement"], [
    ("Hardware", "Apple silicon Mac (developed and measured on an M4 "
     "MacBook Air, 16 GB unified memory, 256 GB SSD). Approximately 6 GB of "
     "free memory is needed while the model is resident and about 15 GB of "
     "free disk for models, indexes and adapters."),
    ("Operating system", "macOS 14 or later. The back end is "
     "platform-independent Python; only the MLX inference backend is "
     "specific to Apple silicon."),
    ("Back end", "Python 3.11+, FastAPI served by Uvicorn, on port 8000."),
    ("Front end", "React 18 with Vite and Tailwind CSS, served on port "
     "4173 (preview) or 5173 (development); any current Chrome, Safari, "
     "Edge or Firefox."),
    ("Language model", "Qwen2.5-7B-Instruct, 4-bit quantised, served by "
     "Ollama (HTTP, default) or MLX (in-process, required for the "
     "fine-tuned adapter). An OpenAI-compatible endpoint is also supported."),
    ("Embedding model", "BAAI/bge-small-en-v1.5, 384 dimensions, run "
     "locally (under 1 GB)."),
    ("Reranker", "BAAI/bge-reranker-base cross-encoder, run locally; may be "
     "disabled to fall back on the blended lexical-plus-vector score."),
    ("Databases", "SQLite for document records, users, the audit log and "
     "conversations; ChromaDB (persistent, on disk) for chunk embeddings."),
    ("Conversion and OCR", "Docling and MarkItDown for office formats, "
     "PyMuPDF for PDF, Tesseract for OCR (English by default; Malayalam "
     "support is configurable through the OCR language setting)."),
    ("Development tools", "VS Code, Git, pytest; one training run on a "
     "free cloud GPU (Google Colab T4) or locally with mlx-lm."),
], widths=[1.35, 4.45])

doc.add_paragraph("2.5 Design Constraints", style="Heading 2")
bullets(doc, [
    "Local-only processing. No document, prompt or answer may leave the "
    "machine. This rules out every hosted model API and every cloud search "
    "service, and it is the constraint from which most of the architecture "
    "follows.",
    "A 16 GB, 256 GB laptop. The model must fit in memory alongside the "
    "application, which restricts the system to a 7–8 billion parameter "
    "model at 4-bit quantisation, and makes disk space a real limit on how "
    "many models and indexes may be kept.",
    "CAD files must never be transformed. Converting an engineering drawing "
    "to text is lossy in a way that can be dangerous, so drawings are "
    "catalogued and indexed by their metadata while the original file is "
    "left untouched.",
    "Auto-organisation copies, never moves. The source archive must be left "
    "exactly as it was found, and the plan must be reviewable before it is "
    "applied.",
    "Open-source tools only, so the system can be reproduced and audited "
    "without licence cost.",
    "Fine-tuning is limited to a single training run, performed once and "
    "brought back as an adapter; inference then runs entirely locally.",
    "The work must comply with the institutional mini-project guidelines "
    "for scope, duration and documentation.",
])

doc.add_paragraph("2.6 Assumptions and Dependencies", style="Heading 2")
bullets(doc, [
    "A local model runtime is installed and the model has been pulled "
    "before the application is started; the system reports the runtime as "
    "unavailable rather than failing silently if it is not.",
    "Documents are predominantly in English. Malayalam and mixed "
    "Malayalam-English text is detected and recorded, and Tesseract can be "
    "configured for it, but Malayalam OCR accuracy has not yet been "
    "measured and is treated as a future enhancement.",
    "The nine departments and nine document types configured in the "
    "taxonomy are a reasonable approximation of KMRL’s real "
    "classification scheme, and can be extended as the real taxonomy "
    "becomes known.",
    "Scanned documents are legible enough for OCR; badly skewed or very low "
    "resolution scans will classify poorly and are expected to surface in "
    "the low-confidence review queue.",
    "The labelled dataset used for fine-tuning and evaluation is "
    "synthetic but KMRL-shaped; the frozen test set is never regenerated, "
    "so that measurements across model versions remain comparable.",
    "The user has read access to the folders being ingested and write "
    "access to the destination folder used for organised copies.",
    "Users have basic web literacy and a modern browser; no installation on "
    "the user’s side is required beyond the browser.",
])

# --------------------------------------------- 3. SPECIFIC REQUIREMENTS
doc.add_page_break()
doc.add_paragraph("3. Specific Requirements", style="Heading 1")

doc.add_paragraph("3.1 Functional Requirements", style="Heading 2")
req(doc, "FR-1", "Authentication and Role-Based Access Control", [
    "The system shall authenticate a user against a username and a salted "
    "password hash held in SQLite and issue an HMAC-signed token carrying "
    "the username, the role and an expiry.",
    "Tokens shall expire after a configurable period, twelve hours by "
    "default, after which the user must log in again.",
    "Every endpoint shall declare a minimum role; a request from a lower "
    "role shall be rejected with HTTP 403 and shall not perform any part of "
    "the action.",
    "Every write action — upload, label correction, organise, duplicate "
    "resolution, user management — shall be appended to an audit log "
    "recording the user, the action, the target and the time.",
    "The administrator shall be able to create, modify and remove user "
    "accounts and to read the audit log.",
])
req(doc, "FR-2", "Document Ingestion and Format Normalisation", [
    "An officer shall be able to upload a file through the browser, and the "
    "system shall additionally process any file dropped into the watched "
    "inbox folder without user action.",
    "The system shall convert PDF, DOCX, XLSX, plain text and email into "
    "clean Markdown, which is the common substrate for every downstream "
    "step.",
    "Where a page carries no extractable text layer, the system shall apply "
    "OCR to that page before conversion.",
    "The document identifier shall be derived from a hash of the file "
    "content, so that re-uploading the same document resolves to the same "
    "record instead of creating a duplicate.",
    "A document shall be recorded with a processing status of processing, "
    "ready or error; on failure the error detail shall be stored and shown "
    "rather than discarded.",
    "The system shall detect the language of the converted text and record "
    "it as English, Malayalam or mixed.",
])
req(doc, "FR-3", "CAD Drawing Cataloguing", [
    "The system shall recognise DWG and DXF files and shall not attempt to "
    "convert them to Markdown.",
    "For each drawing the system shall extract title-block metadata and "
    "annotations, generate a preview image, and index that derived "
    "description so the drawing becomes searchable.",
    "The original drawing file shall never be modified or rewritten.",
])
req(doc, "FR-4", "Automatic Classification", [
    "The system shall assign to every document one department from the nine "
    "configured departments (Engineering, Operations, Maintenance, Safety, "
    "Finance, HR, Procurement, Legal, Administration).",
    "The system shall assign one document type from the nine configured "
    "types (Report, Circular, Invoice, Drawing, Manual, Correspondence, "
    "MinutesOfMeeting, Policy, Tender).",
    "The system shall extract a document date and a one-line subject, and "
    "shall return a confidence value with the classification.",
    "Classification shall be performed by the local language model, "
    "optionally with the LoRA adapter loaded; the classification prompt is "
    "the adapter’s interface and shall be kept separate from the "
    "summarisation prompt.",
    "Where a date cannot be determined it shall be recorded as empty rather "
    "than guessed.",
])
req(doc, "FR-5", "Summarisation and Entity Extraction", [
    "The system shall produce a short summary and a list of key points for "
    "every document.",
    "The system shall extract structured entities — reference numbers, "
    "dates, deadlines, named parties and amounts — and store them with "
    "the record.",
    "The summary and the entities shall be obtained in a single model call "
    "to keep ingestion latency down.",
    "Deadlines extracted across the whole archive shall be listable as a "
    "single actions view.",
])
req(doc, "FR-6", "Semantic Indexing", [
    "The system shall split each document’s Markdown into overlapping "
    "chunks and compute an embedding for each chunk with the local "
    "embedding model.",
    "Chunks shall be stored in the vector index together with metadata for "
    "filename, department, document type, date and subject, so that "
    "retrieval can be filtered.",
    "Re-processing a document shall replace its existing chunks rather than "
    "adding a second copy.",
    "The number of chunks indexed shall be recorded against the document.",
])
req(doc, "FR-7", "Search", [
    "A viewer shall be able to search the archive with free text and "
    "receive results grouped by document, each result showing the matching "
    "passage.",
    "Retrieval shall combine vector similarity search with BM25 lexical "
    "search over the whole corpus, take the union of both candidate sets, "
    "blend the scores, and re-score the shortlist with a local "
    "cross-encoder.",
    "The query shall be prefixed with the instruction the embedding model "
    "was trained with; this prefix shall be applied to queries only and "
    "never to indexed passages.",
    "Results shall be filterable by department and document type.",
    "The system shall be able to list documents similar to a given "
    "document, and to list near-duplicate pairs across the archive.",
])
req(doc, "FR-8", "Retrieval-Augmented Question Answering", [
    "A viewer shall be able to ask a natural-language question of the whole "
    "archive and receive an answer grounded in retrieved passages, with "
    "numbered citations to the chunks the answer came from.",
    "The answer shall be streamed to the browser token by token over "
    "Server-Sent Events, so that a locally hosted model feels responsive.",
    "Conversations shall be multi-turn and per user; where earlier turns "
    "exist the system shall first rewrite the question into a standalone "
    "query before retrieval.",
    "Where retrieval returns no relevant passage the system shall say so "
    "rather than generate an answer from model memory.",
    "A user shall be able to list, reopen and delete their own conversation "
    "threads.",
])
req(doc, "FR-9", "Archive Auto-Organisation", [
    "An officer shall be able to point the system at a folder and receive a "
    "dry-run plan showing, for every file, the proposed new name and "
    "destination derived from its department, type and date.",
    "The plan shall be applied only on explicit confirmation.",
    "Applying the plan shall copy files into the organised destination; the "
    "source folder shall never be modified.",
])
req(doc, "FR-10", "Review and Correction of Low-Confidence Labels", [
    "The system shall maintain a review queue of documents whose "
    "classification confidence falls below a threshold.",
    "An officer shall be able to correct the department and document type "
    "of any document; the correction shall update both the document record "
    "and the metadata held in the vector index.",
    "A corrected document shall be flagged as human-corrected, so that "
    "model accuracy is never measured against labels a human has fixed.",
    "Accumulated corrections shall be exportable as training-format JSONL "
    "for a future fine-tuning round.",
])
req(doc, "FR-11", "Duplicate Detection", [
    "The system shall identify near-duplicate document pairs by cosine "
    "similarity of their embeddings.",
    "An officer shall be able to decide, for each pair, to keep both or to "
    "hide one; a hidden copy shall record the identifier of the canonical "
    "document it duplicates.",
    "Hidden duplicates shall be excluded from listings, search results and "
    "statistics, but shall not be deleted.",
])
req(doc, "FR-12", "Insights, Export and System Transparency", [
    "The system shall present archive totals, a monthly timeline of "
    "document dates, the distribution of classification confidence and the "
    "count of human corrections.",
    "The archive inventory shall be exportable as CSV, and any "
    "document’s normalised Markdown shall be downloadable.",
    "A system view shall report the active inference backend, the model "
    "name, whether an adapter is loaded and the size of the index — so "
    "that the claim of local-only operation can be verified rather than "
    "taken on trust.",
])
req(doc, "FR-13", "RTI Response Drafting", [
    "An officer shall be able to enter the text of a Right to Information "
    "request and receive a draft response assembled from the documents the "
    "system retrieves for it, with citations.",
    "The draft shall be presented for editing and shall never be dispatched "
    "by the system.",
])

doc.add_paragraph("3.2 Non-Functional Requirements", style="Heading 2")
table(doc, ["Attribute", "Requirement"], [
    ("Performance", "A search query shall return results in under two "
     "seconds on the reference machine. Question answering shall begin "
     "streaming its first token within five seconds. Ingesting one "
     "text-bearing document shall complete within thirty seconds; a scanned "
     "document may take longer because of OCR. The model shall be kept "
     "resident between requests (a thirty-minute keep-alive) so that the "
     "first request after a quiet period does not pay a full model reload. "
     "Reasoning mode shall be disabled for pipeline tasks, since on "
     "classification it costs latency without improving labels."),
    ("Accuracy", "Classification shall be measured on a frozen test set "
     "that is never regenerated. The shipped adapter achieves 100% "
     "department accuracy, 90.5% document-type accuracy and 90.5% joint "
     "accuracy, against 85.7% / 95.2% / 81.0% for the un-tuned base model. "
     "Retrieval shall be measured on a frozen query set: the full pipeline "
     "achieves hit@1 of 90.5%, hit@3 of 100% and MRR of 0.952."),
    ("Usability", "Every screen shall be reachable in at most two clicks "
     "from the navigation bar. Long-running work shall show progress rather "
     "than block. Answers shall always show their citations, and a citation "
     "shall open the document it refers to. Error states shall state what "
     "failed and what to do next."),
    ("Reliability", "Ingestion shall be resilient to a single malformed "
     "file: the failure shall be recorded against that document and the "
     "batch shall continue. Interrupted processing shall leave the document "
     "in an error state rather than a half-indexed one. Data shall survive "
     "application restart, and the vector index and document store shall "
     "not drift apart, since re-processing replaces a document’s chunks "
     "under the same identifiers."),
    ("Security and privacy", "No document content, prompt or answer shall "
     "be transmitted off the machine. Passwords shall be stored only as "
     "salted hashes. Tokens shall be HMAC-signed with a secret generated "
     "and persisted on first run, and shall expire. Authorisation shall be "
     "enforced server-side on every endpoint, never only in the user "
     "interface. Uploaded media shall be validated before it is stored."),
    ("Maintainability", "The inference layer shall be addressed through a "
     "single client interface so that the backend can be switched between "
     "Ollama, MLX and any OpenAI-compatible server by configuration alone. "
     "Every configuration value shall be overridable by an environment "
     "variable. The pipeline stages shall remain separable, and the test "
     "suite shall run without a language model present."),
    ("Portability", "The back end shall run on any platform with Python "
     "3.11 and the listed dependencies; only the MLX backend is restricted "
     "to Apple silicon. Model and data paths shall be relative to the "
     "project root, so the installation can be relocated."),
], widths=[1.25, 4.55])

doc.add_paragraph("3.3 External Interface Requirements", style="Heading 2")
rich(doc, [("User interfaces.  ", True, False),
           ("A React single-page application with nine screens — Login, "
            "Search, Ask, Upload, Documents (with a document detail view), "
            "Organize, Insights, RTI and System. The interface uses a "
            "consistent card-and-table layout, keeps the navigation bar "
            "visible on every screen, streams answers as they arrive, and "
            "renders every answer with its numbered citations. Uploads "
            "accept drag-and-drop and report per-file status.", False, False)],
     size=11, after=6)
rich(doc, [("Software interfaces.  ", True, False),
           ("A REST API over HTTP between the front end and the back end, "
            "with JSON request and response bodies and Server-Sent Events "
            "for streamed answers. The principal endpoints are listed "
            "below. The back end in turn speaks HTTP to the Ollama runtime "
            "(or calls MLX in process), and uses the Python client libraries "
            "of ChromaDB, SQLite, Docling, PyMuPDF and Tesseract.",
            False, False)], size=11, after=6)
table(doc, ["Endpoint", "Purpose", "Min. role"], [
    ("POST /auth/login", "Authenticate and obtain a token", "—"),
    ("GET /auth/audit", "Read the audit log", "admin"),
    ("POST /upload", "Convert, classify, summarise and index a file",
     "officer"),
    ("GET /search?q=", "Semantic and lexical search, grouped per document",
     "viewer"),
    ("POST /ask  ·  POST /ask/stream", "Grounded question answering, "
     "one-shot or streamed", "viewer"),
    ("GET / DELETE /ask/conversations", "List, read or delete a conversation "
     "thread", "viewer"),
    ("GET /documents  ·  /documents/{id}", "List records, or read one in "
     "full", "viewer"),
    ("GET /documents/stats  ·  /actions  ·  /review", "Insights, extracted "
     "deadlines, low-confidence queue", "viewer"),
    ("PATCH /documents/{id}/labels", "Correct a classification", "officer"),
    ("GET /documents/duplicates  ·  /similar", "Near-duplicate pairs and "
     "related documents", "viewer"),
    ("GET /documents/export.csv  ·  /{id}/markdown", "Inventory export and "
     "normalised text download", "viewer"),
    ("POST /organize/plan  ·  /organize/apply", "Dry-run plan, then "
     "execute it as copies", "officer"),
    ("POST /rti", "Draft a Right to Information response", "officer"),
    ("GET /system", "Backend, model, adapter and index status", "viewer"),
], widths=[2.15, 2.75, 0.9], size=9)
rich(doc, [("Hardware interfaces.  ", True, False),
           ("The system requires no special hardware beyond the host "
            "machine: local disk for the document store, the vector index "
            "and the model files; system memory sufficient to hold the "
            "quantised model resident; and the CPU or Apple silicon "
            "GPU/Neural Engine for inference. No scanner, camera or "
            "peripheral is driven directly — scanned images arrive as "
            "files.", False, False)], size=11, after=6)
rich(doc, [("Communication interfaces.  ", True, False),
           ("All traffic is loopback HTTP on the host: the browser to the "
            "back end on port 8000, and the back end to the model runtime "
            "on port 11434. No outbound network connection is required at "
            "run time; the network is used only during installation, to "
            "download the models. Where the OpenAI-compatible backend is "
            "configured for a future GPU-server deployment, that connection "
            "is a single configurable base URL.", False, False)],
     size=11, after=6)

# ------------------------------------------------------ 4. SYSTEM MODELS
doc.add_page_break()
doc.add_paragraph("4. System Models", style="Heading 1")
para(doc, "This section models the system from four complementary angles: "
     "what the actors can ask of it (use case diagram), how it is structured "
     "(class diagram), how its objects interact over time for the two "
     "principal flows (sequence diagrams), and how data moves through it "
     "(data flow diagrams at levels 0 and 1). Each diagram is placed on a "
     "landscape page of its own so that it can be read at full size.",
     size=11)

doc.add_paragraph("4.1 Use Case Diagram", style="Heading 2")
para(doc, "Three human actors drive the system, related by generalisation: "
     "an Officer is a Viewer with additional privileges, and an "
     "Administrator is an Officer with additional privileges, so each "
     "inherits everything the actor below can do. A fourth, secondary actor "
     "— the Local LLM Runtime — is drawn outside the system "
     "boundary because it is an external process the system calls, even "
     "though it runs on the same machine. It participates in three use "
     "cases: classification, summarisation and grounded answer generation.",
     size=11)
para(doc, "The diagram shows both dependency relationships that the "
     "template calls for. The «include» relationships factor out "
     "behaviour that a base use case always performs: Search Archive and "
     "Ask the Archive both include Retrieve Chunks; Ask the Archive also "
     "includes Generate Grounded Answer; Upload Document includes Process "
     "Document, which in turn includes Convert to Markdown, Classify, "
     "Summarise and Index Embeddings; and Organize Archive includes Plan "
     "Rename and Sort. The «extend» relationships add behaviour "
     "only when a guard condition holds: Catalogue CAD Drawing extends "
     "Process Document when the file is a DWG or DXF, and Correct Labels "
     "extends Review Low-Confidence Documents when a document’s "
     "confidence falls below the threshold.", size=11)
figure(doc, "d1_usecase",
       "Fig. 4.1  Use Case Diagram — KMRL Document Intelligence System")

doc.add_paragraph("4.2 Class Diagram", style="Heading 2")
para(doc, "The class diagram separates entity classes, which hold state "
     "that outlives a request, from the control and service classes that act "
     "on them. User, Conversation, Message and AuditEntry model identity and "
     "session history: a User owns zero or more Conversations, and a "
     "Conversation is composed of one or more Messages, each carrying its "
     "citations. Document, Chunk, CadAsset and DuplicateReview model the "
     "archive: a Document is composed of one or more Chunks, each holding a "
     "384-dimensional embedding, and CadAsset is a specialisation of "
     "Document for drawings, which carry title-block metadata and a preview "
     "instead of converted Markdown.", size=11)
para(doc, "DocumentProcessor is the control class that ties ingestion "
     "together: it creates a Document and uses Converter, Classifier, "
     "Summarizer and Embedder in turn. Classifier and Summarizer both depend "
     "on LLMClient, which hides the choice of inference backend behind a "
     "single chat interface. Retriever depends on Embedder for vector search "
     "and reads Chunks directly for the lexical half of retrieval.", size=11)
figure(doc, "d2_class",
       "Fig. 4.2  Class Diagram — KMRL Document Intelligence System")

doc.add_paragraph("4.3 Sequence Diagrams", style="Heading 2")
para(doc, "The system has two flows that matter: getting a document in, and "
     "getting an answer out. Each is modelled separately.", size=11)
para(doc, "4.3.1  Document upload and ingestion", size=11.5, bold=True,
     after=4, keep_next=True)
para(doc, "An officer uploads a file; the ingestion service checks the "
     "role, derives a content-hash identifier, and then branches. The "
     "alternative fragment captures the CAD decision: for a DWG or DXF the "
     "converter is asked to catalogue the drawing and returns its "
     "title-block metadata and preview path, while for a document format it "
     "converts to Markdown, applying OCR where a page has no text layer. "
     "The normalised text is then classified and summarised — two "
     "separate calls into the local model, because the classification prompt "
     "is the fine-tuned adapter’s interface and is deliberately kept "
     "apart from the summarisation prompt. Finally the text is chunked, "
     "embedded and upserted into the vector index, the record is saved, and "
     "the result is returned to the browser. The same process is entered "
     "from the inbox watcher for files dropped into the watched folder, "
     "bypassing the first two messages.", size=11)
figure(doc, "d3_seq_upload",
       "Fig. 4.3  Sequence Diagram — Document Upload and Ingestion")
para(doc, "4.3.2  Asking the archive a question", size=11.5, bold=True,
     after=4, keep_next=True)
para(doc, "A viewer asks a question. The optional fragment covers "
     "multi-turn conversations: where earlier turns exist, the service "
     "fetches the recent history and has the model rewrite the question as a "
     "standalone query, so that follow-ups like “and what about "
     "Safety?” retrieve correctly. Retrieval then runs twice over the "
     "index — once as a vector search with the embedding "
     "model’s query prefix, once as a BM25 lexical search over the "
     "whole corpus — because pure vector search misses exact "
     "identifiers such as reference numbers and amounts, while pure keyword "
     "search misses paraphrase. The union is blended, the best twenty-four "
     "candidates are re-scored by the cross-encoder, and the top passages "
     "are returned with their citations. The grounded prompt is assembled "
     "from numbered context blocks plus the chat history, and the loop "
     "fragment shows the answer being streamed token by token to the browser "
     "over Server-Sent Events before the completed turn is appended to the "
     "conversation store.", size=11)
figure(doc, "d4_seq_ask",
       "Fig. 4.4  Sequence Diagram — Ask the Archive "
       "(Retrieval-Augmented Q & A)")

doc.add_paragraph("4.4 Data Flow Diagrams", style="Heading 2")
para(doc, "4.4.1  Level 0 — context diagram", size=11.5, bold=True,
     after=4, keep_next=True)
para(doc, "The context diagram fixes the system boundary. A single "
     "process, 0, represents the whole system, and four external entities "
     "surround it. KMRL Staff supply credentials, uploaded documents, search "
     "queries, questions, label corrections and organise requests, and "
     "receive ranked results, grounded answers with citations, summaries, "
     "insights and the audit log. The Inbox and Archive folders supply raw "
     "documents in their original formats. The Organized Archive folder "
     "receives renamed and sorted copies. The Local LLM Runtime receives "
     "prompts and returns labels, summaries, entities and generated answer "
     "tokens — and is the only external entity that is a service "
     "rather than a person or a folder. It runs on the same machine, which "
     "is what makes the privacy claim in section 1.2 true.", size=11)
figure(doc, "d5_dfd0",
       "Fig. 4.5  Data Flow Diagram — Level 0 (Context Diagram)")
para(doc, "4.4.2  Level 1", size=11.5, bold=True, after=4,
     keep_next=True)
para(doc, "Level 1 decomposes process 0 into eight processes and five data "
     "stores. Reading across the top, ingestion is a pipeline: 1.0 converts "
     "a raw file to normalised Markdown, 2.0 classifies and summarises it "
     "against the local model and writes the record to D1, and 3.0 chunks "
     "and embeds it into D2. Across the middle, the query path runs the "
     "other way: a query from staff enters 4.0, which reads metadata from D1 "
     "and candidate chunks from D2, blends and reranks them, and passes the "
     "top passages to 5.0, which prompts the model and returns a grounded "
     "answer while keeping the thread in D4. Along the bottom sit the "
     "supporting processes: 6.0 authenticates against D3 and writes the "
     "audit trail, 7.0 lets a human correct labels back into D1, and 8.0 "
     "reads labels and dates from D1 to plan the rename and writes copies "
     "into D5.", size=11)
para(doc, "Two drawing conventions are used to keep the diagram readable. "
     "The KMRL Staff entity is drawn twice — the second occurrence is "
     "marked with an asterisk — so that the answer returning from 5.0 "
     "does not have to cross the diagram; this is standard practice for a "
     "repeated external entity. Where two flows must cross without joining, "
     "a small arc marks the line hop.", size=11)
figure(doc, "d6_dfd1", "Fig. 4.6  Data Flow Diagram — Level 1")
para(doc, "The eight processes and five data stores of Fig. 4.6 are "
     "summarised below.", size=11)
table(doc, ["Process", "Name", "Input → output"], [
    ("1.0", "Ingest & Convert", "Raw file from the inbox, archive folder or "
     "an upload → normalised Markdown"),
    ("2.0", "Classify & Summarise", "Markdown → department, document "
     "type, date, subject, confidence, summary, key points and entities; "
     "writes the document record to D1"),
    ("3.0", "Index & Embed", "Labelled document → chunks with "
     "embeddings and filter metadata, written to D2"),
    ("4.0", "Retrieve & Rank", "Query → candidate chunks from D2 and "
     "metadata from D1, blended and cross-encoder reranked into top-k "
     "passages with citations"),
    ("5.0", "Generate Grounded Answer", "Top-k passages and chat history "
     "→ grounded answer with citations; appends the turn to D4"),
    ("6.0", "Authenticate & Authorise", "Credentials → signed token "
     "and role, checked against D3; writes audit entries"),
    ("7.0", "Review & Correct Labels", "Low-confidence documents from D1 "
     "→ human-corrected labels written back to D1 and to the index "
     "metadata"),
    ("8.0", "Organize Archive", "Folder path plus labels and dates from D1 "
     "→ a rename-and-sort plan, and on confirmation renamed copies "
     "into D5"),
], widths=[0.65, 1.65, 3.5])
table(doc, ["Store", "Contents"], [
    ("D1", "Document Store (SQLite) — document records: identifier, "
     "filename, kind, labels, confidence, summary, key points, entities, "
     "normalised Markdown, language, status and duplicate state"),
    ("D2", "Vector Index (ChromaDB) — chunk text, 384-dimensional "
     "embeddings and filter metadata"),
    ("D3", "User & Audit Store (SQLite) — users with salted password "
     "hashes and roles, and the append-only audit log"),
    ("D4", "Conversation Store (SQLite) — per-user conversation "
     "threads and their messages with citations"),
    ("D5", "Organized Archive (file system) — renamed and sorted "
     "copies of the source documents"),
], widths=[0.65, 5.15])

# -------------------------------------------------- 5. OTHER REQUIREMENTS
doc.add_page_break()
doc.add_paragraph("5. Other Requirements", style="Heading 1")

para(doc, "Database Requirements", size=11.5, bold=True, after=4,
     keep_next=True)
para(doc, "Persistence is split across two stores. A SQLite database holds "
     "the structured records; a ChromaDB collection holds the chunk "
     "embeddings. The document identifier is the join key between the two, "
     "so a document’s chunks can always be located, replaced or "
     "removed as a set. The schema is created and migrated on first "
     "connection, so no separate installation step is required.", size=11)
table(doc, ["Table / collection", "Key fields", "Purpose"], [
    ("documents", "doc_id (PK), filename, kind, department, doc_type, date, "
     "subject, confidence, summary, key_points, markdown, cad_meta, chunks, "
     "entities, language, status, error, corrected, hidden, duplicate_of, "
     "processed_at", "One row per ingested document or drawing"),
    ("users", "username (PK), password_hash, salt, role", "Accounts and "
     "their role, seeded on first run"),
    ("audit_log", "id (PK), username, action, target, at", "Append-only "
     "record of every write action"),
    ("conversations", "conv_id (PK), username, title, created_at",
     "Question-answering threads, one row per thread"),
    ("messages", "msg_id (PK), conv_id (FK), role, content, citations, "
     "created_at", "The turns within a thread, with their citations"),
    ("duplicate_reviews", "pair_key (PK), doc_a, doc_b, decision, "
     "kept_doc_id, hidden_doc_id, reviewed_at", "The human decision taken "
     "on each near-duplicate pair"),
    ("kmrl_docs (ChromaDB)", "chunk_id, document text, embedding[384], "
     "metadata {filename, department, doc_type, date, subject}",
     "The searchable chunk index"),
], widths=[1.3, 2.6, 1.9])

para(doc, "Error Handling", size=11.5, bold=True, after=4,
     keep_next=True)
bullets(doc, [
    "Input is validated at the system boundary: the upload endpoint checks "
    "the file type and size before the file is stored, and every request "
    "body is validated against its schema before any work begins.",
    "A file that cannot be converted is recorded with an error status and "
    "the failure detail; the surrounding batch continues, so one bad file "
    "does not stop an archive import.",
    "If the model runtime is unreachable, the affected request fails with a "
    "clear message and the System screen reports the runtime as "
    "unavailable, rather than the system appearing to work while returning "
    "nothing.",
    "A request from a role below the endpoint’s minimum is rejected "
    "before any side effect occurs, and the rejection names the role "
    "required.",
    "Re-processing a document deletes and re-adds its chunks under the same "
    "identifiers, so a repeated ingest can never leave two copies in the "
    "index.",
    "Where retrieval finds nothing relevant, question answering returns an "
    "explicit “not found in the archive” rather than an "
    "ungrounded answer.",
])

para(doc, "Backup and Recovery", size=11.5, bold=True, after=4,
     keep_next=True)
bullets(doc, [
    "All state lives in files under the project data directory — the "
    "SQLite database, the ChromaDB store, the adapters and the organised "
    "output — so a backup is a copy of that directory and recovery is "
    "restoring it.",
    "The source archive is never modified, so it is itself a recovery "
    "point: the derived state can be rebuilt by re-ingesting it.",
    "The index can be rebuilt from the stored Markdown without re-running "
    "conversion or OCR, which is the expensive part of ingestion.",
    "Accumulated human label corrections are exportable as JSONL, so the "
    "most valuable hand-produced data can be preserved independently of the "
    "database.",
])

para(doc, "Evaluation and Testing", size=11.5, bold=True, after=4,
     keep_next=True)
bullets(doc, [
    "A pytest suite covers the pipeline, the store, authorisation and the "
    "API, and runs without a language model present, so tests do not depend "
    "on model availability.",
    "Classification is evaluated against a frozen test set with a recorded "
    "checksum. The set is never regenerated, which is what makes the "
    "before-and-after comparison between the base model and the adapter "
    "meaningful.",
    "Fine-tuning uses early stopping on validation loss rather than the "
    "last checkpoint: validation loss bottomed at iteration 300 and was "
    "already degrading by iteration 400, so the shipped adapter is the "
    "iteration-300 checkpoint.",
    "Retrieval is evaluated in two modes — the embedder and chunker "
    "alone, and the full pipeline the application actually runs — "
    "because they answer different questions.",
    "The measured gain of the hybrid-plus-rerank stack is about one "
    "document in twenty-one, which is inside the noise of a test set that "
    "size. It is reported as such, and growing the query set is a "
    "prerequisite for tuning retrieval further.",
])

para(doc, "Future Enhancements", size=11.5, bold=True, after=4,
     keep_next=True)
bullets(doc, [
    "Malayalam and mixed Malayalam-English OCR, validated against a real "
    "bilingual sample rather than assumed from the Tesseract language pack.",
    "A second fine-tuning round on the accumulated human corrections, which "
    "the export already produces in training format.",
    "A larger evaluation set for retrieval, so that reranking changes can be "
    "measured rather than guessed at.",
    "Deployment to a shared KMRL GPU server through the existing "
    "OpenAI-compatible backend, giving concurrent multi-user access without "
    "changing the pipeline.",
    "Deeper CAD support: reading dimensions and revision history from the "
    "title block, and linking a drawing to the documents that reference it.",
    "Calendar and digest integration, so extracted deadlines can be "
    "subscribed to rather than polled.",
    "Cross-reference discovery between documents that cite the same "
    "reference numbers, building a navigable graph of the archive.",
])

doc.save(str(OUT))
print("wrote", OUT, OUT.stat().st_size // 1024, "KB")
