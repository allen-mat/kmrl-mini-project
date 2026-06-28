#!/usr/bin/env python3
"""KMRL Document Intelligence — written abstract generator.

Regenerates docs/KMRL_Document_Intelligence_Abstract.docx
(abstract + keywords + objectives).

Run:
    pip install python-docx
    python scripts/generate_abstract_doc.py
"""
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
import os

TEAL = RGBColor(0x0A, 0x53, 0x52)
GREY = RGBColor(0x5B, 0x6B, 0x6B)

doc = Document()
for sec in doc.sections:
    sec.top_margin = Inches(0.9); sec.bottom_margin = Inches(0.9)
    sec.left_margin = Inches(1.0); sec.right_margin = Inches(1.0)

normal = doc.styles["Normal"]
normal.font.name = "Calibri"; normal.font.size = Pt(11.5)

def heading(text, size=20, color=TEAL, after=4, align=WD_ALIGN_PARAGRAPH.LEFT, before=0):
    p = doc.add_paragraph(); p.alignment = align
    p.paragraph_format.space_after = Pt(after); p.paragraph_format.space_before = Pt(before)
    r = p.add_run(text); r.bold = True; r.font.size = Pt(size); r.font.color.rgb = color
    return p

def small(text, color=GREY, size=10.5, align=WD_ALIGN_PARAGRAPH.LEFT):
    p = doc.add_paragraph(); p.alignment = align
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(text); r.font.size = Pt(size); r.font.color.rgb = color
    return p

def body(text, justify=True, after=8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justify else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(after); p.paragraph_format.line_spacing = 1.25
    p.add_run(text)
    return p

# --- header block
heading("KMRL Document Intelligence", 22, TEAL, after=2, align=WD_ALIGN_PARAGRAPH.CENTER)
small("A Local-First AI System for Automated Search, Classification and "
      "Organization of Institutional Documents",
      color=RGBColor(0x16,0x21,0x24), size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
small("Mini Project  ·  in association with Kochi Metro Rail Limited (KMRL)  ·  June 2026",
      align=WD_ALIGN_PARAGRAPH.CENTER)
small("Allen Mathew John  ·  Benedict Shaji  ·  Bharat Shain  ·  Hariprasad Sunilkumar",
      color=RGBColor(0x16,0x21,0x24), size=11, align=WD_ALIGN_PARAGRAPH.CENTER)
small("Dept. of CSBS, Semester 5  ·  Rajagiri School of Engineering & Technology  ·  Guide: <faculty guide>",
      align=WD_ALIGN_PARAGRAPH.CENTER)

doc.add_paragraph().paragraph_format.space_after = Pt(2)

# --- Abstract
heading("Abstract", 15)
body(
"Kochi Metro Rail Limited (KMRL) manages a large and growing archive of documents "
"that span many departments — engineering reports, maintenance logs, safety circulars, "
"vendor invoices, official correspondence and CAD drawings. These files are scattered "
"across departments, inconsistently named, and difficult to search; critical information "
"is often locked inside scanned PDFs that conventional keyword search cannot read. This "
"project proposes a local-first document-intelligence system that ingests this "
"heterogeneous archive and makes it findable, summarized, classified and automatically "
"organized, while running entirely on commodity hardware so that confidential data never "
"leaves the premises.")
body(
"The system normalizes every supported format (PDF, DOCX, XLSX, scanned images and email) "
"into clean Markdown as a single common substrate, using Docling and MarkItDown for "
"conversion and Tesseract OCR for scanned documents. On this substrate it performs four "
"functions: automatic classification of each document by department, type and date; "
"abstractive summarization; semantic retrieval through a Retrieval-Augmented Generation "
"(RAG) pipeline built on bge-small embeddings and a ChromaDB vector store; and a "
"non-destructive batch organizer that renames and sorts an existing messy folder. All "
"inference is performed locally by a quantised Qwen2.5-7B-Instruct model served through "
"Ollama or MLX. Engineering drawings are deliberately catalogued — their title-block "
"metadata and annotations are indexed — rather than converted, to avoid lossy "
"transformation of safety-critical information.")
body(
"The centrepiece of the work is a fine-tuned classifier: a LoRA adapter trained on "
"synthetic, KMRL-style labelled data, so that even the training process keeps real data "
"off the internet. The project measures the base model's classification accuracy as a "
"baseline, applies fine-tuning, and re-measures to demonstrate a concrete, reportable "
"improvement. Search and summarization rely on prompting and retrieval rather than "
"training. Delivered over a six-to-eight week roadmap by a four-member team working in "
"parallel slices, the expected outcomes are an end-to-end offline pipeline, a working "
"semantic search and auto-organizer, a fine-tuned classifier that beats its baseline, and "
"reported metrics for accuracy, retrieval quality and estimated staff time saved.",
after=10)

# --- Keywords
p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(10)
r = p.add_run("Keywords:  "); r.bold = True; r.font.color.rgb = TEAL; r.font.size = Pt(11)
p.add_run("Document intelligence · Local LLM · Retrieval-Augmented Generation (RAG) · "
          "OCR · Text classification · LoRA fine-tuning · On-premise / air-gapped AI · "
          "Kochi Metro Rail Limited").font.size = Pt(11)

# --- Objectives
heading("Objectives", 15, before=4)
for it in [
    "Convert heterogeneous document formats into a clean, uniform Markdown representation.",
    "Provide accurate semantic search and retrieval over the entire archive.",
    "Generate concise summaries and key points for each document.",
    "Automatically classify documents by department, type and date, and organize them non-destructively.",
    "Demonstrate a measurable accuracy gain from a locally fine-tuned classifier, with all data kept on-premise.",
]:
    pp = doc.add_paragraph(style="List Bullet"); pp.paragraph_format.space_after = Pt(3)
    pp.add_run(it).font.size = Pt(11)

out = os.path.expanduser("~/projects/kmrl-mini-project/docs")
os.makedirs(out, exist_ok=True)
path = os.path.join(out, "KMRL_Document_Intelligence_Abstract.docx")
doc.save(path)
print("SAVED:", path)
