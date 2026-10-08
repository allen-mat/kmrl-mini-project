import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rkit import *   # noqa

W, H = 1580, 1975
d = Doc(W, H)
O, B, BR, M, MR = 190, 640, 920, 1210, 1460
F = lambda pts: d.add(poly(pts, "flow"))

# ---- swimlanes ----------------------------------------------------------
for x, w, name in ((0, 380, "Officer"),
                   (380, 680, "Backend (FastAPI pipeline)"),
                   (1060, 520, "LLM Worker (Ollama / MLX)")):
    d.add(f'<rect x="{x + 1}" y="1" width="{w - 2}" height="{H - 2}" '
          f'fill="none" stroke="#8A97A4" stroke-width="1.6"/>')
    d.add(f'<rect x="{x + 1}" y="1" width="{w - 2}" height="44" '
          f'fill="#EEF2F6" stroke="#8A97A4" stroke-width="1.6"/>')
    d.add(text(x + w / 2, 29, name, 16, weight="bold", fill="#34495E"))

# ---- officer: login + upload -------------------------------------------
d.add(start(O, 90))
F([(O, 103), (O, 133)])
d.add(action(O, 160, "Log in"))
F([(O, 185), (O, 215)])
d.add(decision(O, 255, ["valid", "credentials?"]))
F([(O - 95, 255), (40, 255), (40, 160), (78, 160)])
d.add(guard(58, 278, "[no]"))
F([(O, 293), (O, 323)])
d.add(guard(O + 30, 312, "[yes]", "start"))
d.add(action(O, 350, "Select files & upload"))
F([(O + 110, 350), (B - 112, 350)])

# ---- backend: validate, dedupe -----------------------------------------
d.add(action(B, 350, "Validate file type"))
F([(B, 375), (B, 400)])
d.add(decision(B, 440, ["supported", "type?"]))
F([(B + 95, 440), (BR - 90, 440)])
d.add(guard(B + 120, 430, "[no]"))
d.add(action(BR, 440, "Reject (HTTP 422)", 180, 44))
F([(BR, 462), (BR, 491)])
d.add(flow_final(BR, 504))
F([(B, 478), (B, 513)])
d.add(guard(B + 12, 500, "[yes]", "start"))
d.add(action(B, 540, "doc_id = sha1(file bytes)", 240))
F([(B, 565), (B, 591)])
d.add(decision(B, 630, ["already", "processed?"]))
F([(B + 95, 630), (BR - 90, 630)])
d.add(guard(B + 122, 620, "[yes]"))
d.add(action(BR, 630, "Return stored record", 180, 44))
F([(BR, 652), (BR, 681)])
d.add(flow_final(BR, 694))
F([(B, 668), (B, 698)])
d.add(guard(B + 12, 688, "[no]", "start"))
d.add(action(B, 725, ["Save pending record,", "reply “processing”"], 260, 54))

# ---- fork --------------------------------------------------------------
F([(B, 752), (B, 795)])
d.add(bar(B - 90, B + 90, 800))
F([(B - 60, 804), (B - 60, 830), (O, 830), (O, 877)])
d.add(action(O, 905, ["Watch progress on the", "Upload screen (poll 2 s)"],
             240, 56))
F([(B, 804), (B, 841)])

# ---- backend: CAD or convert ------------------------------------------
d.add(decision(B, 880, ["CAD drawing?", "(DWG / DXF)"]))
F([(B + 95, 880), (BR - 100, 880)])
d.add(guard(B + 122, 870, "[yes]"))
d.add(action(BR, 880, ["Catalogue title", "block & layers"], 200, 56))
F([(BR, 908), (BR, 952)])
d.add(action(BR, 980, ["Index metadata", "(no LLM)"], 200, 56))
d.add(poly([(BR, 1008), (BR, 1600), (B, 1600), (B, 1633)], "flow"))
F([(B, 918), (B, 952)])
d.add(guard(B + 12, 940, "[no]", "start"))
d.add(action(B, 980, ["Convert to Markdown", "(OCR if no text layer)"],
             240, 56))
F([(B, 1008), (B, 1052)])
d.add(action(B, 1080, ["Chunk + embed —", "document is searchable"],
             240, 56))
F([(B + 120, 1080), (M - 112, 1080)])
d.add(hop(BR, 1080, 9, "v"))

# ---- LLM worker --------------------------------------------------------
d.add(action(M, 1080, ["Classify department,", "type, date, subject"],
             220, 56))
F([(M, 1108), (M, 1137)])
d.add(decision(M, 1175, ["valid", "labels?"]))
F([(M + 95, 1175), (MR - 86, 1175)])
d.add(guard(M + 120, 1165, "[no]"))
d.add(action(MR, 1175, ["Retry once, else", "confidence = 0"], 172, 56))
F([(MR, 1203), (MR, 1275), (M + 112, 1275)])
F([(M, 1213), (M, 1250)])
d.add(guard(M + 12, 1236, "[yes]", "start"))
d.add(action(M, 1275, ["Save labels to", "store & index"]))
F([(M, 1300), (M, 1332)])
d.add(decision(M, 1370, ["confidence", "< 0.70?"]))
F([(M + 95, 1370), (MR - 86, 1370)])
d.add(guard(M + 122, 1360, "[yes]"))
d.add(action(MR, 1370, ["Add to review", "queue"], 172, 50))
F([(MR, 1395), (MR, 1465), (M + 112, 1465)])
F([(M, 1408), (M, 1437)])
d.add(guard(M + 12, 1425, "[no]", "start"))
d.add(action(M, 1465, ["Summarise & extract", "entities (phase 2)"],
             220, 56))
F([(M, 1493), (M, 1660), (B + 112, 1660)])

# ---- ready + join ------------------------------------------------------
d.add(action(B, 1660, "Mark document ready"))
F([(B, 1685), (B, 1720), (O + 50, 1720), (O + 50, 1756)])
F([(O, 933), (O, 1756)])
d.add(bar(O - 90, O + 90, 1760))
F([(O, 1764), (O, 1807)])
d.add(action(O, 1835, ["Review labels, summary", "& deadlines"], 230, 56))
F([(O, 1863), (O, 1908)])
d.add(final(O, 1925))

d.save("4.3_activity_diagram")
