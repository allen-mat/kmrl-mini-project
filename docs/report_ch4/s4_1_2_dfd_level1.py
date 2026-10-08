import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rkit import *   # noqa

W, H = 1540, 870
d = Doc(W, H)
FS = 14
L = lambda x, y, t, a="middle": lines(x, y, t, FS, anchor=a, lh=17, halo=True)

A, B, C, D_, E = 130, 440, 780, 1110, 1400
R1, R2, R3, R4 = 110, 330, 570, 800

# ---- external entities --------------------------------------------------
inbox = Rct(A, R1, 220, 70, ["Inbox Watch", "Folder"], 14)
llm = Rct(E, R1, 220, 70, ["Local LLM Runtime", "(Ollama / MLX)"], 14)
staff = Rct(A, R2, 220, 76, ["KMRL Staff", "(Viewer / Officer)"], 14)
admin = Rct(A, R3, 220, 70, ["Administrator"], 14)
staff2 = Rct(E, R3, 220, 76, ["KMRL Staff *", "(Officer)"], 14, double=True)
llm2 = Rct(D_, R4, 220, 70, ["Local LLM Runtime *", "(Ollama / MLX)"], 14,
           double=True)

# ---- processes ----------------------------------------------------------
p1 = Circ(B, R3, 62, "1.0", ["Authenticate", "& Authorise"], 13)
p2 = Circ(B, R1, 62, "2.0", ["Ingest &", "Convert"], 13.5)
p3 = Circ(C, R1, 62, "3.0", ["Index &", "Embed"], 13.5)
p4 = Circ(D_, R1, 62, "4.0", ["Classify &", "Enrich"], 13.5)
p5 = Circ(C, R3, 62, "5.0", ["Search &", "Answer"], 13.5)
p6 = Circ(E, R2, 62, "6.0", ["Review &", "Correct Labels"], 12.5)
p7 = Circ(D_, R3, 62, "7.0", ["Organize", "Archive"], 13.5)

# ---- data stores --------------------------------------------------------
d2 = Store(C, R2, 236, 44, "D2", "Vector Index (ChromaDB)", 13)
d1 = Store(D_, R2, 236, 44, "D1", "Document Store (SQLite)", 13)
d3 = Store(B, R4, 236, 44, "D3", "Users & Audit Log", 13)
d4 = Store(C, R4, 236, 44, "D4", "Conversations", 13)
d5 = Store(E, R4, 236, 44, "D5", "Organized Archive", 13)

d.add(inbox, llm, staff, admin, staff2, llm2, p1, p2, p3, p4, p5, p6, p7,
      d1, d2, d3, d4, d5)

# ---- ingestion row ------------------------------------------------------
d.add(poly([(240, R1), (376, R1)], "flow"))
d.add(L(308, R1 - 22, "raw files"))
d.add(poly([(502, R1), (716, R1)], "flow"))
d.add(L(609, R1 - 26, ["normalised", "Markdown"]))
d.add(poly([(842, R1), (1046, R1)], "flow"))
d.add(L(944, R1 - 26, ["searchable", "document text"]))
d.add(poly([(1172, R1), (1288, R1)], "biflow"))
d.add(L(1230, R1 - 34, ["prompts ⇄", "labels, summary,", "entities"]))

d.add(poly([(C, R1 + 62), (C, R2 - 23)], "flow"))
d.add(L(C - 12, 220, ["chunks +", "embeddings"], "end"))
d.add(poly([(D_, R1 + 62), (D_, R2 - 23)], "flow"))
d.add(L(D_ + 12, 220, ["labels, summary,", "entities, status"], "start"))

# ---- staff on the left --------------------------------------------------
d.add(link(staff, p2, "flow"))
d.add(L(298, 250, ["uploaded", "document"], "start"))
d.add(link(staff, p1, "biflow"))
d.add(L(272, 460, ["credentials ⇄", "token + role"], "end"))
d.add(link(staff, p5, "biflow"))
d.add(L(560, 400, ["search query / question ⇄", "ranked results, cited answer"]))
d.add(poly([(240, R3), (376, R3)], "biflow"))
d.add(L(308, R3 + 34, ["user accounts ⇄", "audit log"]))
d.add(poly([(B, R3 + 62), (B, R4 - 23)], "biflow"))
d.add(L(B + 12, 700, ["user record,", "audit entry"], "start"))

# ---- query path ---------------------------------------------------------
d.add(poly([(C, R2 + 23), (C, R3 - 62)], "flow"))
d.add(L(C + 12, 430, ["candidate", "chunks"], "start"))
d.add(link(d1, p5, "flow"))
d.add(L(965, 445, ["metadata,", "summaries"], "start"))
d.add(poly([(C, R3 + 62), (C, R4 - 23)], "biflow"))
d.add(L(C - 12, 700, ["chat history ⇄", "new turn + sources"], "end"))
d.add(link(p5, llm2, "biflow"))
d.add(L(965, 668, ["grounded prompt ⇄", "answer tokens"], "start"))

# ---- review + organise --------------------------------------------------
d.add(poly([(1228, R2), (1338, R2)], "biflow"))
d.add(L(1283, R2 - 34, ["low-confidence", "docs ⇄ fixes"]))
d.add(poly([(E, R3 - 38), (E, R2 + 62)], "flow"))
d.add(L(E + 12, 465, ["label", "corrections"], "start"))
d.add(poly([(D_, R2 + 23), (D_, R3 - 62)], "flow"))
d.add(L(D_ + 12, 432, ["labels +", "dates"], "start"))
d.add(poly([(1290, R3 - 16), (1172, R3 - 16)], "flow"))
d.add(L(1231, R3 - 40, "organise request"))
d.add(poly([(1172, R3 + 16), (1290, R3 + 16)], "flow"))
d.add(L(1231, R3 + 40, "dry-run plan"))
d.add(link(p7, d5, "flow"))
d.add(L(1272, 700, ["renamed +", "sorted copies"], "start"))

d.save("4.1.2_dfd_level1")
