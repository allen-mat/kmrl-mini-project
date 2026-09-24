import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import *   # noqa

W, H = 1420, 1095
d = Doc(W, H, "Fig. 4.6  Data Flow Diagram — Level 1")
FS = 14.5

# ---- external entities --------------------------------------------------
e_in = Rct(115, 150, 200, 70, ["Inbox / Archive", "Folder"], 14)
e_llm = Rct(1300, 330, 200, 70, ["Local LLM Runtime", "(Ollama / MLX)"], 14)
e_st = Rct(115, 760, 200, 76, ["KMRL Staff", "(Viewer / Officer / Admin)"], 13.5)
e_st2 = Rct(1300, 530, 200, 76, ["KMRL Staff *", "(Viewer / Officer / Admin)"],
            13.5, double=True)

# ---- processes ----------------------------------------------------------
p1 = Circ(420, 150, 62, "1.0", ["Ingest &", "Convert"], 13.5)
p2 = Circ(720, 150, 62, "2.0", ["Classify &", "Summarise"], 13.5)
p3 = Circ(1020, 150, 62, "3.0", ["Index &", "Embed"], 13.5)
p7 = Circ(420, 330, 62, "7.0", ["Review &", "Correct Labels"], 12.8)
p4 = Circ(720, 530, 62, "4.0", ["Retrieve", "& Rank"], 13.5)
p5 = Circ(1020, 530, 62, "5.0", ["Generate", "Grounded Answer"], 12.3)
p6 = Circ(420, 760, 62, "6.0", ["Authenticate", "& Authorise"], 12.8)
p8 = Circ(720, 760, 62, "8.0", ["Organize", "Archive"], 13.5)

# ---- data stores --------------------------------------------------------
d1 = Store(720, 330, 230, 44, "D1", "Document Store (SQLite)", 13)
d2 = Store(1020, 330, 230, 44, "D2", "Vector Index (ChromaDB)", 13)
d4 = Store(1020, 760, 230, 44, "D4", "Conversation Store", 13)
d3 = Store(420, 990, 230, 44, "D3", "User & Audit Store", 13)
d5 = Store(720, 990, 230, 44, "D5", "Organized Archive", 13)

d.add(e_in, e_llm, e_st, e_st2, p1, p2, p3, p7, p4, p5, p6, p8,
      d1, d2, d4, d3, d5)

L = lambda x, y, t, a="middle": lines(x, y, t, FS, anchor=a, lh=17, halo=True)

# ---- ingestion chain ----------------------------------------------------
d.add(poly([(215, 150), (356, 150)], "flow"))
d.add(L(286, 120, ["raw files (PDF, DOCX,", "XLSX, scans, DWG)"]))
d.add(poly([(482, 150), (656, 150)], "flow"))
d.add(L(569, 120, ["normalised", "Markdown"]))
d.add(poly([(782, 150), (956, 150)], "flow"))
d.add(L(869, 120, ["labelled +", "summarised doc"]))

d.add(link(p2, e_llm, "biflow"))
d.add(L(880, 268, ["prompt  ⇄  labels,", "summary, entities"]))
d.add(hop(1020, 243, 9, angle=17.3))

d.add(poly([(720, 212), (720, 306)], "flow"))
d.add(L(706, 262, "document record", "end"))
d.add(poly([(1020, 212), (1020, 306)], "flow"))
d.add(L(1046, 228, ["chunks +", "embeddings"], "start"))

# ---- review & correct ---------------------------------------------------
d.add(poly([(482, 330), (603, 330)], "biflow"))
d.add(L(543, 316, "corrected labels"))
d.add(link(e_st, p7, "flow"))
d.add(L(278, 566, "label correction", "start"))
d.add(link(e_st, p1, "flow"))
d.add(L(278, 478, "uploaded document", "start"))

# ---- query path ---------------------------------------------------------
d.add(link(e_st, p4, "flow"))
d.add(L(455, 598, "search query / question"))
d.add(poly([(720, 468), (720, 354)], "biflow"))
d.add(L(706, 412, ["document", "metadata"], "end"))
d.add(link(d2, p4, "flow"))
d.add(L(878, 412, "candidate chunks"))
d.add(poly([(782, 530), (956, 530)], "flow"))
d.add(L(869, 502, ["top-k chunks", "+ citations"]))
d.add(link(p5, e_llm, "biflow"))
d.add(L(1156, 448, ["grounded prompt ⇄", "answer tokens"]))
d.add(poly([(1020, 592), (1020, 736)], "biflow"))
d.add(L(1034, 658, ["chat history ⇄", "new turn + citations"], "start"))
d.add(poly([(1082, 530), (1198, 530)], "flow"))
d.add(L(1125, 500, ["grounded answer", "+ citations"]))

# ---- authentication -----------------------------------------------------
d.add(poly([(215, 760), (356, 760)], "biflow"))
d.add(L(289, 706, ["credentials ⇄", "token + role"]))
d.add(poly([(420, 822), (420, 966)], "biflow"))
d.add(L(434, 922, ["user record,", "audit entry"], "start"))

# ---- organize -----------------------------------------------------------
d.add(poly([(115, 798), (115, 880), (720, 880), (720, 824)], "flow"))
d.add(hop(420, 880, 9, "h"))
d.add(L(580, 866, "organise request (folder)"))
d.add(poly([(603, 340), (560, 340), (560, 748), (655, 748)], "flow"))
d.add(hop(560, 590, 9, "v"))
d.add(L(548, 470, ["labels + dates", "for the plan"], "end"))
d.add(poly([(720, 822), (720, 966)], "flow"))
d.add(L(734, 892, ["renamed + sorted", "copies"], "start"))

# ---- legend -------------------------------------------------------------
d.add(text(30, 1050, "*  a repeat of the same KMRL Staff external entity, "
           "shown twice so that flows need not cross the diagram.   "
           "⌒  a line hop: the two flows cross without joining.",
           13, anchor="start", fill="#555", italic=True))
d.add(text(30, 1072, "Plain keyword / semantic search returns process 4.0’s "
           "ranked results straight to the user; 5.0 is entered only for a "
           "natural-language question.", 12, anchor="start", fill="#555",
           italic=True))
d.save("d6_dfd1")
