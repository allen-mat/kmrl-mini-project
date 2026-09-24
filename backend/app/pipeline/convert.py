"""Normalize heterogeneous file formats into clean Markdown.

Markdown is the common substrate: every downstream step (classify, summarize,
embed, search) operates only on Markdown, so we write conversion logic once.

CAD/engineering formats are intentionally NOT handled here — see `cad.py`.
"""
from functools import lru_cache
from pathlib import Path

# Extensions we treat as CAD/engineering assets (catalogue, never convert).
CAD_EXTENSIONS = {".dwg", ".dxf", ".dgn", ".step", ".stp", ".iges", ".igs"}

# Extensions Docling/MarkItDown handle well.
TEXT_DOC_EXTENSIONS = {
    ".pdf", ".docx", ".doc", ".pptx", ".xlsx", ".csv",
    ".html", ".htm", ".md", ".txt", ".eml", ".msg",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".bmp"}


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
        return _ocr_image(path)

    if ext in TEXT_DOC_EXTENSIONS:
        return _convert_document(path)

    raise ValueError(f"Unsupported format: {ext}")


@lru_cache(maxsize=1)
def _docling():
    """One DocumentConverter for the process lifetime. Constructing it loads
    the layout/table-detection models (tens of seconds) — paying that on
    every upload was the single biggest ingestion cost."""
    from docling.document_converter import DocumentConverter

    return DocumentConverter()


def _convert_document(path: Path) -> str:
    """Use Docling first; fall back to MarkItDown; then PyMuPDF for PDFs."""
    try:
        result = _docling().convert(str(path))
        md = result.document.export_to_markdown()
        if md.strip():
            return md
    except Exception:
        pass  # fall through to alternatives

    try:
        from markitdown import MarkItDown

        return MarkItDown().convert(str(path)).text_content
    except Exception:
        pass

    # Last resort for PDFs: raw text via PyMuPDF (may be empty for scans).
    if path.suffix.lower() == ".pdf":
        text = _pdf_text(path)
        if not text.strip():
            # Scanned PDF with no text layer -> OCR each page.
            return _ocr_pdf(path)
        return text

    raise RuntimeError(f"All converters failed for {path.name}")


def _pdf_text(path: Path) -> str:
    import fitz  # PyMuPDF

    doc = fitz.open(str(path))
    return "\n\n".join(page.get_text() for page in doc)


def _ocr_pdf(path: Path) -> str:
    import fitz
    import pytesseract
    from PIL import Image
    import io

    doc = fitz.open(str(path))
    pages_md = []
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        from app.config import settings
        text = pytesseract.image_to_string(img, lang=settings.ocr_languages)
        pages_md.append(f"## Page {i + 1}\n\n{text}")
    return "\n\n".join(pages_md)


def _ocr_image(path: Path) -> str:
    import pytesseract
    from PIL import Image

    from app.config import settings
    return pytesseract.image_to_string(Image.open(str(path)),
                                       lang=settings.ocr_languages)
