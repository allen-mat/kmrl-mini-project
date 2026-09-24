import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import *      # noqa
from seqkit import *      # noqa
import seqkit

W, H = 1440, 1125
d = Doc(W, H, "Fig. 4.3  Sequence Diagram — Document Upload and Ingestion")

TOP, HH, HW = 78, 56, 190
OFF, UI, API, CNV, CS, LLM, ST = 85, 250, 465, 680, 890, 1090, 1310
END = 1060

d.add(Actor(OFF, TOP + 24, "Officer"))
for x, lab in ((UI, [":WebUI", "(React + Vite)"]),
               (API, [":IngestionService", "(FastAPI  /upload)"]),
               (CNV, [":Converter", "(Docling + Tesseract)"]),
               (CS, [":Classifier &", "Summariser"]),
               (LLM, [":LocalLLM", "(Ollama / MLX)"]),
               (ST, [":Store & Index", "(SQLite + ChromaDB)"])):
    d.add(head(x, TOP, HW, HH, lab))
for x in (OFF, UI, API, CNV, CS, LLM, ST):
    d.add(lifeline(x, TOP + HH if x != OFF else TOP + 84, END))

# activations
for x, a, b in ((UI, 182, 1042), (API, 222, 1004), (CNV, 348, 390),
                (CNV, 450, 528), (CS, 566, 670), (CS, 700, 804),
                (LLM, 598, 638), (LLM, 732, 772), (ST, 834, 906),
                (ST, 936, 966)):
    d.add(act(x, a, b))

d.add(frag(400, 300, 780, 534, "alt",
           [(318, "[ file extension is .dwg / .dxf ]"),
            (422, "[ PDF / DOCX / XLSX / scanned image ]")]))

M = [
    (OFF, UI, 182, "select file, click Upload", False),
    (UI, API, 222, ["POST /upload", "(multipart + Bearer token)"], False),
    (API, CNV, 348, "cad.catalogue(path)", False),
    (CNV, API, 380, "title block + preview path", True),
    (API, CNV, 450, "to_markdown(path)", False),
    (CNV, API, 518, "normalised Markdown", True),
    (API, CS, 566, "classify(markdown)", False),
    (CS, LLM, 598, "chat(classification prompt)", False),
    (LLM, CS, 638, ["{department, docType, date,", "subject, confidence}"], True),
    (CS, API, 670, "Labels + confidence", True),
    (API, CS, 700, "summarize_and_extract(markdown)", False),
    (CS, LLM, 732, "chat(summary + entity prompt)", False),
    (LLM, CS, 772, ["summary, key points,", "refs / dates / deadlines"], True),
    (CS, API, 804, "Summary, EntitySet", True),
    (API, ST, 834, "index_document(docId, markdown, metadata)", False),
    (ST, API, 906, "n chunks indexed", True),
    (API, ST, 936, "save_document(docId, labels, summary, entities)", False),
    (ST, API, 966, "ok", True),
    (API, UI, 1004, ["200 OK", "{docId, labels, summary, chunks}"], True),
    (UI, OFF, 1042, ["render result card", "+ ‘Ready’ badge"], True),
]
for a, b, y, lab, ret in M:
    d.add(msg(a, b, y, lab, ret))

d.add(selfmsg(API, 254, ["require_role('officer');",
                         "docId := sha1(file bytes)"]))
d.add(selfmsg(CNV, 472, "OCR (Tesseract) if the page has no text layer"))
d.add(selfmsg(ST, 858, ["chunk + embed",
                        "(bge-small → ChromaDB)"], side="left"))

d.add(text(30, 1096, "Note:  the inbox watcher invokes the same "
           "process_file() for any document dropped into data/inbox/, "
           "entering the flow at message 3.", 12.5, anchor="start",
           fill="#444", italic=True))

d.save("d3_seq_upload")
