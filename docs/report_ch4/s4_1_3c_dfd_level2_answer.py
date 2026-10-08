import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rkit import *   # noqa

W, H = 1720, 720
d = Doc(W, H)
FS = 14
L = lambda x, y, t, a="middle": lines(x, y, t, FS, anchor=a, lh=17, halo=True)

R0, R1, R2 = 230, 470, 640
staff = Rct(120, R0, 210, 76, ["KMRL Staff", "(Viewer / Officer)"], 14)
llm1 = Rct(120, R1, 210, 70, ["Local LLM Runtime", "(Ollama / MLX)"], 14)
p1 = Circ(400, R0, 64, "5.1", ["Condense", "Follow-up"], 13)
p2 = Circ(700, 100, 64, "5.2", ["Vector", "Search"], 13)
p3 = Circ(700, 360, 64, "5.3", ["BM25 Lexical", "Search"], 12.5)
p4 = Circ(1000, R0, 64, "5.4", ["Blend &", "Rerank"], 13)
p5 = Circ(1300, R0, 64, "5.5", ["Build Grounded", "Prompt"], 12)
p6 = Circ(1300, R1, 64, "5.6", ["Generate &", "Stream Answer"], 12.3)
llm2 = Rct(1590, R1, 210, 70, ["Local LLM Runtime *", "(Ollama / MLX)"], 14,
           double=True)
staff2 = Rct(1300, R2 + 10, 230, 70, ["KMRL Staff *", "(Viewer / Officer)"],
             14, double=True)
d2 = Store(700, R0, 236, 44, "D2", "Vector Index (ChromaDB)", 13)
d1 = Store(1300, 60, 236, 44, "D1", "Document Store (SQLite)", 13)
d4 = Store(400, R1, 236, 44, "D4", "Conversations", 13)
d.add(staff, llm1, p1, p2, p3, p4, p5, p6, llm2, staff2, d2, d1, d4)

d.add(poly([(225, R0), (336, R0)], "flow"))
d.add(L(280, R0 - 26, ["question,", "filters"]))
d.add(poly([(400, R1 - 23), (400, R0 + 64)], "flow"))
d.add(L(412, 380, ["last 6", "turns"], "start"))
d.add(link(p1, llm1, "biflow"))
d.add(L(250, 335, ["rewrite prompt ⇄", "standalone query"], "end"))
d.add(link(p1, p2, "flow"))
d.add(L(520, 132, "query", "end"))
d.add(link(p1, p3, "flow"))
d.add(L(520, 330, "query", "end"))
d.add(poly([(700, R0 - 23), (700, 164)], "flow"))
d.add(L(712, 186, ["nearest chunks", "(cosine, top 30)"], "start"))
d.add(poly([(700, R0 + 23), (700, 296)], "flow"))
d.add(L(712, 274, "chunk text", "start"))
d.add(link(p2, p4, "flow"))
d.add(L(880, 132, ["vector", "hits"], "start"))
d.add(link(p3, p4, "flow"))
d.add(L(880, 330, ["lexical", "hits"], "start"))
d.add(poly([(1064, R0), (1236, R0)], "flow"))
d.add(L(1150, R0 - 26, ["top-k chunks", "(cross-encoder)"]))
d.add(poly([(1300, 83), (1300, R0 - 64)], "flow"))
d.add(L(1312, 126, ["filename, dept / type,", "summary per source"], "start"))
d.add(poly([(1300, R0 + 64), (1300, R1 - 64)], "flow"))
d.add(L(1312, 350, ["numbered context", "passages [n]"], "start"))
d.add(poly([(1364, R1), (1485, R1)], "biflow"))
d.add(L(1424, R1 - 34, ["prompt ⇄", "tokens"]))
d.add(poly([(1300, R1 + 64), (1300, R2 - 25)], "flow"))
d.add(L(1312, 572, ["sources + streamed", "answer tokens"], "start"))
d.add(poly([(1236, R1), (518, R1)], "flow"))
d.add(L(880, R1 - 18, "question + answer + sources (new turn)"))

d.save("4.1.3c_dfd_level2_answer")
