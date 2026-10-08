import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rkit import *        # noqa
from seqkit import *      # noqa

W, H = 1440, 1450
d = Doc(W, H)

TOP, HH, HW = 20, 56, 186
OFF, UI, API, CNV, ST, WK, LLM = 80, 245, 460, 670, 880, 1095, 1320
END = 1430

d.add(Actor(OFF, TOP + 24, "Officer"))
for x, lab in ((UI, [":WebUI", "(Upload screen)"]),
               (API, [":UploadService", "(FastAPI /upload)"]),
               (CNV, [":Converter", "(Docling + OCR)"]),
               (ST, [":Store & Index", "(SQLite + ChromaDB)"]),
               (WK, [":LLMWorker", "(priority queue)"]),
               (LLM, [":LocalLLM", "(Ollama / MLX)"])):
    d.add(head(x, TOP, HW, HH, lab))
for x in (OFF, UI, API, CNV, ST, WK, LLM):
    d.add(lifeline(x, TOP + HH if x != OFF else TOP + 84, END))

for x, a, b in ((UI, 136, 1400), (API, 182, 372), (API, 486, 880),
                (API, 1290, 1336), (CNV, 486, 520), (CNV, 636, 718),
                (ST, 280, 314), (ST, 550, 576), (ST, 750, 834),
                (WK, 880, 1238), (ST, 1006, 1040), (ST, 1206, 1238),
                (LLM, 914, 970), (LLM, 1116, 1170)):
    d.add(act(x, a, b))

d.add(frag(390, 410, 980, 850, "alt",
           [(428, "[ file is .dwg / .dxf ]"),
            (606, "[ otherwise ]")]))
d.add(frag(185, 1262, 540, 1356, "loop",
           [(1280, "[ every 2 s until ready ]")]))

M = [
    (OFF, UI, 136, "select file, click Upload", False),
    (UI, API, 182, ["POST /upload", "(multipart + Bearer token)"], False),
    (API, ST, 280, "save_pending(docId, filename)", False),
    (ST, API, 314, "ok", True),
    (API, UI, 372, "{docId, status: “processing”}", True),
    (API, CNV, 486, "cad.catalogue(path)", False),
    (CNV, API, 520, "title block + indexable text", True),
    (API, ST, 550, "index + save_cad()", False),
    (ST, API, 576, "", True),
    (API, CNV, 636, "to_markdown(path)", False),
    (CNV, API, 718, "normalised Markdown", True),
    (API, ST, 750, "index_document(docId, markdown)", False),
    (ST, API, 834, "n chunks — now searchable", True),
    (API, WK, 880, "submit(phase 1: classify)", False),
    (WK, LLM, 914, "chat(classification prompt)", False),
    (LLM, WK, 970, ["{department, docType, date,", "subject, confidence}"], True),
    (WK, ST, 1006, "set_classification + re-tag chunks", False),
    (ST, WK, 1040, "ok", True),
    (WK, LLM, 1116, "chat(summary + entity prompt)", False),
    (LLM, WK, 1170, ["summary, key points,", "refs, deadlines"], True),
    (WK, ST, 1206, "update_enrichment(summary, entities)", False),
    (ST, WK, 1238, "status: ready", True),
    (UI, API, 1300, "GET /documents/{docId}", False),
    (API, UI, 1336, "status, stage, labels", True),
    (UI, OFF, 1400, ["show labels, summary,", "deadlines + ‘Ready’"], True),
]
for a, b, y, lab, ret in M:
    d.add(msg(a, b, y, lab, ret))

d.add(selfmsg(API, 214, ["require_role('officer'); check type;",
                         "docId := sha1(file bytes)"]))
d.add(selfmsg(API, 384, "BackgroundTask: process_file(path)", h=20))
d.add(selfmsg(CNV, 660, "OCR pages with no text layer", h=24))
d.add(selfmsg(ST, 774, ["chunk (1200 / 150)", "+ embed (bge-small)"],
              side="left", h=30))
d.add(selfmsg(WK, 1058, "queue phase 2 (summary)", h=24))

d.save("4.4a_sequence_upload")
