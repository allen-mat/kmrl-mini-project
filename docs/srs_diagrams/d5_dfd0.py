import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import *   # noqa

W, H = 1180, 360
d = Doc(W, H, "Fig. 4.5  Data Flow Diagram — Level 0 (Context Diagram)")

CY = 200
sysp = Circ(590, CY, 110, "0", ["KMRL Document", "Intelligence System"], 16)
staff = Rct(140, CY, 230, 76, ["KMRL Staff", "(Viewer / Officer / Admin)"], 14.5)
llm = Rct(1040, CY, 230, 76, ["Local LLM Runtime", "(Ollama / MLX)"], 14.5)
d.add(sysp, staff, llm)

FS = 14
UP, DN = CY - 38, CY + 38
# staff  ->  system
d.add(poly([(255, UP), (482, UP)], "flow"))
d.add(lines(368, UP - 38, ["credentials, uploaded document,",
                           "search query / question,",
                           "label correction, organise request"], FS, lh=17))
# system -> staff
d.add(poly([(482, DN), (255, DN)], "flow"))
d.add(lines(368, DN + 40, ["ranked results, grounded answer",
                           "+ citations, summaries, insights,",
                           "audit log"], FS, lh=17))
# system -> llm
d.add(poly([(698, UP), (925, UP)], "flow"))
d.add(lines(811, UP - 38, ["classification / summary /",
                           "grounded-answer prompts"], FS, lh=17))
# llm -> system
d.add(poly([(925, DN), (698, DN)], "flow"))
d.add(lines(811, DN + 40, ["labels, summaries, entities,",
                           "generated answer tokens"], FS, lh=17))

d.save("d5_dfd0")
