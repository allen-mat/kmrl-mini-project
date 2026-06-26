"""Catalogue CAD / engineering drawings — DO NOT convert to Markdown.

Engineering drawings carry meaning in geometry that a lossy text conversion
would mangle, and a subtly-wrong metro engineering doc is a real hazard. So we
treat a CAD file as a catalogued asset: extract whatever safe metadata/text we
can (title block, annotations, layer names), index that for retrieval, and
leave the original file byte-for-byte untouched.
"""
from pathlib import Path


def catalogue(path: Path) -> dict:
    """Return indexable metadata for a CAD file without transforming it.

    Currently extracts:
      - filesystem metadata (always available)
      - text entities / layers from DXF via `ezdxf` (if installed & DXF)

    DWG (proprietary) generally needs an external converter (e.g. ODA File
    Converter) to DXF first; that's a later enhancement. For now DWG is
    catalogued by filename + filesystem metadata only.
    """
    path = Path(path)
    meta: dict = {
        "filename": path.name,
        "format": path.suffix.lower().lstrip("."),
        "size_bytes": path.stat().st_size if path.exists() else None,
        "asset_type": "cad_drawing",
        "converted": False,  # explicit: we never convert these
        "text_entities": [],
        "layers": [],
    }

    if path.suffix.lower() == ".dxf":
        meta.update(_extract_dxf(path))

    # The text we hand to the indexer: filename + any extracted annotations.
    meta["indexable_text"] = "\n".join(
        [path.stem.replace("_", " ").replace("-", " ")] + meta["text_entities"]
    )
    return meta


def _extract_dxf(path: Path) -> dict:
    """Pull TEXT/MTEXT entities and layer names from a DXF, if ezdxf is present."""
    try:
        import ezdxf
    except ImportError:
        return {"note": "install `ezdxf` to extract DXF text/layers"}

    try:
        doc = ezdxf.readfile(str(path))
    except Exception as e:  # corrupt / unsupported
        return {"note": f"could not read DXF: {e}"}

    msp = doc.modelspace()
    texts = [
        e.dxf.text for e in msp.query("TEXT")
    ] + [
        e.text for e in msp.query("MTEXT")
    ]
    layers = [layer.dxf.name for layer in doc.layers]
    return {"text_entities": texts, "layers": layers}
