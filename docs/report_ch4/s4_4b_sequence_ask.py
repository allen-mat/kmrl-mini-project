import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rkit import *        # noqa
from seqkit import *      # noqa

W, H = 1440, 1170
d = Doc(W, H, top=52)

TOP, HH, HW = 78, 56, 190
VW, UI, ASK, CH, RT, IX, LLM = 85, 250, 465, 680, 890, 1090, 1310
END = 1140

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

for x, a, b in ((UI, 182, 1120), (ASK, 224, 1080), (CH, 350, 382),
                (CH, 1010, 1042), (RT, 494, 712), (IX, 530, 562),
                (IX, 608, 640), (LLM, 414, 446), (LLM, 828, 930)):
    d.add(act(x, a, b))

d.add(frag(400, 302, 1380, 462, "opt",
           [(320, "[ the conversation already has earlier turns ]")]))
d.add(frag(30, 842, 1380, 950, "loop",
           [(860, "[ for every token the model emits ]")]))

M = [
    (VW, UI, 182, "type question, press Ask", False),
    (UI, ASK, 224, ["POST /ask/stream",
                    "{question, conversationId, filters}"], False),
    (ASK, CH, 350, "get_messages(convId)", False),
    (CH, ASK, 382, "earlier turns", True),
    (ASK, LLM, 414, "chat(condense into a standalone question)", False),
    (LLM, ASK, 446, "standalone query", True),
    (ASK, RT, 494, "retrieve(query, k = 6, department, docType)", False),
    (RT, IX, 530, ["vector search", "(bge query prefix, top 30)"], False),
    (IX, RT, 562, "chunk ids + cosine scores", True),
    (RT, IX, 608, ["BM25 lexical search", "over the whole corpus"], False),
    (IX, RT, 640, "chunk ids + BM25 scores", True),
    (RT, ASK, 712, "top-k chunks", True),
    (ASK, UI, 790, "SSE {type: “sources”, sources}", False),
    (ASK, LLM, 828, "chat_stream(grounded prompt)", False),
    (LLM, ASK, 890, "token delta", True),
    (ASK, UI, 912, "SSE {type: “token”, text}", False),
    (UI, VW, 934, "append to answer", False),
    (ASK, CH, 1010, ["add_message(user, assistant,", "sources)"], False),
    (CH, ASK, 1042, "ok", True),
    (ASK, UI, 1080, "SSE {type: “done”}", True),
    (UI, VW, 1120, ["numbered [n] citations —",
                    "a click opens the document"], True),
]
for a, b, y, lab, ret in M:
    d.add(msg(a, b, y, lab, ret))

d.add(selfmsg(ASK, 256, ["require_role('viewer');",
                         "resolve conversation thread"]))
d.add(selfmsg(RT, 664, ["union → blended score → best 16,",
                        "cross-encoder rerank (bge-reranker-base)"]))
d.add(selfmsg(ASK, 734, ["build numbered context",
                         "blocks + source list"], h=22))

d.save("4.4b_sequence_ask")
