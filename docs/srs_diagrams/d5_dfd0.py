import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import *   # noqa

W, H = 1180, 790
d = Doc(W, H, "Fig. 4.5  Data Flow Diagram — Level 0 (Context Diagram)")

sysp = Circ(590, 400, 110, "0", ["KMRL Document", "Intelligence System"], 16)
staff = Rct(140, 400, 230, 76, ["KMRL Staff", "(Viewer / Officer / Admin)"], 14.5)
inbox = Rct(590, 132, 230, 76, ["Inbox & Archive", "Folders"], 14.5)
llm = Rct(1040, 400, 230, 76, ["Local LLM Runtime", "(Ollama / MLX)"], 14.5)
outf = Rct(590, 668, 230, 76, ["Organized Archive", "Folder"], 14.5)
d.add(sysp, staff, inbox, llm, outf)

FS = 14
# staff  ->  system
d.add(poly([(255, 362), (482, 362)], "flow"))
d.add(lines(368, 324, ["credentials, uploaded document,",
                       "search query / question,",
                       "label correction, organise request"], FS, lh=17))
# system -> staff
d.add(poly([(482, 438), (255, 438)], "flow"))
d.add(lines(368, 478, ["ranked results, grounded answer",
                       "+ citations, summaries, insights,",
                       "audit log"], FS, lh=17))
# inbox -> system
d.add(poly([(590, 170), (590, 288)], "flow"))
d.add(lines(606, 229, ["raw documents (PDF, DOCX,",
                       "XLSX, scans, DWG)"], FS, anchor="start", lh=17))
# system -> organized folder
d.add(poly([(590, 512), (590, 630)], "flow"))
d.add(lines(606, 571, ["renamed + sorted copies,",
                       "organise plan"], FS, anchor="start", lh=17))
# system -> llm
d.add(poly([(698, 362), (925, 362)], "flow"))
d.add(lines(811, 324, ["classification / summary /",
                       "grounded-answer prompts"], FS, lh=17))
# llm -> system
d.add(poly([(925, 438), (698, 438)], "flow"))
d.add(lines(811, 478, ["labels, summaries, entities,",
                       "generated answer tokens"], FS, lh=17))

d.add(text(W / 2, 745, "All processing is local — no document or prompt "
           "leaves the machine; the only external service is the on-device "
           "model runtime.", 12.5, fill="#555", italic=True))
d.save("d5_dfd0")
