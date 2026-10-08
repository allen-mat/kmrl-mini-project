import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rkit import *   # noqa

W, H = 1480, 940
d = Doc(W, H)
F = lambda pts, lab=None, at=None, a="middle", dy=-8: (
    d.add(poly(pts, "flow")),
    lab and d.add(lines(at[0], at[1] + dy, lab, 13, anchor=a, lh=16,
                        halo=True)))
st = lambda cx, cy, lab, w=170, h=50: d.add(action(cx, cy, lab, w, h, 14))

R = 120
d.add(start(200, 30))
F([(200, 43), (200, R - 26)])
st(200, R, "Queued")
st(480, R, "Converting")
st(770, R, "Indexing")
st(1060, R, "Classifying")
st(1340, R, "Summarising")
st(200, 300, "Cataloguing")
st(480, 620, "Error")

F([(285, R), (395, R)], ["[ text document ]"], (340, R - 6))
F([(565, R), (685, R)], ["Markdown", "extracted"], (625, R - 14))
F([(855, R), (975, R)], ["chunks embedded", "/ searchable"], (915, R - 14))
F([(1145, R), (1255, R)], ["labels saved", "/ queue phase 2"], (1200, R - 14))
F([(200, R + 25), (200, 275)], ["[ .dwg / .dxf ]"], (212, 215), "start")

# composite Ready state ------------------------------------------------
X1, Y1, X2, Y2 = 640, 420, 1450, 780
d.add(f'<rect x="{X1}" y="{Y1}" width="{X2 - X1}" height="{Y2 - Y1}" rx="22" '
      f'fill="#F6F9FC" stroke="{ACT_S}" stroke-width="1.8"/>')
d.add(f'<line x1="{X1}" y1="{Y1 + 40}" x2="{X2}" y2="{Y1 + 40}" '
      f'stroke="{ACT_S}" stroke-width="1.2"/>')
d.add(text(X1 + 20, Y1 + 26, "Ready", 16, anchor="start", weight="bold",
           fill="#173A5E"))
d.add(text(X1 + 84, Y1 + 26, "— searchable in Search, Ask, Documents, "
           "Insights", 13.5, anchor="start", fill="#4A5763"))

d.add(start(700, 600, 11))
F([(711, 600), (762, 600)])
d.add(decision(810, 600, "", 46, 26))
st(1065, 520, "Auto-labelled", 180)
st(1065, 690, "Needs Review", 180)
st(1310, 600, "Verified", 170)
F([(810, 574), (810, 520), (973, 520)], ["[ confidence ≥ 0.70 ]"],
  (886, 520), dy=-12)
F([(810, 626), (810, 690), (973, 690)], ["[ confidence < 0.70 ]"],
  (886, 690), dy=24)
F([(1155, 520), (1310, 520), (1310, 573)], ["officer edits", "labels"],
  (1232, 520), dy=-22)
F([(1155, 690), (1310, 690), (1310, 627)], ["officer corrects", "labels"],
  (1232, 690), dy=30)

# into / out of Ready ----------------------------------------------------
F([(1340, R + 25), (1340, Y1)], ["summary + entities", "saved (or summary",
                                 "failed — kept as is)"], (1352, 260),
  "start", dy=0)
F([(290, 300), (770, 300), (770, Y1)], ["metadata indexed", "(no LLM)"],
  (640, 300), dy=-24)
d.add(hop(480, 300, 9, "h"))

# error loop ------------------------------------------------------------
F([(480, R + 25), (480, 595)], ["exception /", "no text extracted"],
  (492, 470), "start", dy=0)
F([(395, 620), (80, 620), (80, R), (115, R)], ["re-upload"], (92, 400),
  "start", dy=0)

# duplicates ------------------------------------------------------------
st(1045, 885, "Hidden Duplicate", 200)
F([(990, Y2), (990, 860)], ["hide near-", "duplicate"], (978, 820), "end",
  dy=0)
F([(1100, 860), (1100, Y2)], ["reopen"], (1112, 820), "start", dy=0)

d.save("4.8_state_transition_diagram")
