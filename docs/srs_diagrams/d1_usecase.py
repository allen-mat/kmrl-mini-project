import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import *   # noqa

W, H = 1380, 1020
d = Doc(W, H, "Fig. 4.1  Use Case Diagram — KMRL Document Intelligence System")

# ---- system boundary ----------------------------------------------------
d.add('<rect x="250" y="62" width="960" height="888" rx="6" fill="#FCFDFE" '
      'stroke="#8A97A4" stroke-width="1.8"/>')
d.add(text(730, 92, "KMRL Document Intelligence System", 15.5,
           weight="bold", fill="#4A5763"))

# ---- actors -------------------------------------------------------------
viewer = Actor(95, 295, "Viewer", 14)
officer = Actor(95, 640, "Officer", 14)
admin = Actor(95, 905, "Admin", 14)
llm = Actor(1295, 500, ["Local LLM Runtime", "(Ollama / MLX)"], 14)
d.add(viewer, officer, admin, llm)

# actor generalisation: Admin -> Officer -> Viewer
d.add(f'<line x1="95" y1="610" x2="95" y2="356" stroke="{LINE}" '
      f'stroke-width="1.5" marker-end="url(#tri)"/>')
d.add(f'<line x1="95" y1="875" x2="95" y2="701" stroke="{LINE}" '
      f'stroke-width="1.5" marker-end="url(#tri)"/>')

# ---- column 1: user-facing use cases -----------------------------------
C1, RX1, RY1 = 420, 112, 34
uc_login = Ell(C1, 145, RX1, RY1, "Login / Authenticate", 14)
uc_search = Ell(C1, 241, RX1, RY1, "Search Archive", 14)
uc_ask = Ell(C1, 337, RX1, RY1, ["Ask the Archive", "(RAG Q & A)"], 13.5)
uc_browse = Ell(C1, 433, RX1, RY1, ["Browse Documents", "& View Insights"], 13.5)
uc_upload = Ell(C1, 529, RX1, RY1, "Upload Document", 14)
uc_org = Ell(C1, 625, RX1, RY1, "Organize Archive", 14)
uc_review = Ell(C1, 721, RX1, RY1, ["Review Low-", "Confidence Documents"], 13.5)
uc_rti = Ell(C1, 817, RX1, RY1, "Draft RTI Response", 14)
uc_admin = Ell(C1, 905, RX1, RY1, ["Manage Users &", "View Audit Log"], 13.5)

# ---- column 2: included / extending use cases ---------------------------
C2, RX2, RY2 = 740, 108, 31
uc_retr = Ell(C2, 245, RX2, RY2, ["Retrieve Chunks", "(Hybrid + Rerank)"], 13)
uc_proc = Ell(C2, 529, RX2, RY2, "Process Document", 13.5)
uc_cad = Ell(C2, 625, RX2, RY2, ["Catalogue", "CAD Drawing"], 13)
uc_plan = Ell(C2, 721, RX2, RY2, ["Plan Rename", "& Sort"], 13)
uc_fix = Ell(C2, 817, RX2, RY2, "Correct Labels", 13.5)

# ---- column 3: pipeline steps ------------------------------------------
C3, RX3, RY3 = 1060, 118, 31
uc_gen = Ell(C3, 325, RX3, RY3, ["Generate Grounded", "Answer + Citations"], 12.8)
uc_conv = Ell(C3, 405, RX3, RY3, ["Convert to Markdown", "(OCR if scanned)"], 12.8)
uc_cls = Ell(C3, 481, RX3, RY3, ["Classify Department", "& Document Type"], 12.8)
uc_sum = Ell(C3, 557, RX3, RY3, ["Summarise & Extract", "Entities"], 12.8)
uc_idx = Ell(C3, 633, RX3, RY3, ["Index Embeddings", "(ChromaDB)"], 12.8)

d.add(uc_login, uc_search, uc_ask, uc_browse, uc_upload, uc_org, uc_review,
      uc_rti, uc_admin, uc_retr, uc_proc, uc_cad, uc_plan, uc_fix,
      uc_gen, uc_conv, uc_cls, uc_sum, uc_idx)

# ---- associations -------------------------------------------------------
for uc in (uc_login, uc_search, uc_ask, uc_browse):
    d.add(link(viewer, uc, "assoc"))
for uc in (uc_upload, uc_org, uc_review, uc_rti):
    d.add(link(officer, uc, "assoc"))
d.add(link(admin, uc_admin, "assoc"))
d.add(link(llm, uc_cls, "assoc"))
d.add(link(llm, uc_sum, "assoc"))
d.add(poly([(1295, 470), (1295, 325), (1181, 325)], "assoc"))

INC, EXT = "«include»", "«extend»"
BLU = "#1F4F82"

# ---- include -------------------------------------------------------------
d.add(link(uc_search, uc_retr, "dep", INC, lfill=BLU, ldy=-9, lsize=12))
d.add(link(uc_ask, uc_retr, "dep", INC, lfill=BLU, lpos=0.55, ldy=14, lsize=12))
d.add(link(uc_ask, uc_gen, "dep", INC, lfill=BLU, lpos=0.42, ldy=-9, lsize=12))
d.add(link(uc_upload, uc_proc, "dep", INC, lfill=BLU, ldy=-9, lsize=12))
d.add(link(uc_org, uc_plan, "dep", INC, lfill=BLU, lpos=0.5, ldy=-9, lsize=12))
for uc in (uc_conv, uc_cls, uc_sum, uc_idx):
    d.add(link(uc_proc, uc, "dep", INC, lfill=BLU, ldy=-7, lsize=11.5))

# ---- extend --------------------------------------------------------------
d.add(link(uc_cad, uc_proc, "dep", [EXT, "{file is DWG / DXF}"],
           lfill=BLU, ldx=-78, ldy=-4, lsize=11.5))
d.add(link(uc_fix, uc_review, "dep", [EXT, "{confidence < 0.6}"],
           lfill=BLU, lpos=0.5, ldy=-16, lsize=11.5))

# ---- notes ---------------------------------------------------------------
d.add('<rect x="885" y="752" width="320" height="120" rx="4" fill="#FAFAF6" '
      'stroke="#9A9A8E" stroke-width="1.2"/>')
d.add(text(900, 774, "Notes", 13, anchor="start", weight="bold", fill="#55554C"))
for i, ln in enumerate([
        "1.  Every use case except Login performs a role",
        "     check — Viewer < Officer < Admin.",
        "2.  «include» : the base use case always performs",
        "     the included one. «extend» : only when the",
        "     guard condition in braces holds."]):
    d.add(text(900, 792 + i * 16.5, ln, 11.6, anchor="start", fill="#444"))

d.save("d1_usecase")
