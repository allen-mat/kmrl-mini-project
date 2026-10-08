"""Fast PDF -> Markdown for long documents, straight from the text layer.

Docling runs layout and table-structure models on every page: excellent on a
two-page circular, but ~25s for a 95-page report on the 16 GB Air, before a
single passage is searchable. For long PDFs that already carry a text layer,
reading it with PyMuPDF takes well under a second, and font sizes recover the
heading structure the chunker relies on (section paths on chunks).

Scanned PDFs have no text layer; their pages are OCR'd in parallel, one
Tesseract process per core, instead of one page after another.
"""
import io
import os
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app import activity

log = activity.get_logger("convert")

# Below this many characters per page a PDF is treated as scanned.
SCANNED_CHARS_PER_PAGE = 80

# A page whose images cover this much of it is a scan, whatever text layer
# it carries.
SCAN_COVERAGE = 0.85
# A scanner's text layer scoring below this is re-OCR'd; the better of the
# two wins. Clean OCR of a clean scan scores 0.93-1.0; the garbled stamp-paper
# page of a real agreement scored 0.60 (Tesseract on the same page: 0.88).
LAYER_TRUST = 0.90
# OCR wins only when clearly better, so a good layer is never swapped for an
# equal OCR (the layer keeps exact characters).
OCR_MARGIN = 0.05
_EDGE = "\"'“”‘’()[]{}.,;:!?*-–—"


def text_quality(text: str) -> float:
    """Share of the text (by characters) that reads as real words or numbers.

    Scanner OCR garbage — "0Jii!uly;.20J?~", "~~", "\\)1f,,c" — fails both
    tests; ordinary English, Malayalam, amounts and dates pass.
    """
    import re

    good = total = 0
    for tok in text.split():
        core = tok.strip(_EDGE)
        weight = max(len(core), 1)
        total += weight
        if not core:
            continue
        if len(core) == 1 and core not in "aAI&":
            continue                 # stray letters: watermark/line noise
        if (re.fullmatch(r"[A-Za-z\u0D00-\u0D7F][A-Za-z\u0D00-\u0D7F\u200c\u200d'’&-]*", core)
                and not re.search(r"[a-z][A-Z]{2,}", core)):
            good += weight
        elif re.fullmatch(r"(Rs\.?|₹)?\d[\d,./:-]*(st|nd|rd|th)?", core):
            good += weight
        elif re.fullmatch(r"(?:[A-Za-z]+|\d+)(?:[-/.](?:[A-Za-z]+|\d+))+", core):
            good += weight        # 01-July-2025, KMRL-SEC-CIR-2026-077, w.e.f
    return good / total if total else 0.0


def _scan_pages(doc) -> list[bool]:
    flags = []
    for page in doc:
        area = page.rect.width * page.rect.height or 1
        covered = 0.0
        for img in page.get_images(full=True):
            try:
                covered += sum(r.width * r.height
                               for r in page.get_image_rects(img[0]))
            except Exception:
                pass
        flags.append(covered / area >= SCAN_COVERAGE)
    return flags


def read_scanned(path: Path, langs: str) -> str | None:
    """Markdown for a mostly-scanned PDF, else None (born-digital PDF).

    Each scanned page keeps its text layer when that reads cleanly; pages
    with no layer, or a garbled one, are OCR'd (in parallel) and the better
    text is kept. Pages that aren't scans keep their text layer.
    """
    import pymupdf as fitz

    t0 = time.perf_counter()
    with fitz.open(str(path)) as doc:
        scans = _scan_pages(doc)
        if sum(scans) < max(1, len(scans) / 2):
            return None
        layers = [p.get_text("text") for p in doc]
    redo = [i for i, (scan, layer) in enumerate(zip(scans, layers))
            if scan and (len(layer.strip()) < SCANNED_CHARS_PER_PAGE
                         or text_quality(layer) < LAYER_TRUST)]
    ocred = _ocr_pages(path, langs, redo) if redo else {}
    pages, replaced = [], 0
    for i, layer in enumerate(layers):
        text = layer
        if i in ocred:
            q_layer = text_quality(layer) if layer.strip() else 0.0
            if text_quality(ocred[i]) >= q_layer + OCR_MARGIN:
                text = ocred[i]
                replaced += 1
        pages.append(f"## Page {i + 1}\n\n{text.strip()}")
    log.info("Scanned PDF %s: %d pages, %d with a usable text layer, %d "
             "OCR'd (%s) in %.1fs", path.name, len(layers),
             len(layers) - len(redo), replaced, langs,
             time.perf_counter() - t0)
    return "\n\n".join(pages)


def profile(path: Path) -> tuple[int, int]:
    """(pages, characters in the text layer) — cheap, no rendering."""
    import pymupdf as fitz

    with fitz.open(str(path)) as doc:
        return len(doc), sum(len(p.get_text("text")) for p in doc)


def to_markdown(path: Path) -> str:
    """Text-layer PDF -> Markdown with headings inferred from font size."""
    import pymupdf as fitz

    t0 = time.perf_counter()
    with fitz.open(str(path)) as doc:
        pages = [p.get_text("dict", flags=fitz.TEXTFLAGS_TEXT)["blocks"]
                 for p in doc]

    # body size = the size most characters are set in
    sizes: Counter = Counter()
    for blocks in pages:
        for b in blocks:
            for line in b.get("lines", []):
                for s in line["spans"]:
                    sizes[round(s["size"], 1)] += len(s["text"].strip())
    body = sizes.most_common(1)[0][0] if sizes else 10.0
    # distinct larger sizes, biggest first -> heading levels 1..3
    bigger = sorted({sz for sz in sizes if sz >= body * 1.15}, reverse=True)
    level = {sz: min(i + 1, 3) for i, sz in enumerate(bigger)}

    out: list[str] = []
    for blocks in pages:
        for b in blocks:
            lines = []
            head_size = None
            for line in b.get("lines", []):
                text = "".join(s["text"] for s in line["spans"]).strip()
                if not text:
                    continue
                biggest = max(round(s["size"], 1) for s in line["spans"])
                lines.append(text)
                head_size = biggest if head_size is None else max(head_size,
                                                                  biggest)
            if not lines:
                continue
            para = " ".join(lines)
            if head_size in level and len(para) <= 160:
                out.append("#" * level[head_size] + " " + para)
            elif (out and not out[-1].startswith("#")
                  and not out[-1].rstrip().endswith((".", ":", ";", "!", "?"))
                  and para[:1].islower()):
                out[-1] += " " + para       # a sentence split across blocks
            else:
                out.append(para)
    md = "\n\n".join(out)
    log.info("Fast PDF reader: %s, %d pages → %s chars in %.1fs", path.name,
             len(pages), f"{len(md):,}", time.perf_counter() - t0)
    return md


_INSTALLED: set[str] | None = None


def _installed() -> set[str]:
    global _INSTALLED
    if _INSTALLED is None:
        try:
            import pytesseract

            _INSTALLED = set(pytesseract.get_languages(config=""))
        except Exception:
            _INSTALLED = {"eng"}
    return _INSTALLED


def page_langs(img, langs: str) -> str:
    """Languages to OCR one page with.

    "auto": Tesseract's script detector decides. A Malayalam page is read
    with Malayalam + English (its reference numbers and names are Latin); a
    Latin page with English alone. Running both models on every page was
    worse: stamps and watermarks on an English page came out as Malayalam
    fragments ("Memorandum of ടിക"). Explicit settings ("eng",
    "eng+mal") are used as given.
    """
    if langs != "auto":
        return langs
    if "mal" not in _installed():
        return "eng"
    try:
        import pytesseract

        osd = pytesseract.image_to_osd(
            img, config="--psm 0 -c min_characters_to_try=5")
        if "Script: Malayalam" in osd:
            return "mal+eng"
    except Exception:            # blank or tiny page: OSD has nothing to go on
        pass
    return "eng"


# Tesseract writes Malayalam chillu letters the pre-Unicode-5.1 way (a
# consonant + virama + zero-width joiner); keyboards and the documents
# people search with use the atomic letters. Normalised so a typed "ൽ"
# matches what OCR read.
_CHILLU = {"ണ\u0d4d\u200d": "ൺ", "ന\u0d4d\u200d": "ൻ", "ര\u0d4d\u200d": "ർ",
           "ല\u0d4d\u200d": "ൽ", "ള\u0d4d\u200d": "ൾ", "ക\u0d4d\u200d": "ൿ"}


def normalise_malayalam(text: str) -> str:
    for old, new in _CHILLU.items():
        text = text.replace(old, new)
    return text.replace("\u0d4d\u200c", "\u0d4d")   # stray ZWNJ after virama


def _clean_lines(text: str) -> str:
    """Drop OCR junk lines — stamp borders, watermark fragments, dotted
    rules ("e eee n eee e ee") — that otherwise sit in the passage next to
    real text and drag its search ranking down."""
    keep = []
    for line in text.splitlines():
        if len(line.split()) >= 3 and text_quality(line) < 0.4:
            continue
        keep.append(line)
    return "\n".join(keep)


def image_text(img, langs: str, clean: bool = False) -> str:
    """OCR one page image. With `clean`, a second reading of the image with
    light grey (watermarks, stamp tints) washed to white is also tried and
    the cleaner text kept — on an e-stamp agreement that turned
    "referred toa as s1* any" into "referred to as 1st party"."""
    import pytesseract

    lang = page_langs(img, langs)
    text = pytesseract.image_to_string(img, lang=lang)
    if clean:
        washed = img.convert("L").point(lambda v: 255 if v > 190 else 0)
        alt = pytesseract.image_to_string(washed, lang=lang)
        if text_quality(alt) > text_quality(text):
            text = alt
        text = _clean_lines(text)
    return normalise_malayalam(text) if "\u0d00" <= max(text or " ") else text


def _ocr_pages(path: Path, langs: str, indices: list[int]) -> dict[int, str]:
    """OCR the given pages in parallel -> {page index: text}.

    300 dpi for short documents (small text, stamps and tables read
    noticeably better), 200 for long ones to keep time in check.
    """
    import pymupdf as fitz
    from PIL import Image

    with fitz.open(str(path)) as doc:
        dpi = 300 if len(doc) <= 20 else 200
        images = {i: doc[i].get_pixmap(dpi=dpi, colorspace=fitz.csGRAY)
                  .tobytes("png") for i in indices}
    token = activity.current_doc.get()

    def one(i: int) -> tuple[int, str]:
        activity.current_doc.set(token)
        return i, image_text(Image.open(io.BytesIO(images[i])), langs,
                             clean=True)

    workers = max(1, min(len(indices), (os.cpu_count() or 4) - 2))
    with ThreadPoolExecutor(workers) as ex:
        return dict(ex.map(one, indices))


def ocr(path: Path, langs: str) -> str:
    """OCR every page, several at once (Tesseract is single-threaded)."""
    import pymupdf as fitz
    from PIL import Image

    t0 = time.perf_counter()
    with fitz.open(str(path)) as doc:
        images = [doc[i].get_pixmap(dpi=200).tobytes("png")
                  for i in range(len(doc))]
    n = len(images)
    done = 0

    def page(i: int) -> str:
        nonlocal done
        text = image_text(Image.open(io.BytesIO(images[i])), langs)
        done += 1
        if done == n or done % max(1, n // 10) == 0:
            log.info("OCR %d/%d pages", done, n)
        return f"## Page {i + 1}\n\n{text}"

    workers = max(1, min(n, (os.cpu_count() or 4) - 2))
    token = activity.current_doc.get()

    def attributed(i: int) -> str:
        # carry the document id into worker threads so their log lines are
        # attributed to the right upload
        activity.current_doc.set(token)
        return page(i)

    with ThreadPoolExecutor(workers) as ex:
        texts = list(ex.map(attributed, range(n)))
    md = "\n\n".join(texts)
    log.info("OCR finished: %d pages on %d cores in %.1fs", n, workers,
             time.perf_counter() - t0)
    return md
