import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rkit import *   # noqa

W, H = 1560, 830
d = Doc(W, H)

off = Obj(200, 30, 290, "officer : User", [
    'username = "officer"', 'role = "officer"'])
aud = Obj(200, 250, 330, "a42 : AuditEntry", [
    'username = "officer"', 'action = "upload"',
    'detail = "safety_circular_psd.txt"', 'ts = 2026-05-12T10:14'])
circ = Obj(640, 30, 340, "psd : Document", [
    'doc_id = "3f9a1c…"', 'filename = "safety_circular_psd.txt"',
    'kind = "document"', 'department = "Safety"', 'doc_type = "Circular"',
    'date = 2026-05-12', 'subject = "weekly PSD inspection"',
    'confidence = 0.93', 'status = "ready"'])
c0 = Obj(640, 400, 340, "c0 : Chunk", [
    'id = "3f9a1c…::0"', 'text = "SAFETY CIRCULAR —',
    '    KMRL/SAF/2026/017 …"', 'embedding = [0.021, −0.113, …]'])
dxf = Obj(200, 500, 330, "layout : Document", [
    'doc_id = "b72e04…"', 'filename = "aluva_psd_layout.dxf"',
    'kind = "cad"', 'department = "Engineering"', 'doc_type = "Drawing"',
    'status = "ready"'])
d0 = Obj(640, 640, 340, "d0 : Chunk", [
    'id = "b72e04…::0"', 'text = "title block: ALUVA',
    '    PSD LAYOUT, layers …"'])
vw = Obj(1300, 30, 280, "viewer : User", [
    'username = "viewer"', 'role = "viewer"'])
conv = Obj(1300, 220, 340, "t1 : Conversation", [
    'id = "c71d2e…"', 'username = "viewer"',
    'title = "PSD inspection frequency"'])
m1 = Obj(1300, 430, 340, "m1 : Message", [
    'role = "user"', 'content = "How often must PSDs',
    '    be inspected?"'])
m2 = Obj(1300, 610, 340, "m2 : Message", [
    'role = "assistant"', 'content = "Weekly, on both',
    '    platforms [1]"', 'sources = [psd]'])

objs = (off, aud, circ, c0, dxf, d0, vw, conv, m1, m2)
lk = lambda a, b, lab, ldy=-7, **k: d.add(link(a, b, "assoc", lab, lsize=12.5,
                                       ldy=ldy, **k))
lk(off, aud, "writes", ldx=40)
lk(vw, conv, "owns", ldx=34)
lk(conv, m1, "contains", ldx=46)
d.add(poly([(1470, 288), (1490, 288), (1490, 700), (1470, 700)], "assoc"))
d.add(text(1502, 500, "contains", 12.5, anchor="start", fill="#333",
           halo=True))
lk(circ, c0, "is split into", ldx=58)
lk(dxf, d0, "is split into", ldx=10, ldy=-12)
d.add(poly([(1130, 690), (900, 690), (900, 150), (810, 150)], "assoc"))
d.add(text(912, 420, "cites", 12.5, anchor="start", fill="#333", halo=True))
d.add(*objs)

d.save("4.6_object_diagram")
