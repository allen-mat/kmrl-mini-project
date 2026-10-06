"""Structure-aware chunking for the RAG index.

A chunk is the unit everything downstream sees: the embedder turns it into
one vector, BM25 scores it as one "document", the reranker reads it whole and
/ask quotes it to the LLM. So a chunk should be one coherent piece of a
document that still makes sense on its own. The rules, in priority order:

1. Never cut through a word, sentence, table row or code block. Paragraphs,
   whole tables and fenced code are the atomic blocks; an oversized block is
   split at sentence (prose), row (table) or line (code) boundaries, and only
   a single sentence longer than the limit falls back to word boundaries.
2. Every chunk knows which section it came from. A chunk that continues a
   section mid-way gets the heading path ("Chapter 3 > 3.2 Scope") on its
   first line — otherwise "the contractor shall..." on page 4 has no idea it
   belongs to "Penalty Clauses".
3. Oversized tables repeat their header row in every piece, so a row is never
   orphaned from its column names.
4. Consecutive chunks of the same section share a sentence-aligned overlap,
   so a fact straddling the boundary is retrievable from either side.
5. Small sections are packed together rather than left as heading-only
   fragments, and a tiny trailing chunk is folded into its neighbour.

Sizes are in characters. At the default 1200, a chunk plus the document
identity line stays inside bge-small's 512-token window even for code-heavy
text (~2.5 chars/token); the old character-window chunker let chunks grow to
2x size, and the embedder silently truncated their tails.
"""
import re
from dataclasses import dataclass
from typing import Callable

# ATX headings need a space after the hashes: "#include <stdio.h>" in a lab
# manual is code, not a heading (the old chunker split on it).
_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")
_TABLE_ROW = re.compile(r"^\s*\|")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{3,}")
# Sentence end: . ! ? (optionally closing quote/bracket) then whitespace and
# something that can start a sentence.
_SENT_SPLIT = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][\"')\]]))"
                         r"\s+(?=[\"'(\[]?[A-Z0-9])")


@dataclass
class _Unit:
    text: str
    path: tuple[str, ...]      # heading path of the section it belongs to
    kind: str = "prose"        # heading | prose | table | code

    @property
    def heading(self) -> bool:
        return self.kind == "heading"


def _sentences(text: str) -> list[str]:
    return [s for s in _SENT_SPLIT.split(text) if s and s.strip()]


def _split_words(text: str, size: int) -> list[str]:
    """Last resort for a single run-on 'sentence': cut at spaces."""
    out, buf = [], ""
    for w in text.split():
        if buf and len(buf) + 1 + len(w) > size:
            out.append(buf)
            buf = w
        else:
            buf = f"{buf} {w}" if buf else w
        while len(buf) > size:            # one token longer than size
            out.append(buf[:size])
            buf = buf[size:]
    if buf:
        out.append(buf)
    return out


def _pack(pieces: list[str], size: int, sep: str,
          prefix: str = "") -> list[str]:
    """Greedily join pieces (each <= size) into groups <= size."""
    out, buf = [], ""
    for p in pieces:
        if buf and len(buf) + len(sep) + len(p) > size:
            out.append(buf)
            buf = prefix + p if prefix else p
        else:
            buf = f"{buf}{sep}{p}" if buf else (prefix + p if prefix else p)
    if buf:
        out.append(buf)
    return out


def _split_block(block: str, kind: str, size: int) -> list[str]:
    """Break one oversized block at its natural boundaries."""
    if kind == "table":
        lines = block.splitlines()
        head = ""
        if len(lines) > 2 and _TABLE_SEP.match(lines[1]):
            head = lines[0] + "\n" + lines[1] + "\n"
            lines = lines[2:]
        room = max(size - len(head), size // 2)
        rows = [r for line in lines for r in
                ([line] if len(line) <= room else _split_words(line, room))]
        return _pack(rows, size, "\n", prefix=head)
    if kind == "code":
        lines = [ln for line in block.splitlines() for ln in
                 ([line] if len(line) <= size else _split_words(line, size))]
        return _pack(lines, size, "\n")
    sents = [p for s in _sentences(block) for p in
             ([s] if len(s) <= size else _split_words(s, size))]
    return _pack(sents, size, " ")


def _blocks(text: str):
    """Yield (kind, text, heading_level, heading_title) for each block.

    kind is heading | prose | table | code. Blocks end at blank lines, at a
    switch between table and non-table lines, and at code fences.
    """
    buf: list[str] = []
    kind = "prose"
    in_fence = False

    def flush():
        nonlocal buf
        body = "\n".join(buf).strip()
        buf = []
        return body

    for line in text.splitlines():
        if in_fence:
            buf.append(line)
            if _FENCE.match(line):
                in_fence = False
                yield "code", flush(), 0, ""
            continue
        if _FENCE.match(line):
            if buf:
                yield kind, flush(), 0, ""
            in_fence, kind = True, "code"
            buf.append(line)
            continue
        m = _HEADING.match(line)
        if m:
            if buf:
                yield kind, flush(), 0, ""
            yield "heading", line.strip(), len(m.group(1)), m.group(2)
            kind = "prose"
            continue
        if not line.strip():
            if buf:
                yield kind, flush(), 0, ""
            kind = "prose"
            continue
        line_kind = "table" if _TABLE_ROW.match(line) else "prose"
        if buf and line_kind != kind:
            yield kind, flush(), 0, ""
        kind = line_kind
        buf.append(line)
    if buf:
        body = flush()
        if body:
            yield ("code" if in_fence else kind), body, 0, ""


def _units(text: str, size: int) -> list[_Unit]:
    units: list[_Unit] = []
    stack: list[tuple[int, str]] = []          # (level, title)
    for kind, body, level, title in _blocks(text):
        if not body:
            continue
        if kind == "heading":
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            units.append(_Unit(body, tuple(t for _, t in stack), "heading"))
            continue
        path = tuple(t for _, t in stack)
        pieces = [body] if len(body) <= size else _split_block(body, kind, size)
        units += [_Unit(p, path, kind) for p in pieces]
    return units


def _tail_overlap(unit: _Unit, overlap: int) -> str:
    """The last whole sentence(s) of a prose unit, at most `overlap` chars."""
    if not overlap or unit.kind != "prose":
        return ""
    tail = ""
    for s in reversed(_sentences(unit.text)):
        cand = f"{s} {tail}".strip()
        if len(cand) > overlap:
            break
        tail = cand
    return tail


def _render(group: list[_Unit]) -> str:
    body = "\n\n".join(u.text for u in group)
    first = group[0]
    # A chunk that opens on its own heading already says where it is; only
    # the parents are missing. A continuation chunk needs the whole path.
    path = first.path[:-1] if first.heading else first.path
    if path:
        return f"(Section: {' > '.join(path)})\n{body}"
    return body


def _pack_units(units: list[_Unit], size: int,
                overlap: int) -> list[list[_Unit]]:
    """Greedily pack units into chunk-sized groups."""
    groups: list[list[_Unit]] = []
    buf: list[_Unit] = []
    length = 0
    for i, u in enumerate(units):
        only_headings = all(b.heading for b in buf)
        # a heading must land in the same chunk as its first block, never
        # dangle at the end of the previous one
        need = len(u.text)
        if u.heading and i + 1 < len(units):
            need += 2 + len(units[i + 1].text)
        if buf and not only_headings and length + 2 + need > size:
            groups.append(buf)
            prev = buf[-1]
            buf, length = [], 0
            # carry context forward only within the same section
            if not u.heading and prev.path == u.path:
                tail = _tail_overlap(prev, overlap)
                if tail and len(tail) + 2 + len(u.text) <= size:
                    buf, length = [_Unit(tail, u.path)], len(tail)
        buf.append(u)
        length += len(u.text) + (2 if length else 0)
    if buf:
        groups.append(buf)

    # fold a tiny last chunk (a stray signature line, a lone heading) back
    # into the previous one when it fits
    if len(groups) > 1:
        tail_len = sum(len(u.text) for u in groups[-1])
        prev_len = sum(len(u.text) + 2 for u in groups[-2])
        if tail_len < size // 6 and prev_len + tail_len <= size + size // 4:
            last = groups.pop()
            groups[-1] += last

    return groups


def _fit(group: list[_Unit], size: int, overlap: int,
         fits: Callable[[str], bool]) -> list[str]:
    """Render a group; if the model's window can't hold it (dense code runs
    ~2 chars/token, so a character budget alone can't promise this), split
    it again at a smaller size — same boundaries, same section path."""
    text = _render(group)
    if fits(text) or size < 200:
        return [text]
    smaller = int(size * 0.75)
    units = [_Unit(p, u.path, u.kind) for u in group for p in
             ([u.text] if u.heading or len(u.text) <= smaller
              else _split_block(u.text, u.kind, smaller))]
    return [c for g in _pack_units(units, smaller, overlap)
            for c in _fit(g, smaller, overlap, fits)]


def chunk_markdown(text: str, size: int = 1200, overlap: int = 150,
                   fits: Callable[[str], bool] | None = None) -> list[str]:
    """Split a Markdown document into retrieval chunks (see module doc).

    `fits`, when given, is the embedder's real limit (token count of the
    chunk as it will be embedded); any chunk failing it is re-split.
    """
    groups = _pack_units(_units(text, size), size, overlap)
    if fits is None:
        chunks = [_render(g) for g in groups]
    else:
        chunks = [c for g in groups for c in _fit(g, size, overlap, fits)]
    return [c for c in chunks if c.strip()]
