import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rkit import *   # noqa

W, H = 1240, 800
d = Doc(W, H)
FS = 14.5
L = lambda x, y, t, a="middle": lines(x, y, t, FS, anchor=a, lh=18, halo=True)

CX, CY = 620, 400
d.add(Circ(CX, CY, 125, "0", ["Docket — KMRL Document",
                               "Intelligence System"], 16))
d.add(Rct(CX, 70, 280, 72, ["Inbox Watch Folder", "(data/inbox)"], 15))
d.add(Rct(150, CY, 240, 84, ["KMRL Staff", "(Viewer / Officer)"], 15))
d.add(Rct(1090, CY, 240, 84, ["Local LLM Runtime", "(Ollama / MLX)"], 15))
d.add(Rct(CX, 735, 280, 72, ["Administrator"], 15))

# inbox -> system
d.add(poly([(CX, 106), (CX, 275)], "flow"))
d.add(L(CX + 14, 190, ["new files dropped in", "(PDF, DOCX, XLSX, scans, DWG)"], "start"))

UP, DN = CY - 40, CY + 40
d.add(poly([(270, UP), (505, UP)], "flow"))
d.add(L(388, UP - 46, ["credentials, uploaded documents,",
                       "search query / question,",
                       "label corrections, organise request"]))
d.add(poly([(505, DN), (270, DN)], "flow"))
d.add(L(388, DN + 46, ["ranked results, cited answers,",
                       "summaries, deadlines, insights,",
                       "organised archive, RTI draft"]))

d.add(poly([(735, UP), (970, UP)], "flow"))
d.add(L(852, UP - 36, ["classification, summary,", "answer prompts"]))
d.add(poly([(970, DN), (735, DN)], "flow"))
d.add(L(852, DN + 36, ["labels + confidence, summaries,", "entities, answer tokens"]))

# admin <-> system
d.add(poly([(CX - 45, 699), (CX - 45, 516)], "flow"))
d.add(L(CX - 59, 610, ["user accounts", "+ roles"], "end"))
d.add(poly([(CX + 45, 516), (CX + 45, 699)], "flow"))
d.add(L(CX + 59, 610, ["audit log,", "system status"], "start"))

d.save("4.1.1_dfd_level0_context")
