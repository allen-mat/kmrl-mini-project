import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rkit import *   # noqa

W, H = 1780, 1150
d = Doc(W, H)

user = Entity(250, 170, "USER")
conv = Entity(850, 170, "CONVERSATION", 210)
msg = Entity(1450, 170, "MESSAGE")
audit = Entity(250, 690, "AUDIT_LOG")
doc = Entity(850, 620, "DOCUMENT")
dup = Entity(1460, 620, "DUPLICATE_REVIEW", 230)
chunk = Entity(850, 1040, "CHUNK", weak=True)

owns = Rel(550, 170, "owns")
contains = Rel(1150, 170, "contains", 86)
performs = Rel(250, 430, "performs", 86)
cites = Rel(1150, 400, "cites")
compares = Rel(1150, 620, "compares", 88)
split = Rel(850, 845, ["is split", "into"], 82, 44, ident=True, size=13)

ents = [user, conv, msg, audit, doc, dup, chunk]
rels = [owns, contains, performs, cites, compares, split]


def attrs(ent, items):
    for it in items:
        x, y, name = it[:3]
        kw = it[3] if len(it) > 3 else {}
        a = Attr(x, y, name, **kw)
        d.add(link(a, ent, "assoc", g1=0, g2=0))
        d.add(a)


attrs(user, [(105, 60, "username", {"key": True}), (265, 50, "pw_hash"),
             (410, 70, "salt"), (100, 285, "role")])
attrs(conv, [(700, 60, "id", {"key": True}), (850, 45, "title"),
             (1010, 65, "created_at"), (1000, 285, "updated_at")])
attrs(msg, [(1320, 55, "id", {"key": True}), (1460, 45, "role"),
            (1610, 70, "content"), (1640, 260, "ts")])
attrs(audit, [(85, 590, "id", {"key": True}), (85, 790, "ts"),
              (250, 820, "action"), (420, 790, "detail")])
attrs(doc, [(640, 470, "doc_id", {"key": True}), (770, 460, "summary"),
            (585, 545, "filename"), (570, 620, "kind"),
            (590, 700, "department"), (650, 775, "doc_type"),
            (1055, 705, "date"), (1085, 800, "confidence"),
            (1000, 885, "status")])
attrs(dup, [(1460, 500, "pair_key", {"key": True}),
            (1660, 560, "decision"), (1660, 690, "reviewed_at"),
            (1460, 740, "kept_doc_id")])
attrs(chunk, [(640, 1000, "chunk_id", {"key": True, "partial": True}),
              (680, 1095, "text"), (1030, 1095, "embedding (384-d)"),
              (1060, 1005, "metadata")])

for a, b in ((user, owns), (owns, conv), (conv, contains), (contains, msg),
             (user, performs), (performs, audit), (msg, cites), (cites, doc),
             (doc, compares), (compares, dup)):
    d.add(link(a, b, "assoc", g1=0, g2=0))
# total participation of the weak entity: double line
d.add(link(doc, split, "assoc", g1=0, g2=0))
for dx in (-3, 3):
    d.add(f'<line x1="{850 + dx}" y1="889" x2="{850 + dx}" y2="1012" '
          f'stroke="{LINE}" stroke-width="1.4"/>')

d.add(*ents, *rels)

C = lambda x, y, s: d.add(text(x, y, s, 15, weight="bold", fill="#B9762A",
                               halo=True))
C(362, 160, "1"); C(733, 160, "N")
C(970, 160, "1"); C(1340, 160, "N")
C(265, 222, "1"); C(265, 650, "N")
C(1390, 215, "M"); C(950, 580, "N")
C(960, 610, "2"); C(1330, 610, "N")
C(865, 670, "1"); C(865, 1000, "N")

d.save("4.2_er_diagram")
