import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import *      # noqa
from seqkit import *      # noqa
import seqkit

W, H = 1440, 1170
d = Doc(W, H, "Fig. 4.4  Sequence Diagram — Ask the Archive "
              "(Retrieval-Augmented Q & A)")

TOP, HH, HW = 78, 56, 190
VW, UI, ASK, CH, RT, IX, LLM = 85, 250, 465, 680, 890, 1090, 1310
END = 1104

d.add(Actor(VW, TOP + 24, "Viewer"))
for x, lab in ((UI, [":WebUI", "(Ask screen, SSE)"]),
               (ASK, [":AskService", "(FastAPI /ask/stream)"]),
               (CH, [":ChatStore", "(SQLite)"]),
               (RT, [":Retriever", "(hybrid + rerank)"]),
               (IX, [":VectorIndex", "(ChromaDB + BM25)"]),
               (LLM, [":LocalLLM", "(Ollama / MLX)"])):
    d.add(head(x, TOP, HW, HH, lab))
for x in (VW, UI, ASK, CH, RT, IX, LLM):
    d.add(lifeline(x, TOP + HH if x != VW else TOP + 84, END))

for x, a, b in ((UI, 182, 1084), (ASK, 224, 1044), (CH, 350, 382),
                (CH, 974, 1006), (RT, 494, 712), (IX, 530, 562),
                (IX, 608, 640), (LLM, 414, 446), (LLM, 782, 942)):
    d.add(act(x, a, b))

d.add(frag(400, 302, 1380, 462, "opt",
           [(320, "[ the conversation already has earlier turns ]")]))
d.add(frag(30, 802, 1380, 942, "loop",
           [(820, "[ for every token the model emits ]")]))

M = [
    (VW, UI, 182, "type question, press Ask", False),
    (UI, ASK, 224, ["POST /ask/stream",
                    "{question, convId, filters}"], False),
    (ASK, CH, 350, "history(convId, n = 6)", False),
    (CH, ASK, 382, "last N turns", True),
    (ASK, LLM, 414, "chat(rewrite as standalone question)", False),
    (LLM, ASK, 446, "standalone query", True),
    (ASK, RT, 494, "retrieve(query, k = 6, department, docType)", False),
    (RT, IX, 530, ["vector search", "(bge query prefix, top 40)"], False),
    (IX, RT, 562, "chunk ids + cosine scores", True),
    (RT, IX, 608, ["BM25 lexical search", "over the whole corpus"], False),
    (IX, RT, 640, "chunk ids + BM25 scores", True),
    (RT, ASK, 712, "top-k chunks + citations", True),
    (ASK, LLM, 782, "chat_stream(grounded prompt)", False),
    (LLM, ASK, 850, "token delta", True),
    (ASK, UI, 886, "SSE  data: {“delta”: …}", False),
    (UI, VW, 918, "append to answer pane", False),
    (ASK, CH, 974, ["append(question, answer,", "citations)"], False),
    (CH, ASK, 1006, "ok", True),
    (ASK, UI, 1044, ["SSE  event: done", "{citations, docIds}"], True),
    (UI, VW, 1084, ["show numbered citations —",
                    "a click opens the document"], True),
]
for a, b, y, lab, ret in M:
    d.add(msg(a, b, y, lab, ret))

d.add(selfmsg(ASK, 256, ["require_role('viewer');",
                         "resolve conversation thread"]))
d.add(selfmsg(RT, 664, ["union → blended score → best 24,",
                        "cross-encoder rerank (bge-reranker-base)"]))
d.add(selfmsg(ASK, 734, ["build grounded prompt: numbered",
                         "context blocks + chat history"]))

d.add(text(30, 1140, "Note:  every returned sentence carries a numbered "
           "citation to a chunk; if retrieval returns nothing the service "
           "answers “not found in the archive” rather than "
           "generating an ungrounded reply.", 12.5, anchor="start",
           fill="#444", italic=True))

d.save("d4_seq_ask")
