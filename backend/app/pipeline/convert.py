"""Normalize heterogeneous file formats into clean Markdown.

Markdown is the common substrate: every downstream step (classify, summarize,
embed, search) operates only on Markdown, so we write conversion logic once.

CAD/engineering formats are intentionally NOT handled here — see `cad.py`.
"""
import time
from functools import lru_cache
from pathlib import Path

from app import activity

log = activity.get_logger("convert")

# Extensions we treat as CAD/engineering assets (catalogue, never convert).
CAD_EXTENSIONS = {".dwg", ".dxf", ".dgn", ".step", ".stp", ".iges", ".igs"}

# Extensions Docling/MarkItDown handle well.
TEXT_DOC_EXTENSIONS = {
    ".pdf", ".docx", ".doc", ".pptx", ".xlsx", ".csv",
    ".html", ".htm", ".md", ".txt", ".eml", ".msg",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".bmp"}

# Read as-is; no converter adds anything to these.
PLAIN_TEXT_EXTENSIONS = {".md", ".txt"}


def is_cad(path: Path) -> bool:
    return path.suffix.lower() in CAD_EXTENSIONS


def to_markdown(path: Path) -> str:
    """Convert a supported file to Markdown text.

    Strategy:
      - CAD            -> raise (caller should route to cad.catalogue)
      - PDF/Office/etc -> Docling (rich), MarkItDown as fallback
      - images         -> OCR (Tesseract, English)
    """
    path = Path(path)
    ext = path.suffix.lower()

    if is_cad(path):
        raise ValueError(
            f"{path.name} is a CAD/engineering file — route to cad.catalogue(), "
            "do not convert to Markdown."
        )

    if ext in IMAGE_EXTENSIONS:
        log.info("%s is an image — running OCR (%s)", path.name,
                 _ocr_langs())
        return _ocr_image(path)

    if ext in PLAIN_TEXT_EXTENSIONS:
        # Plain UTF-8 text is already Markdown-shaped: reading it directly
        # skips the converter stack. Other encodings (legacy Windows-1252
        # exports) go through MarkItDown, which detects the charset.
        try:
            text = path.read_text(encoding="utf-8")
            log.info("Read %s as plain text (%s chars)", path.name,
                     f"{len(text):,}")
            return text
        except UnicodeDecodeError:
            pass

    if ext == ".pdf":
        scanned = _scanned_pdf(path)
        if scanned is not None:
            return scanned
        fast = _long_pdf(path)
        if fast is not None:
            return fast

    if ext in TEXT_DOC_EXTENSIONS:
        return _convert_document(path)

    raise ValueError(f"Unsupported format: {ext}")


def _scanned_pdf(path: Path) -> str | None:
    """PDFs made of page scans, with or without the scanner's own text
    layer, read page by page with the better of that layer and our OCR.

    A scanner's OCR layer used to be trusted as if it were real text: on a
    stamp-paper agreement page 1 came out as "KakkaQ!i~kon tlu~eday
    0Jii!uly;.20J?~" while Tesseract reads "Kakkanad on this day
    01-July-2025". Returns None for born-digital PDFs.
    """
    from app.pipeline import fastpdf

    try:
        md = fastpdf.read_scanned(path, _ocr_langs())
    except Exception as e:
        log.warning("Scan check failed for %s (%s) — reading normally",
                    path.name, e)
        return None
    return md if md and md.strip() else None


def _long_pdf(path: Path) -> str | None:
    """Long PDFs skip Docling: text-layer ones are read directly, scanned
    ones are OCR'd in parallel. Short PDFs return None and keep Docling's
    richer layout and table handling, which costs them about a second."""
    from app.config import settings
    from app.pipeline import fastpdf

    try:
        pages, chars = fastpdf.profile(path)
    except Exception as e:
        log.warning("Could not open %s with PyMuPDF (%s)", path.name, e)
        return None
    if pages < settings.fast_pdf_min_pages:
        return None
    if chars / max(pages, 1) < fastpdf.SCANNED_CHARS_PER_PAGE:
        log.info("%s: %d pages with no usable text layer — parallel OCR (%s)",
                 path.name, pages, _ocr_langs())
        return fastpdf.ocr(path, _ocr_langs())
    md = fastpdf.to_markdown(path)
    return md if md.strip() else None


@lru_cache(maxsize=1)
def _docling():
    """One DocumentConverter for the process lifetime. Constructing it loads
    the layout/table-detection models (tens of seconds) — paying that on
    every upload was the single biggest ingestion cost."""
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.accelerator_options import AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions

    from app.config import settings

    t0 = time.perf_counter()
    # Same device policy as the embedder (config.model_device). Measured on
    # the Air, 4 PDFs: GPU 9.1 s / 2.1 GB, CPU 6.9 s / 1.2 GB — the layout
    # models are small enough that the GPU's setup costs more than it saves.
    opts = PdfPipelineOptions(accelerator_options=AcceleratorOptions(
        device=settings.model_device or "auto"))
    conv = DocumentConverter(format_options={
        InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
    try:
        # The PDF pipeline (layout + table models) is built lazily on the
        # first convert; build it now so that cost lands on startup warm-up.
        conv.initialize_pipeline(InputFormat.PDF)
    except Exception as e:
        log.debug("Docling PDF pipeline pre-load skipped: %s", e)
    log.info("Docling converter loaded in %.1fs", time.perf_counter() - t0)
    return conv


def _ocr_langs() -> str:
    """Tesseract languages; "auto" (default) picks per page — see
    fastpdf.page_langs."""
    from app.config import settings
    return settings.ocr_languages


def _convert_document(path: Path) -> str:
    """Use Docling first; fall back to MarkItDown; then PyMuPDF for PDFs."""
    t0 = time.perf_counter()
    try:
        result = _docling().convert(str(path))
        md = result.document.export_to_markdown()
        if md.strip():
            pages = len(getattr(result.document, "pages", {}) or {})
            log.info("Docling converted %s%s → %s chars in %.1fs", path.name,
                     f" ({pages} page{'s' if pages != 1 else ''})"
                     if pages else "", f"{len(md):,}",
                     time.perf_counter() - t0)
            return md
        log.info("Docling found no text in %s — trying fallbacks", path.name)
    except Exception as e:
        log.warning("Docling could not read %s (%s) — trying MarkItDown",
                    path.name, e)

    try:
        from markitdown import MarkItDown

        md = MarkItDown().convert(str(path)).text_content
        if md.strip():
            log.info("MarkItDown converted %s → %s chars", path.name,
                     f"{len(md):,}")
            return md
    except Exception as e:
        log.warning("MarkItDown could not read %s (%s)", path.name, e)

    # Last resort for PDFs: raw text via PyMuPDF (may be empty for scans).
    if path.suffix.lower() == ".pdf":
        text = _pdf_text(path)
        if not text.strip():
            # Scanned PDF with no text layer -> OCR each page.
            log.info("%s has no text layer — OCR (%s)", path.name,
                     _ocr_langs())
            from app.pipeline import fastpdf
            return fastpdf.ocr(path, _ocr_langs())
        log.info("PyMuPDF extracted %s chars from %s", f"{len(text):,}",
                 path.name)
        return text

    raise RuntimeError(f"All converters failed for {path.name}")


def _pdf_text(path: Path) -> str:
    import fitz  # PyMuPDF

    doc = fitz.open(str(path))
    return "\n\n".join(page.get_text() for page in doc)


def _ocr_image(path: Path) -> str:
    import pytesseract
    from PIL import Image

    from app.pipeline import fastpdf

    t0 = time.perf_counter()
    text = fastpdf.image_text(Image.open(str(path)), _ocr_langs())
    log.info("OCR recovered %s chars in %.1fs", f"{len(text.strip()):,}",
             time.perf_counter() - t0)
    return text
