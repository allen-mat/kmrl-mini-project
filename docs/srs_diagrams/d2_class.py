import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import *   # noqa

W, H = 1300, 1010
d = Doc(W, H, "Fig. 4.2  Class Diagram — KMRL Document Intelligence System")

R1, R2, R3, R4 = 62, 290, 540, 790
WB, WS = 260, 225

audit = UClass(185, R1, WB, "AuditEntry", [
    "- id : int", "- username : str", "- action : str",
    "- target : str", "- at : datetime"], ["+ record() : void"])
user = UClass(490, R1, WB, "User", [
    "- username : str", "- passwordHash : str",
    "- salt : str", "- role : {viewer|officer|admin}"], [
    "+ authenticate(pw) : bool", "+ makeToken() : str",
    "+ hasRole(min) : bool"])
conv = UClass(795, R1, WB, "Conversation", [
    "- convId : str", "- username : str",
    "- title : str", "- createdAt : datetime"], [
    "+ history(n) : Message[]", "+ append(m) : void"])
msg = UClass(1100, R1, WB, "Message", [
    "- msgId : int", "- role : {user|assistant}", "- content : str",
    "- citations : Citation[]", "- createdAt : datetime"],
    ["+ toPrompt() : str"])

cad = UClass(185, R2, WB, "CadAsset", [
    "- titleBlock : dict", "- annotations : str[]",
    "- previewPath : str", "- indexableText : str"],
    ["+ catalogue(path) : dict"])
doc = UClass(490, R2, WB, "Document", [
    "- docId : str  « sha1 »", "- filename : str",
    "- department : str", "- docType : str",
    "- date : date", "- confidence : float",
    "- summary, keyPoints, entities", "- status, language, duplicateOf"], [
    "+ save() : void", "+ updateLabels(d, t) : void",
    "+ similar(k) : Document[]"])
chunk = UClass(795, R2, WB, "Chunk", [
    "- chunkId : str", "- docId : str", "- text : str",
    "- embedding : float[384]", "- metadata : dict"],
    ["+ score(q) : float"])
dup = UClass(1100, R2, WB, "DuplicateReview", [
    "- pairKey : str", "- docA : str", "- docB : str",
    "- decision : {keep|hide}", "- reviewedAt : datetime"],
    ["+ resolve(d) : void"])

proc = UClass(310, R3, 270, "DocumentProcessor", [
    "- inboxDir : Path", "- taxonomy : Taxonomy"], [
    "+ processFile(path) : Record", "+ docId(path) : str",
    "+ isDuplicate(id) : bool"])
retr = UClass(1010, R3, 270, "Retriever", [
    "- rerankerModel : str", "- pool : int = 24"], [
    "+ retrieve(q, k, filters)", "+ bm25(q) : Hit[]",
    "+ rerank(q, hits) : Hit[]"])

conv_c = UClass(150, R4, WS, "Converter", [
    "- ocrLanguages : str"], [
    "+ toMarkdown(p) : str", "+ isCad(p) : bool", "+ ocr(page) : str"])
clsf = UClass(390, R4, WS, "Classifier", [
    "- departments : str[9]", "- docTypes : str[9]"], [
    "+ classify(md) : Labels", "+ confidence() : float"])
summ = UClass(630, R4, WS, "Summarizer", [
    "- maxChars : int"], [
    "+ summarizeAndExtract(md)", "+ keyPoints() : str[]",
    "+ deadlines() : Date[]"])
emb = UClass(870, R4, WS, "Embedder", [
    "- model : bge-small", "- chunkSize : int"], [
    "+ indexDocument(id, md)", "+ query(q, k) : Hit[]",
    "+ chunkCount() : int"])
llm = UClass(1110, R4, WS, "LLMClient", [
    "- backend : {ollama|mlx}", "- model : str",
    "- adapterPath : str"], [
    "+ chat(prompt) : str", "+ chatStream(prompt)"])

d.add(audit, user, conv, msg, cad, doc, chunk, dup, proc, retr,
      conv_c, clsf, summ, emb, llm)

# ---- relationships ------------------------------------------------------
d.add(link(user, audit, "assoc", "writes", ldy=-8))
d.add(text(345, 158, "1", 10, fill="#444"))
d.add(text(330, 158, "0..*", 10, fill="#444"))

d.add(link(user, conv, "assoc", "owns", ldy=-8))
d.add(text(635, 158, "1", 10, fill="#444"))
d.add(text(655, 158, "0..*", 10, fill="#444"))

d.add(link(conv, msg, "comp", "contains", ldy=-8))
d.add(text(940, 158, "1", 10, fill="#444"))
d.add(text(960, 158, "1..*", 10, fill="#444"))

d.add(link(cad, doc, "gen"))

d.add(link(doc, chunk, "comp", "is split into", ldy=-11))
d.add(text(630, 404, "1", 10, fill="#444", halo=True))
d.add(text(657, 404, "1..*", 10, fill="#444", halo=True))

d.add(poly([(1100, 290), (1100, 264), (530, 264), (530, 292)], "dep",
           "«flags»", lat=(815, 264), ldy=-7))

d.add(link(proc, doc, "dep", "«creates»", ldx=-46, ldy=4))

BUS = 730
for cx in (150, 390, 630, 870):
    d.add(poly([(310, 669), (310, BUS), (cx, BUS), (cx, R4 - 2)], "dep"))
d.add(text(232, BUS - 9, "«uses»", 10.5, fill="#444", halo=True))

d.add(link(retr, emb, "dep", "«uses»", ldx=30, ldy=2))
d.add(link(retr, chunk, "assoc", "reads", ldx=34, ldy=2))
d.add(text(878, 452, "0..*", 10, fill="#444", halo=True))

d.add(poly([(390, 921), (390, 958), (1110, 958), (1110, 923)], "dep"))
d.add(poly([(630, 908), (630, 958)], "depline"))
d.add(text(870, 949, "«uses»", 10.5, fill="#444", halo=True))

d.save("d2_class")
