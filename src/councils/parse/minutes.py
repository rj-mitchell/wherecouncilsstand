"""Minutes HTML (mostly saved from Word) to plain text, keeping paragraphs and list items as lines."""

from __future__ import annotations

import html
import re

from lxml import etree
from lxml import html as lhtml

_BLOCK = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "br", "table", "ol", "ul", "blockquote"}
_SPACE = re.compile(r"[ \t    ​]+")


def to_text(fragment: str | None) -> str:
    """The text of an HTML fragment, one paragraph per line. Table cells in a row are joined with " | "."""
    if not fragment or not fragment.strip():
        return ""
    raw = html.unescape(fragment) if "&lt;" in fragment else fragment
    try:
        root = lhtml.fragment_fromstring(raw, create_parent="div")
    except (etree.ParserError, ValueError):
        return _tidy(re.sub(r"<[^>]+>", " ", raw))
    for bad in root.xpath("//script|//style|//comment()"):
        bad.drop_tree()
    parts: list[str] = []

    def walk(el: etree._Element) -> None:
        tag = el.tag if isinstance(el.tag, str) else ""
        tag = tag.lower().split("}")[-1]
        if tag in _BLOCK:
            parts.append("\n")
        if tag == "td" or tag == "th":
            parts.append(" | ")
        if el.text:
            parts.append(el.text)
        for child in el:
            walk(child)
            if child.tail:
                parts.append(child.tail)
        if tag in _BLOCK:
            parts.append("\n")

    walk(root)
    return _tidy("".join(parts))


def tables(fragment: str | None) -> list[list[list[str]]]:
    """Every table in an HTML fragment, as rows of cell texts. Empty cells are kept as "", so a mark's column is
    known. A cell over several columns (``colspan``) takes each of them, so that the cells below line up with it:
    a side's heading is repeated over its columns ("For | For | Against": Coventry, the research plan's K10), and any
    other cell is followed by empty ones."""
    from councils.parse.votes import is_side_heading

    if not fragment or "<t" not in fragment.lower() and "&lt;t" not in fragment.lower():
        return []
    raw = html.unescape(fragment) if "&lt;" in fragment else fragment
    try:
        root = lhtml.fragment_fromstring(raw, create_parent="div")
    except (etree.ParserError, ValueError):
        return []
    out = []
    for table in root.iter("table"):
        rows = []
        for tr in table.iter("tr"):
            cells = []
            for td in tr:
                if not isinstance(td.tag, str) or td.tag.lower() not in ("td", "th"):
                    continue
                text = _SPACE.sub(" ", td.text_content()).strip()
                span = td.get("colspan") or "1"
                span = min(int(span), 20) if span.strip().isdigit() and int(span) > 1 else 1
                cells += [text] + [text if is_side_heading(text) else ""] * (span - 1)
            if any(cells):
                rows.append(cells)
        if rows:
            out.append(rows)
    return out


def _tidy(text: str) -> str:
    lines = []
    for line in text.split("\n"):
        line = _SPACE.sub(" ", line).strip(" |")
        line = line.strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def vote_tables(fragment: str | None) -> list[list[list[str]]]:
    """The tables that could be named votes (``votes.is_vote_table``): a heading row with both a "For" and an
    "Against" cell, or a column of members' votes written as words beside their names. A table with no heading
    straight after one, its rows as wide and marked in the same columns, is the same table split by a page break
    (Barnet), and is read as part of it."""
    from councils.parse.votes import continues, is_vote_table

    keep: list[list[list[str]]] = []
    last = None                                 # the table before, if it was kept
    for rows in tables(fragment):
        if is_vote_table(rows):
            keep.append(rows)
            last = rows
        elif last is not None and continues(last, rows):
            last.extend(rows)
        else:
            last = None
    return keep
