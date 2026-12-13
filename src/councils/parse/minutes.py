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
    other cell is followed by empty ones.

    A member's cell that lies across two headings, half under each, is put under the heading it stands for by its
    place in the row: the second cell after the name under the second heading (``_under``: Barnet, whose rows are set
    half a column out from their heading). A table where that can't be told is left out, never read a column out. Only
    the rows under a heading row are set out by it, and a heading row holds nothing but headings. A table with no
    heading of its own after one that has (a long table split by a page break) is set out under the heading before
    it, where every row can be. A note across several sides' columns that says the member didn't vote ("Not
    present": Brighton and Hove) is no mark under any of them."""
    from councils.parse.votes import is_heading_cell, is_side_heading

    if not fragment or "<t" not in fragment.lower() and "&lt;t" not in fragment.lower():
        return []
    raw = html.unescape(fragment) if "&lt;" in fragment else fragment
    try:
        root = lhtml.fragment_fromstring(raw, create_parent="div")
    except (etree.ParserError, ValueError):
        return []
    out = []
    last_head: list[tuple[int, int, str]] | None = None     # the heading row of the last table that had one
    for table in root.iter("table"):
        spans: list[list[tuple[int, int, str]]] = []        # each row's cells: (first column, columns, text)
        for tr in table.iter("tr"):
            cells = []
            col = 0
            for td in tr:
                if not isinstance(td.tag, str) or td.tag.lower() not in ("td", "th"):
                    continue
                text = _SPACE.sub(" ", td.text_content()).strip()
                span = td.get("colspan") or "1"
                span = min(int(span), 20) if span.strip().isdigit() and int(span) > 1 else 1
                cells.append((col, span, text))
                col += span
            spans.append(cells)
        # the heading row: its side headings and nothing but headings ("Councillor | For | Against | Not Voting"); a
        # member's row with two votes as words ("John Baird | For | David Martin | For": Ashfield) is no heading
        at = next((n for n, r in enumerate(spans[:4]) if sum(1 for _, _, t in r if is_side_heading(t)) >= 2
                   and all(is_heading_cell(t) for _, _, t in r)), None)
        own = spans[at] if at is not None else None
        if own:
            last_head = own
        # the rows under the heading are set out by it; those above it (a title over its columns: "RECOMMENDATION F",
        # Cambridgeshire and Peterborough) are left as they are. A table with no heading of its own is set out under
        # the last one only where every row can be; otherwise it is read as it was
        placed_rows = list(spans)
        head = own or last_head
        if head is not None:
            first = at + 1 if own else 0
            placed = [_under(cells, head) for cells in spans[first:]]
            if all(p is not None for p in placed):
                placed_rows = spans[:first] + [p for p in placed if p is not None]
            elif own:
                placed_rows = []    # a member's cell that can't be put under one heading: the table is left out
        rows = []
        for cells in placed_rows:
            flat: list[str] = []
            for start, span, text in cells:
                flat += [""] * (start - len(flat))
                flat += [text] + [text if is_side_heading(text) else ""] * (span - 1)
            if any(flat):
                rows.append(flat)
        if rows:
            out.append(rows)
    return out


def _under(cells: list[tuple[int, int, str]], head: list[tuple[int, int, str]]) -> list[tuple[int, int, str]] | None:
    """A row's cells, each filled cell that lies across two or more of the heading's cells from the first side's on
    put under one of them: the one at its own place among the row's cells from there on (Barnet: "Councillor" over
    three columns and "For", "Against", "Not Voting" and "Absent" over two each, above a member's number, first name
    and surname, then cells of one column, two, two and two, so that a mark in columns 4 and 5 is under "Against",
    the second heading, not "For"). None where that heading isn't one of those the cell lies under: the row can't be
    read."""
    from councils.parse.votes import is_no_vote, is_side_heading

    sides = [s for s, _, t in head if is_side_heading(t)]
    if not sides:
        return list(cells)
    first = min(sides)
    heads = [(s, s + n - 1) for s, n, _ in head if s >= first]
    out: list[tuple[int, int, str]] = []
    k = 0                   # the cell's place among the row's cells from the first side's column on
    for start, span, text in cells:
        if start < first:
            out.append((start, span, text))
            continue
        end = start + span - 1
        over = [(hs, he) for hs, he in heads if hs <= end and start <= he]
        if text and len(over) > 1 and is_no_vote(text):
            out.append((start, span, ""))   # "Not present" across For, Against and Abstain: no vote, not a mark
        elif text and len(over) > 1:
            if k >= len(heads) or heads[k] not in over:
                return None
            hs, he = heads[k]
            lo, hi = max(start, hs), min(end, he)
            if lo > start:
                out.append((start, lo - start, ""))
            out.append((lo, hi - lo + 1, text))
            if end > hi:
                out.append((hi + 1, end - hi, ""))
        else:
            out.append((start, span, text))
        k += 1
    return out


def _count_table(rows: list[list[str]]) -> dict[str, int] | None:
    """A table of a vote's counts, a side's word and its number to a row ("For | 22", "Against | 37", "Abstain | 0",
    "Absent | 3", "Total | 62": Barnet, after each table of members' votes), as each side's count; None for any
    other table."""
    from councils.parse.votes import count_label

    out: dict[str, int] = {}
    for row in rows:
        filled = [c for c in row if c.strip()]
        if not filled:
            continue
        if len(filled) != 2 or not re.fullmatch(r"\d{1,3}", filled[1].strip()):
            return None
        label = count_label(filled[0])
        if label is None:
            return None
        if label in ("for", "against", "abstain"):
            out[label] = int(filled[1])
    return out if {"for", "against"} <= set(out) else None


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
    (Barnet), and is read as part of it. A table of counts after one ("For | 22", "Against | 37": Barnet) is added to
    it as its row of totals."""
    from councils.parse.votes import continues, is_vote_table, totals_row

    keep: list[list[list[str]]] = []
    last = None                                 # the table before, if it was kept
    for rows in tables(fragment):
        if is_vote_table(rows):
            keep.append(rows)
            last = rows
        elif last is not None and continues(last, rows):
            last.extend(rows)
        elif last is not None and (counts := _count_table(rows)) is not None:
            # its counts, in a table of their own after it (Barnet): a row of totals under its columns, which the
            # names or marks read must agree with
            if (row := totals_row(last, counts)) is not None:
                last.append(row)
            last = None
        else:
            last = None
    return keep
