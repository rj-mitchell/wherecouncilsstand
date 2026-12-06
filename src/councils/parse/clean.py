"""Debris in a document's text, and extracts cut at a word.

A PDF's text, as pdfminer reads it, can carry what a font drew and has no letter for: control characters
("HYPER\\u0002LOCAL NET ZERO INNOVATION PROGRAMME", from Bolsover's minutes) and ``(cid:N)``, pdfminer's name for a
glyph it can't map to a character. Both were quoted on the site as they were (the audit of December 2026, WCS-03).
``clean`` takes them out: where a document is read (``sources/documents.py``), so new loads are stored without them,
and where minutes text and titles are made ready to search or show (``scrub.py``), so text stored before is served
without them too.

``clip`` cuts an extract of the minutes at a word, never inside one, and marks with "…" the end where words were
left out (the extract for a named vote began "apman, Clarkson"; WCS-03).
"""

from __future__ import annotations

import re

# every control character but a tab and a new line; a carriage return, a vertical tab or a form feed (pdfminer's
# break between pages) stands for a break between lines, and is one
_BREAK = re.compile(r"\r\n?|[\x0b\x0c\x1c-\x1e\x85  ]")
_CONTROL = re.compile(r"[\x00-\x08\x0e-\x1f\x7f-\x9f]")
# a run of glyphs pdfminer could not name, with the spaces either side of it
_CID = re.compile(r"[ \t]*(?:\(cid:\d+\)[ \t]*)+")
ELLIPSIS = "…"


def clean(text: str) -> str:
    """``text`` without control characters (a tab and a new line aside) or ``(cid:N)`` glyphs. A run of glyphs
    between two words leaves a space between them ("bin(cid:3)collections" was most likely a space); anywhere else,
    at the start or end of a line, it leaves nothing."""
    if not text:
        return text
    text = _BREAK.sub("\n", text)
    text = _CONTROL.sub("", text)
    if "(cid:" not in text:
        return text

    def glyphs(m: re.Match[str]) -> str:
        before = text[m.start() - 1] if m.start() else "\n"
        after = text[m.end()] if m.end() < len(text) else "\n"
        return " " if not before.isspace() and not after.isspace() else ""

    return _CID.sub(glyphs, text)


def clip(text: str, start: int, end: int, limit: int | None = None) -> str:
    """``text[start:end]`` (at most ``limit`` characters), moved in to the nearest whole words, with "…" at each end
    where the extract does not reach the end of ``text``. Moved in, never out: a caller's bounds may be where
    another extract ends."""
    start, end = max(0, start), min(len(text), end)
    if limit is not None:
        end = min(end, start + limit)
    if start > 0 and not text[start - 1].isspace() and start < end and not text[start].isspace():
        space = re.search(r"\s", text[start:end])
        start = start + space.start() if space else end
    if end < len(text) and end > start and not text[end - 1].isspace() and not text[end].isspace():
        space = max(text.rfind(" ", start, end), text.rfind("\n", start, end), text.rfind("\t", start, end))
        end = space if space > start else start
    piece = text[start:end].strip()
    if not piece:
        return ""
    return (ELLIPSIS if start > 0 else "") + piece + (ELLIPSIS if end < len(text) else "")
