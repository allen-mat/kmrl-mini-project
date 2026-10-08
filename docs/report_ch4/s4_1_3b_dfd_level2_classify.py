import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rkit import *   # noqa

W, H = 1560, 780
d = Doc(W, H)
FS = 14
L = lambda x, y, t, a="middle": lines(x, y, t, FS, anchor=a, lh=17, halo=True)
SIB = dict(fill="#F3F3F3", stroke="#8A8A8A")

R1, R2, R3 = 270, 500, 690
p30 = Circ(110, R1, 62, "3.0", ["Index &", "Embed"], 13, **SIB)
p1 = Circ(390, R1, 64, "4.1", ["Build", "Excerpt Prompt"], 12.5)
p2 = Circ(690, R1, 64, "4.2", ["Classify", "with LLM"], 13)
p3 = Circ(990, R1, 64, "4.3", ["Validate &", "Retry Once"], 13)
p4 = Circ(1290, R1, 64, "4.4", ["Save Labels", "& Re-tag Index"], 12.3)
p5 = Circ(1290, R3, 64, "4.5", ["Summarise &", "Extract Entities"], 12)
llm = Rct(690, 70, 230, 70, ["Local LLM Runtime", "(Ollama / MLX)"], 14)
llm2 = Rct(940, R3, 230, 70, ["Local LLM Runtime *", "(Ollama / MLX)"], 14,
           double=True)
d1 = Store(1290, R2, 236, 44, "D1", "Document Store (SQLite)", 13)
d2 = Store(940, R2, 236, 44, "D2", "Vector Index (ChromaDB)", 13)
tax = Store(390, R2, 236, 44, "D6", "Taxonomy (9 depts, 9 types)", 12.5)
d.add(p30, p1, p2, p3, p4, p5, llm, llm2, d1, d2, tax)

d.add(poly([(172, R1), (326, R1)], "flow"))
d.add(L(249, R1 - 26, ["document", "Markdown"]))
d.add(poly([(390, R2 - 23), (390, R1 + 64)], "flow"))
d.add(L(402, 400, ["allowed departments", "+ document types"], "start"))
d.add(poly([(454, R1), (626, R1)], "flow"))
d.add(L(540, R1 - 26, ["head + tail excerpt,", "JSON schema"]))
d.add(poly([(680, 105), (680, R1 - 64)], "flow"))
d.add(poly([(700, R1 - 64), (700, 105)], "flow"))
d.add(L(668, 168, "prompt", "end"))
d.add(L(712, 168, "JSON reply", "start"))
d.add(poly([(754, R1 - 12), (926, R1 - 12)], "flow"))
d.add(L(840, R1 - 38, "raw labels"))
d.add(poly([(926, R1 + 12), (754, R1 + 12)], "flow"))
d.add(L(840, R1 + 38, ["validation error", "(retry once)"]))
d.add(poly([(1054, R1), (1226, R1)], "flow"))
d.add(L(1140, R1 - 44, ["department, doc_type,", "date, subject,", "confidence"]))
d.add(L(990, R1 + 98, ["still invalid ⇒", "confidence 0", "(review queue)"]))
d.add(poly([(1290, R1 + 64), (1290, R2 - 23)], "flow"))
d.add(L(1302, 395, ["labels +", "confidence"], "start"))
d.add(link(p4, d2, "flow"))
d.add(L(1062, 445, ["labels on", "chunk metadata"], "start"))
d.add(poly([(1354, R1), (1440, R1), (1440, R3), (1354, R3)], "flow"))
d.add(L(1452, 480, ["phase-2", "task", "(queued)"], "start"))
d.add(poly([(1290, R3 - 64), (1290, R2 + 23)], "flow"))
d.add(L(1302, 595, ["summary, key points,", "refs, deadlines"], "start"))
d.add(poly([(1226, R3), (1055, R3)], "biflow"))
d.add(L(1140, R3 - 34, ["summary prompt ⇄", "JSON reply"]))

d.save("4.1.3b_dfd_level2_classify")
