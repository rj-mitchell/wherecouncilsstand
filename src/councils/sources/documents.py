"""Minutes published only as a document.

Some councils put a meeting's minutes in a PDF instead of the web service's minutes text. Modern.gov attaches a
meeting's minutes to the agenda of the committee's next meeting, at the item that approves them ("Minutes",
"Confirmation of the minutes of the last meeting"), so that is where they are found. The document chosen is the one
whose title carries the meeting's date ("02 Minutes 011123", "Minutes 17 January 2024"); a single undated document is
taken only if no other meeting of the committee fell between the two.

The text is split into the meeting's agenda items by finding each item's title in it, in order. Where fewer than
half the titles are found, the whole text is kept as one item, so it can still be searched and cited.

Some minutes are published only as scanned images: a PDF of pictures of the pages, with no text in it. Those are
read by OCR (decision 40): each page is drawn with pdfium and read by Tesseract. Text read this way is recorded as
read from a scan (``minutes_source`` "scan" on its items), so that the pages can say so and a named vote is kept
from it only under the stricter rule (extract.py). OCR is slow, so a document's text is kept in the data folder
under the hash of its content (``raw/ocr/``) and each document is read once; one document is read at a time, however
many councils are being loaded side by side; and a run reads only so many pages (``[documents]`` in
config/settings.toml), leaving the rest for the next. Where Tesseract or a library is not installed, a scanned
document gives no text, as before there was any OCR, and nothing fails.
"""

from __future__ import annotations

import contextlib
import gzip
import hashlib
import io
import json
import logging
import os
import re
import threading
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from councils.config import Settings
from councils.parse.clean import clean

log = logging.getLogger(__name__)

# Fewer characters than this in a document's own text: a scanned document, or one with no text.
MIN_TEXT = 200
# How a document's text was read, as stored in an item's ``minutes_source``.
DOCUMENT, SCAN = "document", "scan"
# Not minutes at all: the council's published record of the decision made at the item, read where the meeting has
# no minutes (decision 42; sources/meeting.py).
DECISION = "decision"
# Tesseract reads best at about 300 dots to the inch. A page is drawn in grey at that, and never wider or taller
# than MAX_SIDE dots (a plan on a very large sheet would otherwise take gigabytes).
OCR_DPI = 300
MAX_SIDE = 5000
# A page that takes longer than this is given up on, and the document with it.
OCR_PAGE_SECONDS = 120

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
MONTHS |= {m[:3]: i for m, i in list(MONTHS.items())} | {"sept": 9}


def dates_in(title: str, before: date | None = None) -> set[date]:
    """Dates written in a document title, in the forms councils use.

    Six figures are day, month and year ("011123"), but some councils write year, month and day ("260604 P&R Final",
    "260625 Council Minute - Final": East Dunbartonshire). Given ``before``, the date of the meeting whose agenda
    carries the document, six figures that read as a real date both ways are read the way that gives the latest day
    on or before it: minutes are approved after the meeting, at the next ones. Without it, day first, as always."""
    t = title.lower().replace("_", " ")
    out: set[date] = set()

    def add(y: int, m: int, d: int) -> None:
        if y < 100:
            y += 2000
        with contextlib.suppress(ValueError):   # not a real date
            out.add(date(y, m, d))

    for d, m, y in re.findall(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{2}|\d{4})\b", t):
        add(int(y), int(m), int(d))
    for y, m, d in re.findall(r"\b(\d{4})[./-](\d{1,2})[./-](\d{1,2})\b", t):
        add(int(y), int(m), int(d))
    # a lookahead, so "03-01 minutes 15 may 2024" isn't read as "01 minutes 15" and the real date missed
    for d, mon, y in re.findall(r"\b(?=(\d{1,2})(?:\s?(?:st|nd|rd|th))?\s+([a-z]{3,9})\.?,?\s+(\d{4}|\d{2})\b)", t):
        if mon in MONTHS:
            add(int(y), MONTHS[mon], int(d))
    for run in re.findall(r"(?<!\d)(\d{6}|\d{8})(?!\d)", t):   # "011123", "17012024", "20240117"
        if len(run) == 8 and run[:2] in ("19", "20"):
            add(int(run[:4]), int(run[4:6]), int(run[6:]))
        elif len(run) == 8:
            add(int(run[4:]), int(run[2:4]), int(run[:2]))
        else:
            add(*_six_figures(run, before))
    return out


def _six_figures(run: str, before: date | None) -> tuple[int, int, int]:
    """(year, month, day) of six figures: day first, unless ``before`` is given and year first reads as a later
    day on or before it (dates_in)."""
    day_first = (int(run[4:]), int(run[2:4]), int(run[:2]))
    if before is None:
        return day_first

    def real(y: int, m: int, d: int) -> date | None:
        try:
            return date(2000 + y, m, d)
        except ValueError:
            return None

    a, b = real(*day_first), real(int(run[:2]), int(run[2:4]), int(run[4:]))
    if b is not None and b <= before and (a is None or a > before or b > a):
        return int(run[:2]), int(run[2:4]), int(run[4:])
    return day_first


def choose(meeting_date: date, later_meetings: list[dict]) -> dict | None:
    """This meeting's minutes document, from the earlier-minutes documents on the committee's following meetings
    (nearest first). Each meeting dict has ``date`` and ``earlier_minutes`` (JSON: each document's ``title`` and
    ``url``, and, from Modern.gov since 7 December 2026, the ``item`` it is attached to)."""
    for n, later in enumerate(later_meetings[:3]):
        docs = [d for d in json.loads(later["earlier_minutes"]) if not d.get("own")] \
            if later.get("earlier_minutes") else []
        on = later.get("date")
        dated = [d for d in docs if meeting_date in dates_in(d["title"], on)]
        if dated:
            return dated[0]
        # a document whose own title gives no date, attached to an agenda item whose title gives this meeting's
        # ("Council held on 5th December 2023": Caerphilly, sources/meeting.py); the first, where there are several
        dated = [d for d in docs if not dates_in(d["title"]) and meeting_date in dates_in(d.get("item") or "", on)]
        if dated:
            return dated[0]
        undated = [d for d in docs if not dates_in(d["title"])]
        if n == 0 and len(docs) == 1 and undated:
            return undated[0]   # the very next meeting approves one set of minutes, with no date given
    return None


def own_document(meeting: dict) -> dict | None:
    """The meeting's own minutes, attached to its own agenda at an item "Minutes of this Meeting" (sources/meeting.py,
    THIS_MEETING): the first such document whose title gives no other day than the meeting's."""
    docs = json.loads(meeting["earlier_minutes"]) if meeting.get("earlier_minutes") else []
    for d in docs:
        if d.get("own") and dates_in(d["title"], meeting["date"]) <= {meeting["date"]}:
            return d
    return None


_WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_text(data: bytes) -> str:
    """The text of a Word document (.docx), a paragraph to a line, the cells of a table's row joined with " | "
    and a cell's own paragraphs kept on lines of their own (Ards and North Down publishes its minutes so, with the
    members present in a table, a name to a paragraph). "" if it can't be read."""
    import zipfile

    from lxml import etree

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            root = etree.fromstring(z.read("word/document.xml"))
    except Exception as e:  # not a Word document after all, or a damaged one
        log.warning("unreadable Word document: %s", e)
        return ""

    def para(p) -> str:
        parts = []
        for el in p.iter():
            if el.tag == f"{_WORD}t":
                parts.append(el.text or "")
            elif el.tag in (f"{_WORD}tab", f"{_WORD}br", f"{_WORD}cr"):
                parts.append(" ")
        return "".join(parts).strip()

    lines = []
    body = root.find(f"{_WORD}body")
    for el in body if body is not None else []:
        if el.tag == f"{_WORD}p":
            lines.append(para(el))
        elif el.tag == f"{_WORD}tbl":
            for row in el.iter(f"{_WORD}tr"):
                cells = ["\n".join(t for t in (para(p) for p in cell.iter(f"{_WORD}p")) if t)
                         for cell in row.iterchildren(f"{_WORD}tc")]
                lines.append(" | ".join(c for c in cells if c))
    return "\n".join(lines)


def is_word(data: bytes) -> bool:
    return data[:4] == b"PK\x03\x04"


def pdf_text(data: bytes) -> str:
    """A document's own text: a PDF's, or a Word document's."""
    if is_word(data):
        return docx_text(data)
    from pdfminer.high_level import extract_text

    try:
        return clean(extract_text(io.BytesIO(data)) or "")      # no control characters or (cid:N) (WCS-03)
    except Exception as e:  # damaged or encrypted documents
        log.warning("unreadable document: %s", e)
        return ""


def minutes_text(settings: Settings, data: bytes,
                 text_of: Callable[[bytes], str] | None = None) -> tuple[str, str]:
    """A minutes document's text, and how it was read: ``"document"`` for the document's own text, ``"scan"`` for
    text read by OCR from a document that has none (decision 40). ``("", "")`` where neither gives MIN_TEXT
    characters. A document with text of its own is never sent to OCR. ``text_of`` is the reader's own way of taking
    a document's text (CMIS repairs some documents first); ``pdf_text`` if none is given."""
    text = clean((text_of or pdf_text)(data))
    if len(text.strip()) >= MIN_TEXT:
        return text, DOCUMENT
    if is_word(data):
        return "", ""               # a Word document has no pages to read as pictures
    text = ocr_text(settings, data)
    if len(text.strip()) >= MIN_TEXT:
        return text, SCAN
    return "", ""


# Scanned documents (decision 40)

_said: set[str] = set()         # what has been logged once
_usable: dict[str, str] = {}    # the languages asked for -> those of them Tesseract has
# Councils are loaded side by side (load.py), and a page being read takes a processor and some hundreds of megabytes:
# one document is read at a time, and the pages read in this run are counted against ``ocr_max_pages_a_run``.
_reading = threading.Lock()
_run = {"pages": 0}


def _say_once(message: str, *args: object) -> None:
    if message not in _said:
        _said.add(message)
        log.warning(message, *args)


def ocr_cache(settings: Settings, data: bytes, languages: str) -> Path:
    """Where a document's OCR text is kept: by the hash of its content, so the same document is read once however
    many meetings link to it, and a document that changes is read again."""
    digest = hashlib.sha256(data).hexdigest()
    return Path(settings.raw_dir) / "ocr" / digest[:2] / f"{digest}.{re.sub(r'[^a-z+_]', '', languages)}.txt.gz"


def _kept(path: Path) -> str | None:
    """A document's text from the cache; None if it isn't there (or its file is damaged: it is read again)."""
    try:
        return gzip.decompress(path.read_bytes()).decode("utf-8")
    except FileNotFoundError:
        return None
    except (OSError, EOFError, UnicodeDecodeError) as e:
        log.warning("OCR cache %s: %s", path.name, e)
        return None


def ocr_text(settings: Settings, data: bytes) -> str:
    """The text of a scanned document, read by OCR, from the cache where it has been read before. "" where OCR is
    switched off (``[documents] ocr``) or not installed, the document is longer than ``ocr_max_pages``, or this run
    has read its ``ocr_max_pages_a_run``. Never raises."""
    cfg = settings.section("documents")
    if not data or not cfg.get("ocr", True):
        return ""
    languages = str(cfg.get("ocr_languages", "eng")).strip().lower() or "eng"
    path = ocr_cache(settings, data, languages)
    text = _kept(path)
    if text is not None:
        return text
    with _reading:
        text = _kept(path)          # read meanwhile, for another meeting or council
        if text is not None:
            return text
        most = int(cfg.get("ocr_max_pages", 80))
        a_run = int(cfg.get("ocr_max_pages_a_run", 1500))
        if a_run and _run["pages"] >= a_run:
            _say_once("OCR has read %d pages in this run, the most it may (ocr_max_pages_a_run): the scanned "
                      "documents still to read are left for the next run", _run["pages"])
            return ""
        text = ocr_pages(data, min(most, a_run - _run["pages"]) if a_run else most, languages)
        if text is None:
            return ""               # not read this time, for a reason that may pass: nothing is kept
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(gzip.compress(text.encode("utf-8")))
            os.replace(tmp, path)
        except OSError as e:        # the text is still used; the document is read again next time
            log.warning("OCR cache %s: %s", path.name, e)
        return text


def _languages(pytesseract: Any, wanted: str) -> str:
    """The languages asked for that Tesseract has, as it takes them ("eng+cym"); "" if it isn't installed or has
    none of them."""
    if wanted not in _usable:
        try:
            have = set(pytesseract.get_languages(config=""))
        except Exception as e:          # TesseractNotFoundError: the program isn't installed
            _say_once("OCR is not available (%s): scanned documents are not read", e)
            return ""
        use = [lang for lang in wanted.split("+") if lang in have]
        if len(use) < len(wanted.split("+")):
            _say_once("Tesseract has no language data for %s: scanned documents are read with %s",
                      "+".join(lang for lang in wanted.split("+") if lang not in have), "+".join(use) or "nothing")
        _usable[wanted] = "+".join(use)
    return _usable[wanted]


def ocr_pages(data: bytes, max_pages: int, languages: str) -> str | None:
    """A scanned PDF's text, each page drawn and read by Tesseract. None where it was not read for a reason that may
    pass (Tesseract or a library isn't installed, the document has more than ``max_pages`` pages, a page could not
    be read in time); "" for a document that can't be opened at all. Never raises: the site runs without OCR."""
    try:
        import pypdfium2
        import pytesseract
    except (ImportError, OSError) as e:     # not installed, or pdfium's own library can't be loaded
        _say_once("OCR is not available (%s): scanned documents are not read", e)
        return None
    use = _languages(pytesseract, languages)
    if not use:
        return None
    try:
        pdf = pypdfium2.PdfDocument(data)
    except Exception as e:                  # not a PDF, damaged or encrypted
        log.warning("unreadable document: %s", e)
        return ""
    try:
        count = len(pdf)
        if count > max_pages:
            log.info("a scanned document of %d pages is not read: over the limit of %d", count, max_pages)
            return None
        pages = []
        for n in range(count):
            page = pdf[n]
            scale = min(OCR_DPI / 72, MAX_SIDE / max(*page.get_size(), 1))
            image = page.render(scale=scale, grayscale=True).to_pil()
            pages.append(pytesseract.image_to_string(image, lang=use, timeout=OCR_PAGE_SECONDS))
        _run["pages"] += count
        log.info("read a scanned document by OCR: %d pages", count)
        return "\n\n".join(p.strip() for p in pages)
    except Exception as e:                  # a page that can't be drawn, Tesseract failing, or a page out of time
        log.warning("OCR failed: %s", e)
        return None
    finally:
        pdf.close()


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def split_into_items(text: str, items: list[dict]) -> dict[str, str] | None:
    """{item_id: text} by finding each agenda item's title in the document, in order; None if under half are found."""
    flat = re.sub(r"[ \t ]+", " ", text)
    lowered = flat.lower()
    starts = []
    pos = 0
    for it in items:
        title = _norm(it["title"])[:60]
        if len(title) < 4:
            starts.append(None)
            continue
        words = title.split()
        pattern = r"\W+".join(re.escape(w) for w in words)
        m = re.search(pattern, lowered[pos:])
        if m:
            starts.append(pos + m.start())
            pos += m.end()
        else:
            starts.append(None)
    found = [s for s in starts if s is not None]
    if len(found) * 2 < len([it for it in items if len(_norm(it["title"])) >= 4]) or not found:
        return None
    out = {}
    marks = [(s, it["item_id"]) for s, it in zip(starts, items, strict=True) if s is not None]
    for n, (s, item_id) in enumerate(marks):
        end = marks[n + 1][0] if n + 1 < len(marks) else len(flat)
        out[item_id] = re.sub(r"\n{2,}", "\n", flat[s:end]).strip()
    return out
