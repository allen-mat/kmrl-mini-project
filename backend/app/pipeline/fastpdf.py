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


def ocr(path: Path, langs: str) -> str:
    """OCR every page, several at once (Tesseract is single-threaded)."""
    import pymupdf as fitz
    import pytesseract
    from PIL import Image

    t0 = time.perf_counter()
    with fitz.open(str(path)) as doc:
        images = [doc[i].get_pixmap(dpi=200).tobytes("png")
                  for i in range(len(doc))]
    n = len(images)
    done = 0

    def page(i: int) -> str:
        nonlocal done
        text = pytesseract.image_to_string(Image.open(io.BytesIO(images[i])),
                                           lang=langs)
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
