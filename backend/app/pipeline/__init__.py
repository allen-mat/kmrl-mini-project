"""Document processing pipeline.

Flow for a normal document:
    raw file -> convert (Markdown) -> classify -> summarize -> embed (index)

CAD/engineering drawings bypass conversion and are catalogued via `cad.py`.
"""
