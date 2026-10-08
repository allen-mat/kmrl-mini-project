"""Scanned-PDF reading: scanner text layers vs our OCR, Malayalam, originals."""
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.pipeline import fastpdf  # noqa: E402


def test_text_quality_separates_scanner_garbage_from_text():
    garbage = "~~ emJ61IO macw1.atJm8 KakkaQ!i~kon tlu~eday 0Jii!uly;.20J?~ \\)1f,,c"
    clean = "This agreement made at Kakkanad on this day 01-July-2025 for Rs. 200"
    assert fastpdf.text_quality(garbage) < 0.5 < 0.9 < fastpdf.text_quality(clean)
    assert fastpdf.text_quality("കൊച്ചി മെട്രോ റെയിൽ ലിമിറ്റഡ്") > 0.9


def test_malayalam_chillus_are_normalised():
    assert fastpdf.normalise_malayalam("റെയില്‍") == "റെയിൽ"


def test_keyword_search_tokenises_malayalam():
    from app.pipeline.rank import _tokens

    assert _tokens("ഓണം മെട്രോ KMRL circular") == ["ഓണം", "മെട്രോ", "kmrl",
                                                   "circular"]


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="needs tesseract")
def test_scanned_page_with_garbled_layer_is_re_ocrd(tmp_path):
    import io

    import pymupdf as fitz
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("L", (1240, 600), 255)
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 44) \
        if Path("/System/Library/Fonts/Helvetica.ttc").exists() else None
    d.text((60, 80), "Service charges are payable monthly in advance.",
           font=font, fill=0)
    d.text((60, 180), "Details are given in Annexure 1.", font=font, fill=0)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    doc = fitz.open()
    page = doc.new_page(width=620, height=300)
    page.insert_image(page.rect, stream=buf.getvalue())
    # the "scanner's" invisible text layer, garbled
    page.insert_text((20, 40), "Serv1ce ch~rg3s ar# p@y?ble m0nth!y ~~ \\)1f,,c",
                     render_mode=3)
    pdf = tmp_path / "scan.pdf"
    doc.save(pdf)
    md = fastpdf.read_scanned(pdf, "eng")
    assert "Annexure 1" in md and "ch~rg3s" not in md


def test_born_digital_pdf_is_not_treated_as_a_scan(tmp_path):
    import pymupdf as fitz

    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "A normal digital circular.")
    pdf = tmp_path / "digital.pdf"
    doc.save(pdf)
    assert fastpdf.read_scanned(pdf, "eng") is None


def test_originals_are_kept_and_found(monkeypatch, tmp_path):
    from app import originals
    from app.config import settings

    monkeypatch.setattr(settings, "chroma_dir", str(tmp_path / "chroma"))
    f = tmp_path / "Agreement.PDF"
    f.write_bytes(b"%PDF original")
    originals.keep(f, "abc123")
    found = originals.find("abc123")
    assert found and found.read_bytes() == b"%PDF original"
    assert originals.find("missing") is None
