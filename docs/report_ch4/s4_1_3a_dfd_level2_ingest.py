import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rkit import *   # noqa

W, H = 1480, 720
d = Doc(W, H, top=50)
FS = 14
L = lambda x, y, t, a="middle": lines(x, y, t, FS, anchor=a, lh=17, halo=True)
SIB = dict(fill="#F3F3F3", stroke="#8A8A8A")

staff = Rct(120, 130, 210, 76, ["KMRL Staff", "(Officer)"], 14)
inbox = Rct(120, 360, 210, 70, ["Inbox Watch", "Folder"], 14)
p1 = Circ(420, 240, 64, "2.1", ["Validate &", "Stage File"], 13)
p2 = Circ(740, 240, 64, "2.2", ["Hash &", "De-duplicate"], 13)
p3 = Circ(740, 520, 64, "2.3", ["Catalogue", "CAD Drawing"], 13)
p4 = Circ(1060, 240, 64, "2.4", ["Convert to", "Markdown"], 13)
p5 = Circ(1060, 520, 64, "2.5", ["OCR Scanned", "Pages"], 13)
p30 = Circ(1360, 380, 64, "3.0", ["Index &", "Embed"], 13, **SIB)
d1 = Store(420, 520, 236, 44, "D1", "Document Store (SQLite)", 13)
d.add(staff, inbox, p1, p2, p3, p4, p5, p30, d1)

d.add(link(staff, p1, "biflow"))
d.add(L(250, 128, ["uploaded file ⇄", "doc_id, status: processing"], "start"))
d.add(link(inbox, p1, "flow"))
d.add(L(300, 324, "new file", "start"))

d.add(poly([(484, 240), (676, 240)], "flow"))
d.add(L(580, 206, ["staged file", "(supported extension)"]))
d.add(link(p2, d1, "biflow"))
d.add(L(584, 392, ["known doc_id? ⇄", "pending record"], "start"))
d.add(poly([(740, 304), (740, 456)], "flow"))
d.add(L(752, 380, ["DWG / DXF", "drawing"], "start"))
d.add(poly([(676, 520), (538, 520)], "flow"))
d.add(L(607, 486, ["CAD record", "(title block, layers)"]))
d.add(poly([(804, 240), (996, 240)], "flow"))
d.add(L(900, 206, ["new document", "(PDF, DOCX, XLSX, image)"]))
d.add(poly([(1050, 304), (1050, 456)], "flow"))
d.add(L(1038, 380, ["pages without", "a text layer"], "end"))
d.add(poly([(1070, 456), (1070, 304)], "flow"))
d.add(L(1082, 380, ["recognised", "text"], "start"))
d.add(link(p4, p30, "flow"))
d.add(L(1230, 275, ["normalised", "Markdown"], "start"))
d.add(poly([(740, 584), (740, 660), (1360, 660), (1360, 444)], "flow"))
d.add(hop(1060, 660, 9))
d.add(L(1200, 646, "indexable title-block text"))

d.save("4.1.3a_dfd_level2_ingest")
