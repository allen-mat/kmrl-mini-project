import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import *   # noqa

W, H = 1180, 1240
d = Doc(W, H, "Fig. 3.2  Document Processing Workflow")

MX, LX, RX = 560, 175, 960     # main, left and right columns
BW, BH = 420, 62               # process box
FS = 13


def box(cx, cy, label, w=BW, h=BH, fill=PR_F, stroke=PR_S):
    r = Rct(cx, cy, w, h, label, FS, fill=fill, stroke=stroke, rx=6)
    d.add(r)
    return r


def term(cx, cy, label, w=BW):
    r = Rct(cx, cy, w, 56, label, FS, fill=EX_F, stroke=EX_S, rx=28,
            weight="bold")
    d.add(r)
    return r


def store(cx, cy, tag, label):
    d.add(Store(cx, cy, 230, 46, tag, label, 12))


def diamond(cx, cy, label, hw=170, hh=56):
    d.add(f'<polygon points="{cx},{cy - hh} {cx + hw},{cy} {cx},{cy + hh} '
          f'{cx - hw},{cy}" fill="{UC_F}" stroke="{UC_S}" stroke-width="1.6"/>')
    d.add(lines(cx, cy, label, FS, lh=16))


def down(y1, y2, x=MX):
    d.add(poly([(x, y1), (x, y2)], "flow"))


def tag(x, y, s, anchor="middle"):
    d.add(text(x, y, s, 12.5, anchor=anchor, weight="bold", fill=UC_S,
               halo=True))


term(MX, 96, ["File arrives — Upload screen or data/inbox watcher"], 520)
down(124, 160)
box(MX, 192, ["Validate extension, save to a private temp folder,",
              "return { doc_id, status: processing } immediately"])
down(223, 258)
box(MX, 290, ["doc_id = sha1(file content)",
              "identical re-uploads map to the same record"])
down(321, 360)
diamond(MX, 416, ["CAD / engineering file?", "(DWG, DXF, STEP …)"])

# ---- CAD branch (right) ---------------------------------------------------
d.add(poly([(MX + 170, 416), (RX - 150, 416)], "flow"))
tag(MX + 205, 406, "Yes")
box(RX, 416, ["CAD catalogue: title block,", "layers, drawing metadata"], 300)
d.add(poly([(RX, 447), (RX, 520)], "flow"))
box(RX, 552, ["Index metadata only —", "file is never converted"], 300)
d.add(poly([(RX + 120, 583), (RX + 120, 1196), (MX + 220, 1196)], "flow"))
d.add(lines(RX + 108, 760, ["metadata to D2,", "CAD record to D1"], 12, anchor="end", fill="#333", halo=True))

# ---- main branch ----------------------------------------------------------
down(472, 512)
tag(MX + 18, 494, "No", "start")
box(MX, 544, ["Convert to Markdown", "Docling (rich) · MarkItDown fallback"])
down(575, 612)
diamond(MX, 664, ["Scanned page or image", "with no text layer?"], 160, 52)
d.add(poly([(MX - 160, 664), (LX + 120, 664)], "flow"))
tag(MX - 192, 654, "Yes")
box(LX, 664, ["OCR the page", "Tesseract / RapidOCR"], 240)
d.add(poly([(LX, 695), (LX, 800), (MX - BW / 2, 800)], "flow"))
tag(MX + 18, 738, "No", "start")
down(716, 768)
box(MX, 800, ["Classify with the local LLM: department, document",
              "type, date, subject, confidence (validated, 1 retry)"])
down(831, 860)
box(MX, 892, ["Summarise + extract entities (one LLM call):",
              "summary, key points, refs, dates, deadlines, amounts"])
down(923, 952)
box(MX, 984, ["Chunk (1200 / 150 chars) and embed with bge-small;",
              "save record — status: ready"])
store(MX - BW / 2 - 150, 984, "D2", ["Vector index", "(ChromaDB)"])
store(MX + BW / 2 + 150, 984, "D1", ["Document store", "(SQLite)"])
d.add(poly([(MX - BW / 2, 984), (MX - BW / 2 - 33, 984)], "flow"))
d.add(poly([(MX + BW / 2, 984), (MX + BW / 2 + 33, 984)], "flow"))
down(1015, 1054)
diamond(MX, 1100, ["confidence < 0.70?"], 130, 42)
d.add(poly([(MX - 130, 1100), (LX + 120, 1100)], "flow"))
tag(MX - 160, 1090, "Yes")
box(LX, 1100, ["Flag for the Review queue", "(officer confirms labels)"], 240)
d.add(poly([(LX, 1131), (LX, 1196), (MX - 220, 1196)], "flow"))
d.add(poly([(MX, 1142), (MX, 1166)], "flow"))
tag(MX + 14, 1160, "No", "start")
term(MX, 1196, ["Ready: searchable in Search, Ask, Documents and Insights"], 440)
d.save("d8_workflow")
