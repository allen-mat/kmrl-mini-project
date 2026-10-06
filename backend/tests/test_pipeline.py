"""Unit tests for the non-LLM parts of the pipeline.

Run from backend/:  .venv/bin/python -m pytest tests/ -q
No Ollama required — LLM-dependent paths are not exercised here.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.pipeline import convert, organize  # noqa: E402
from app.pipeline.embed import _chunk  # noqa: E402


# ---------- chunking ----------

def test_chunk_empty():
    assert _chunk("") == []


def test_chunk_short_text_single_chunk():
    text = "# Title\n\nA short document."
    chunks = _chunk(text)
    assert len(chunks) == 1
    assert "short document" in chunks[0]


def test_chunk_splits_on_headings():
    text = "# A\n\n" + "a " * 400 + "\n\n# B\n\n" + "b " * 400
    chunks = _chunk(text, size=600)
    # section B's heading should start a chunk, not be buried mid-chunk
    assert any(c.lstrip().startswith("# B") for c in chunks)


def test_chunk_respects_size_bound():
    text = "\n\n".join(f"Paragraph {i}. " + "x " * 100 for i in range(30))
    chunks = _chunk(text, size=1000, overlap=100)
    assert all(len(c) <= 1000 for c in chunks)


def test_chunk_never_starts_mid_word():
    text = "\n\n".join(f"Sentence {i} about rails. Another one here {i}."
                       for i in range(80))
    for c in _chunk(text, size=300, overlap=60)[1:]:
        assert c[0].isupper(), c[:40]


def test_chunk_continuation_carries_section_path():
    text = "# Contract\n\n## Penalties\n\n" + " ".join(
        f"Clause {i} applies to the contractor." for i in range(60))
    chunks = _chunk(text, size=400)
    assert len(chunks) > 1
    assert chunks[0].startswith("# Contract")
    assert all(c.startswith("(Section: Contract > Penalties)\n")
               for c in chunks[1:])


def test_chunk_hash_include_is_not_a_heading():
    text = "# Lab 1\n\n#include <stdio.h>\nint main() { return 0; }"
    chunks = _chunk(text)
    assert len(chunks) == 1 and "#include" in chunks[0]


def test_chunk_large_table_repeats_header():
    rows = "\n".join(f"| TS-{i:03} | Track {i % 4} | OK |" for i in range(80))
    text = "| Ref | Location | Status |\n|---|---|---|\n" + rows
    chunks = _chunk(text, size=500)
    assert len(chunks) > 1
    assert all("| Ref | Location | Status |" in c for c in chunks)
    joined = "\n".join(chunks)
    assert all(f"TS-{i:03}" in joined for i in range(80))


def test_chunk_covers_all_content():
    paras = [f"UNIQUE_MARKER_{i}" for i in range(20)]
    text = "\n\n".join(paras)
    joined = " ".join(_chunk(text, size=80))
    for marker in paras:
        assert marker in joined


# ---------- format routing ----------

def test_cad_extensions_detected():
    for name in ["plan.dwg", "layout.DXF", "model.step", "x.iges"]:
        assert convert.is_cad(Path(name))


def test_office_formats_not_cad():
    for name in ["report.pdf", "log.docx", "sheet.xlsx", "scan.png"]:
        assert not convert.is_cad(Path(name))


def test_convert_refuses_cad():
    with pytest.raises(ValueError, match="CAD"):
        convert.to_markdown(Path("drawing.dwg"))


def test_convert_rejects_unknown_extension():
    with pytest.raises(ValueError, match="Unsupported"):
        convert.to_markdown(Path("data.xyz123"))


# ---------- organizer naming ----------

CLS = {"department": "Engineering", "doc_type": "Report",
       "date": "2026-03-15", "subject": "Track Section 4 Inspection!"}


def test_proposed_name_convention():
    name = organize.proposed_name(CLS, Path("messy name (2).pdf"))
    assert name == "2026-03-15_Engineering_Report_track-section-4-inspection.pdf"


def test_proposed_name_lowercases_extension():
    name = organize.proposed_name(CLS, Path("SCAN.PDF"))
    assert name.endswith(".pdf")


def test_proposed_folder_structure():
    folder = organize.proposed_folder(CLS)
    assert folder.parts[-3:] == ("Engineering", "Report", "2026")


def test_missing_fields_fall_back_safely():
    name = organize.proposed_name({}, Path("mystery.pdf"))
    assert "Administration" in name and "Report" in name
    assert name.endswith(".pdf")


def test_slug_strips_special_chars():
    cls = dict(CLS, subject="Fire & Safety @ Aluva [URGENT]")
    name = organize.proposed_name(cls, Path("x.pdf"))
    assert "&" not in name and "@" not in name and "[" not in name


# ---------- duplicate detection ----------

def test_duplicate_pairs_finds_identical_vectors():
    from app.pipeline.embed import _duplicate_pairs
    vecs = {
        "a": [1.0, 0.0, 0.0],
        "b": [1.0, 0.001, 0.0],   # near-identical to a
        "c": [0.0, 1.0, 0.0],     # orthogonal
    }
    pairs = _duplicate_pairs(vecs, threshold=0.95)
    assert len(pairs) == 1
    assert {pairs[0]["a"], pairs[0]["b"]} == {"a", "b"}
    assert pairs[0]["score"] > 0.99


def test_duplicate_pairs_sorted_and_thresholded():
    from app.pipeline.embed import _duplicate_pairs
    vecs = {
        "x": [1.0, 0.0],
        "y": [1.0, 0.1],
        "z": [1.0, 0.35],
    }
    pairs = _duplicate_pairs(vecs, threshold=0.9)
    scores = [p["score"] for p in pairs]
    assert scores == sorted(scores, reverse=True)
    assert all(s >= 0.9 for s in scores)


def test_duplicate_pairs_empty_and_single():
    from app.pipeline.embed import _duplicate_pairs
    assert _duplicate_pairs({}, 0.9) == []
    assert _duplicate_pairs({"only": [1.0, 0.0]}, 0.9) == []


def test_qwen3_gets_the_prompt_level_no_think_switch(monkeypatch):
    """Qwen3 ignores the API's think flag and reads /no_think in the prompt.

    Granite honours `think: false` instead, so both mechanisms ship; this
    pins the prompt-level one, which is invisible in the request payload.
    """
    from app.config import settings as st
    from app.pipeline import llm

    monkeypatch.setattr(st, "llm_model", "qwen3:4b")
    monkeypatch.setattr(st, "llm_think", False)
    out = llm._apply_no_think([{"role": "system", "content": "sys"},
                               {"role": "user", "content": "classify this"}])
    assert out[-1]["content"].endswith("/no_think")
    assert out[0]["content"] == "sys"       # system turn untouched


def test_no_think_switch_is_not_applied_to_other_families(monkeypatch):
    from app.config import settings as st
    from app.pipeline import llm

    monkeypatch.setattr(st, "llm_model", "granite4.2:3b")
    monkeypatch.setattr(st, "llm_think", False)
    msgs = [{"role": "user", "content": "classify this"}]
    assert llm._apply_no_think(msgs)[-1]["content"] == "classify this"


def test_thinking_on_leaves_the_prompt_alone(monkeypatch):
    from app.config import settings as st
    from app.pipeline import llm

    monkeypatch.setattr(st, "llm_model", "qwen3:4b")
    monkeypatch.setattr(st, "llm_think", True)
    msgs = [{"role": "user", "content": "classify this"}]
    assert llm._apply_no_think(msgs) is msgs
