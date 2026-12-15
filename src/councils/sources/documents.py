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

# A meeting that wasn't held, by its status: "Cancelled", "Postponed", "Moved; moved to 19 June" (Portsmouth), "Moved;
# This meeting has been moved to 20 October" (Lichfield). A status of "Moved" alone is left as it is: the City of
# London's Court of Common Council of 12 December 2025 is "Moved", and was held that day. "Withdrawn" ("Withdrawn;
# (Reserve Budget)": South Gloucestershire's reserve meetings, never needed) and Welsh "Gohiriwyd" (postponed: Torfaen)
# weren't held either.
NOT_HELD = re.compile(r"cancel|postpon|moved to\b|withdrawn|gohiriwyd", re.I)

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
MONTHS |= {m[:3]: i for m, i in list(MONTHS.items())} | {"sept": 9}


def dates_in(title: str, before: date | None = None) -> set[date]:
    """Dates written in a document title, in the forms councils use.

    Six figures are day, month and year ("011123"), but some councils write year, month and day ("260604 P&R Final",
    "260625 Council Minute - Final": East Dunbartonshire). Given ``before``, the date of the meeting whose agenda
    carries the document, six figures that read as a real date both ways are read the way that gives the latest day
    on or before it: minutes are approved after the meeting, at the next ones. Without it, day first, as always.
    Figures joined by underscores are read as by dashes ("Minutes_ Council - 25_10_2022": Rochford)."""
    t = re.sub(r"(?<=\d)_(?=\d)", "-", title.lower()).replace("_", " ")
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


# An agenda item approving the minutes of the committee's own meeting before ("To Approve as a Correct Record The
# Minutes of the Previous Meeting", "Minutes of the Last Meeting"), not those of another committee laid before it for
# noting ("Minutes of the Overview & Scrutiny Committee"), which a full council's agenda often carries too.
PREVIOUS_MEETING = re.compile(r"\b(?:previous|last) (?:decision )?meetings?\b", re.I)
_MONTH_NAMED = re.compile(r"\b(january|february|march|april|may|june|july|august|september|october|november|december)"
                          r"\b(?:,?\s+((?:19|20)\d\d)\b)?", re.I)
_SET_APART = re.compile(r"\b(?:confidential|exempt|part (?:2|ii|b))\b", re.I)


def _of_previous_meeting(meeting_date: date, docs: list[dict], on: date | None, first: bool,
                         others: list[date] | None) -> dict | None:
    """This meeting's minutes among the documents at the next meetings' item approving the minutes of the meeting
    before (PREVIOUS_MEETING) whose titles give no day: Lichfield's "December Council Minutes", "February 2025
    Council Minutes", "Council - Minutes of the Previous Meeting", at an agenda that also carries the minutes of
    other committees for noting, each at an item of its own (15 December 2026).

    A title naming a month ("Draft July Council Minutes", "Council Minutes - May 2024") is this meeting's only where
    the month (and the year, where it is given) is the meeting's, the meeting is the committee's only one in that
    month (``others``: the dates of the committee's other meetings), and no other document there names that month.
    A title naming no month is taken only from the very next meeting (``first``), as the one document at that item.
    Confidential and exempt minutes are never taken."""
    at_item = [d for d in docs if PREVIOUS_MEETING.search(d.get("item") or "") and not dates_in(d["title"])
               and dates_in(d.get("item") or "", on) <= {meeting_date}
               and not _SET_APART.search(d["title"]) and not _SET_APART.search(d.get("item") or "")]
    if not at_item:
        return None

    def named(d: dict) -> list[tuple[int, int | None]]:
        return [(MONTHS[m.lower()], int(y) if y else None) for m, y in _MONTH_NAMED.findall(d["title"])]

    def fits(month: int, year: int | None) -> bool:
        if month != meeting_date.month:
            return False
        if year is not None:
            return year == meeting_date.year
        return on is not None and 0 < (on - meeting_date).days < 183

    alone = others is not None and not any((o.year, o.month) == (meeting_date.year, meeting_date.month)
                                           for o in others)
    by_month = [d for d in at_item if any(fits(m, y) for m, y in named(d))]
    if by_month:
        return by_month[0] if alone and len(by_month) == 1 else None
    plain = [d for d in at_item if not named(d)]
    if first and len(at_item) == 1 and plain:
        return plain[0]
    return None


# A paper that is not minutes, though attached at a minutes item and dated with the meeting: Portsmouth's council
# agendas carry the reports and amendments of the meeting whose minutes they approve beside them ("1. Report - Capital
# Strategy Report March 2021 9-2-21 FINAL", "Proposition (Agenda Items 9 through to 14 ...)": 15 December 2026).
# A title that says it is minutes or a record is still taken ("Minutes and Report ...").
_PAPER = re.compile(r"\b(?:reports?|append(?:ix|ices)|annex(?:es)?|amendments?|propositions?|motions?|agenda|pack|"
                    r"presentation|questions?|petitions?)\b", re.I)
_SAYS_MINUTES = re.compile(r"minute|\bmins\b|\brecords?\b", re.I)


def _norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def _without_year(title: str, on: date | None) -> set[date]:
    """Days written with a month and no year in a document's title ("Full Council 8 Sep Draft Minutes", "16 October
    Minutes": Bristol, Kirklees), each the latest such day on or before the meeting whose agenda carries it, as CMIS's
    titles are read (cmis.title_dates)."""
    out: set[date] = set()
    if on is None:
        return out
    for d, mon in re.findall(r"\b(?=(\d{1,2})(?:\s?(?:st|nd|rd|th))?\s+([a-z]{3,9})\b(?!\.?,?\s+\d{2,4}\b))",
                             title.lower()):
        if mon in MONTHS:
            for y in (on.year, on.year - 1):
                with contextlib.suppress(ValueError):   # not a real day that year
                    when = date(y, MONTHS[mon], int(d))
                    if when <= on:
                        out.add(when)
                        break
    return out


def choose(meeting_date: date, later_meetings: list[dict], others: list[date] | None = None,
           undated: bool = True) -> dict | None:
    """This meeting's minutes document, from the earlier-minutes documents on the committee's following meetings
    (nearest first). Each meeting dict has ``date`` and ``earlier_minutes`` (JSON: each document's ``title`` and
    ``url``, and, from Modern.gov since 7 December 2026, the ``item`` it is attached to). ``others``, the dates of
    the committee's other meetings, lets a document titled by its month alone be taken (_of_previous_meeting).
    A paper that says it is a report, an appendix, an amendment and the like (_PAPER), and not that it is minutes,
    is never taken. A document whose own title gives the meeting's day is looked for at the next eight meetings
    (Portsmouth's Cabinet approves the records of 11 and 17 June 2019 on 9 July, after two meetings between); the
    rest only at the next three.

    Where the committee met twice that day (a date in ``others``), only a document dated with the day is taken, and
    only where it is the one so dated: "draft Extraordinary Minutes - 10 Nov 20" and "draft Ordinary Minutes - 10 Nov
    20" (Portsmouth's council) can't be told apart by their day.

    A day and month written without a year is read as the latest such day on or before the meeting carrying the
    document (_without_year), unless the committee met twice that day; a document so dated with another day is no
    undated one. With ``undated`` false (a full
    council meeting held under another committee came between: ingest.py), no document is taken by a rule for
    documents that give no day, since that meeting's minutes may be the ones meant."""
    twice = others is not None and meeting_date in others
    for n, later in enumerate(later_meetings[:8]):
        attached = [d for d in json.loads(later["earlier_minutes"]) if not d.get("own")] \
            if later.get("earlier_minutes") else []
        docs = [d for d in attached if _SAYS_MINUTES.search(d["title"]) or not _PAPER.search(d["title"])]
        on = later.get("date")
        # (a day without a year only where the committee met once that day)
        dated = [d for d in docs if meeting_date in dates_in(d["title"], on)
                 | (set() if twice else _without_year(d["title"], on))]
        if dated:
            return None if twice and len({d["url"] for d in dated}) > 1 else dated[0]
        if n >= 3 or twice:
            continue
        # a document dated by day and month alone is another day's minutes, not an undated one
        docs = [d for d in docs if not _without_year(d["title"], on)]
        # a document whose own title gives no date, attached to an agenda item whose title gives this meeting's
        # ("Council held on 5th December 2023": Caerphilly, sources/meeting.py); the first, where there are several.
        # It must say it is minutes, or bear the item's own title (Caerphilly's "Cabinet held on 22nd July 2026."):
        # Portsmouth's item "Minutes of the Ordinary Council meeting held on 17 March 2020" holds only "Allocation of
        # Committee seats 2020-2021" and a proposition.
        dated = [d for d in docs if not dates_in(d["title"]) and meeting_date in dates_in(d.get("item") or "", on)
                 and (_SAYS_MINUTES.search(d["title"]) or _norm_title(d["title"]) == _norm_title(d.get("item") or ""))]
        if dated:
            return dated[0]
        # the item gives this meeting's day, and the document's title the same day and month of another year: the
        # year mistyped, as in January ("P&R Public DRAFT Mins 18.01.23" at "To agree the public minutes of the Policy
        # and Resources Committee meeting held on 18 January 2024": the City of London)
        dated = [d for d in docs if dates_in(d.get("item") or "", on) == {meeting_date} and dates_in(d["title"], on)
                 and {(x.month, x.day) for x in dates_in(d["title"], on)} == {(meeting_date.month, meeting_date.day)}]
        if dated:
            return dated[0]
        # (not where the item it is attached to names another day: "Record of Previous Decision Meeting - 16 March
        # 2018" with "Minutes of previous meeting", Portsmouth)
        if not undated:
            continue
        no_day = [d for d in docs if not dates_in(d["title"]) and dates_in(d.get("item") or "", on) <= {meeting_date}]
        if n == 0 and len(attached) == 1 and no_day:
            return no_day[0]    # the very next meeting approves one set of minutes, with no date given
        found = _of_previous_meeting(meeting_date, docs, on, n == 0, others)
        if found:
            return found
    return None


# An agenda item approving minutes that names a body other than the council itself ("Minutes of Cabinet", "Minutes
# of Other Committees", "West Yorkshire Combined Authority - Minutes"): choose_elsewhere takes nothing from it.
OTHER_BODY = re.compile(r"\b(?:cabinet|executive|committees?|sub-committees?|authority|board|panel|forum|partnership|"
                        r"other|joint)\b", re.I)


def choose_elsewhere(meeting_date: date, later_meetings: list[dict]) -> dict | None:
    """A full council meeting's minutes, approved at a meeting of the council that Modern.gov keeps under another
    committee: Kirklees's annual and extraordinary councils are committees of their own, and the minutes of each are
    approved at the next meeting of the council, whichever committee holds it ("7. Minutes 17.03.21" at the annual
    council of 19 May 2021; "1. 19.05.21 Annual Council" at the ordinary council of 14 July). ``later_meetings`` are
    the council's following full council meetings held, of every committee, nearest first.

    Only a document whose own title gives this meeting's day is taken (or, where its title gives none, whose item's
    title does), never an undated one; only at an item naming no other body (OTHER_BODY), never a paper (_PAPER) nor
    confidential or exempt minutes; and only where it is the one such document. The caller makes sure that no other
    meeting read fell on that day."""
    for later in later_meetings[:3]:
        on = later.get("date")
        docs = [d for d in json.loads(later.get("earlier_minutes") or "[]") if not d.get("own")
                and not OTHER_BODY.search(d.get("item") or "") and not _SET_APART.search(d["title"])
                and (_SAYS_MINUTES.search(d["title"]) or not _PAPER.search(d["title"]))]
        dated = [d for d in docs if meeting_date in dates_in(d["title"], on) | _without_year(d["title"], on)
                 or (not dates_in(d["title"]) and not _without_year(d["title"], on)
                     and meeting_date in dates_in(d.get("item") or "", on))]
        if len({d["url"] for d in dated}) == 1:
            return dated[0]
        if dated:
            return None     # two documents of the day: which is the council's own is not guessed
    return None


def own_document(meeting: dict, same_day: bool = False) -> dict | None:
    """The meeting's own minutes, attached to its own agenda at an item "Minutes of this Meeting" (sources/meeting.py,
    THIS_MEETING): the first such document whose title gives no other day than the meeting's. Else a document there
    titled as minutes with the meeting's day (sources/meeting.py, OWN_DATED), unless ``same_day``: another meeting
    read with it fell on that day, whose minutes it may be."""
    docs = json.loads(meeting["earlier_minutes"]) if meeting.get("earlier_minutes") else []
    for d in docs:
        if d.get("own") is True and dates_in(d["title"], meeting["date"]) <= {meeting["date"]}:
            return d
    for d in docs:
        if d.get("own") == "dated" and not same_day and dates_in(d["title"], meeting["date"]) == {meeting["date"]}:
            return d
    return None


# Decision records published as documents (decision 42)
#
# Where a meeting has no minutes, some councils publish the record of its decisions as a document on the meeting's
# own page instead: Luton's Executive "Decision Sheet - 25th June 2018" and "Public Decision Sheet - 9 October 2023",
# which its next meeting approves "as a correct record"; Norwich's "Public Cabinet Decision Notice - 03-12-2025";
# Warwick's "Summary of Decisions 27 November 2025"; Norfolk's "260629 Summary of Decisions"; Hertfordshire's
# "Executive Decision Record"; North East Lincolnshire's "Decision Notice – Cabinet 7th December 2026". Such a
# document is read in the minutes' place, as the decision record (the owner, 15 December 2026).
DECISION_RECORD = re.compile(
    r"\bdecisions?[ -](?:sheets?|notices?|records?|lists?)\b"
    # "Record of Decisions", "Record Of Cabinet Exec Decisions From 11 Jan 2022", "Recordof Exec Decisions"
    r"|\brecord\s?of\s+(?:the\s+)?(?:[a-z&]+\s+){0,3}decisions\b"
    # "Summary of Decisions", "Schedule of Decisions", "Notice of decisions taken at cabinet"
    r"|\b(?:summary|schedule|list|notice)\s+of\s+(?:the\s+)?(?:[a-z&]+\s+){0,2}decisions\b"
    r"|^\W*(?:\d+[.)]?\s*)?decisions\W*$", re.I)
# Never a decision record of the meeting: a notice of decisions still to be taken or a forward plan ("Notice of
# decisions to be taken at cabinet", "Schedule of Key Decisions"), a call-in ("Decision Notice for IT Infrastructure
# Refresh Call in"), decisions taken by officers, under delegation or urgency or by one member ("Update On Special
# Urgency Decisions", "Chief Executive Decision Notice - Allocation of Seats", "Cabinet Member Decisions"), an
# appendix or report about one ("Revised Appendix G 1-19 to the Executive Decision Sheet of 11.2.19"), a hearing's
# decision, the record of an earlier meeting put for approval ("Record of Previous Decision Meeting"), or business
# taken in private ("Private Decision Sheet - 11 September 2023").
NOT_DECISION_RECORD = re.compile(
    r"\bto\s+be\s+(?:taken|made|considered)\b|\bforward\s+plan|\bkey\s+decisions?\b|\bplanned\b"
    r"|\bcall(?:ed)?[\s-]*in\b|\bofficers?\b|\bchief\s+executive\b|\bdelegat|\burgen(?:t|cy)\b"
    r"|\bcabinet\s+members?\b|\bportfolio\b|\bindividual\b|\bleader'?s\b"
    r"|\bappendi(?:x|ces)\b|\bappx\b|\bannex|\breports?\b|\bupdate\b|\bbriefing\b|\bhearings?\b|\bstandards\b"
    r"|\bappeals?\b|\breview\b|\bprevious\b|\blast\b|\bearlier\b|\bprior\b"
    r"|\bprivate\b|\bexempt\b|\bconfidential\b|\bpart\s+(?:2|ii|b)\b|\brestricted\b|\bnot\s+for\s+publication\b",
    re.I)
# A body a title may name. A decision record naming one names the meeting's own committee: "Record Of Cabinet Exec
# Decisions" for a cabinet, "Council - Summary of Decisions" for a council, never "Record of Decisions of
# Bedfordshire Fire & Rescue Authority" for either. A cabinet is also its executive.
_BODY_WORD = re.compile(r"\b(?:cabinet|exec(?:utive)?|council|committee|sub-committee|board|panel|authority|fire|"
                        r"police|forum|partnership|joint|scrutiny|commission)\b", re.I)
# What a document made into one item is called, where its text can't be split into the agenda's items
DECISION_ITEM = "Decision record"


def _bodies(text: str) -> set[str]:
    return {"cabinet" if w.lower().startswith(("exec", "cabinet")) else w.lower() for w in _BODY_WORD.findall(text)}


def is_decision_record(title: str, committee_title: str, kind: str, item: str = "") -> bool:
    """A document titled as the record of a meeting's decisions (DECISION_RECORD), and as nothing that isn't
    (NOT_DECISION_RECORD), naming no body but the meeting's own committee. ``item``, the agenda item it is attached
    to (Modern.gov), must not say it is something else either, nor name another body."""
    own = _bodies(committee_title) | {"cabinet" if kind == "cabinet" else "council" if kind == "council" else ""}
    return bool(DECISION_RECORD.search(title)) and not NOT_DECISION_RECORD.search(f"{title} {item}") \
        and not (_bodies(title) | _bodies(item)) - own


def decision_dated(dates: set[date], meeting_date: date) -> bool | None:
    """Whether a decision record's title, with these dates in it, is dated the meeting's day: True where it gives
    that day and no other but a day in the week after it, the day the record was published ("20.10.13 Record of
    Executive Decisions published 14 October 2020"); False where it gives another day; None where it gives none."""
    if not dates:
        return None
    return meeting_date in dates and all(0 <= (d - meeting_date).days <= 7 for d in dates)


def decision_documents(docs: list[dict], meeting_date: date, committee_title: str, kind: str,
                       dates: Callable[[dict], set[date]] | None = None) -> list[tuple[dict, bool]]:
    """The meeting's own decision record among the documents on its own page (each a dict with ``title`` and
    ``url``, and the ``item`` it is attached to where there is one): ``[(document, dated)]``, ``dated`` whether its
    title gives the meeting's day. The documents titled as decision records (is_decision_record) and dated that day
    are taken, all of them; else one titled so with no date, only where it is the one such document on the page, and
    only if its heading then gives the meeting's day (decision_heading). A record dated with another day is never
    taken, and makes an undated one there unsure: none is taken. ``dates`` reads a document's dates, by default from
    its title (dates_in, and a day and month without a year as _without_year reads them)."""
    def read(d: dict) -> set[date]:
        return dates(d) if dates else dates_in(d["title"], meeting_date) | _without_year(d["title"], meeting_date)

    found = [d for d in docs if d.get("url")
             and is_decision_record(d["title"], committee_title, kind, d.get("item") or "")]
    seen: set[str] = set()
    uniq = []
    for d in found:
        if d["url"] not in seen:
            seen.add(d["url"])
            uniq.append((d, decision_dated(read(d), meeting_date)))
    dated = [(d, True) for d, ok in uniq if ok]
    if dated:
        return dated
    if len(uniq) == 1 and uniq[0][1] is None:
        return [(uniq[0][0], False)]
    return []


def decision_heading(text: str, meeting_date: date, dated: bool) -> bool:
    """Whether a decision record's opening lines agree with the meeting: they must give its day where the title gives
    none ("Executive 9th October 2023"), and may give no other day alone where it does."""
    heading = dates_in(re.sub(r"\s+", " ", text[:600]))
    return meeting_date in heading if not dated else (not heading or meeting_date in heading)


def decision_text(data: bytes, text_of: Callable[[bytes], str] | None = None) -> str:
    """A decision record's own text, as minutes_text reads a document's; "" where it has under MIN_TEXT characters
    of its own. A scanned record is not read by OCR: an item's text is marked either as a decision record or as read
    by OCR, and text read by OCR must be held to its stricter rule (decision 40)."""
    text = clean((text_of or pdf_text)(data))
    return text if len(text.strip()) >= MIN_TEXT else ""


def put_decisions(meeting: dict, items: list[dict], text: str, url: str) -> list[dict]:
    """Put a decision record's text into the meeting's items, as their published decisions (``minutes_source``
    "decision"): split into the agenda's items where their titles can be found in it (split_into_items), else as one
    item, DECISION_ITEM. The meeting still has no minutes: ``items_with_decisions`` is set, ``items_with_minutes``
    and ``minutes_document`` are left as they are. Returns the items to add."""
    own = sorted(items, key=lambda i: i["position"])
    parts = split_into_items(text, own) if own else None
    extra = []
    if parts:
        for it in own:
            if it["item_id"] in parts and not it["minutes_text"]:
                it["minutes_text"], it["minutes_source"], it["vote_tables"] = parts[it["item_id"]], DECISION, ""
    else:
        extra.append({"item_id": f"{meeting['meeting_id']}:decisions", "meeting_id": meeting["meeting_id"],
                      "gss": meeting["gss"], "date": meeting["date"], "year": meeting["year"],
                      "position": -1 if own else 0, "number": "", "title": DECISION_ITEM, "agenda_text": "",
                      "minutes_text": text.strip(), "minutes_source": DECISION, "vote_tables": "",
                      "is_decision": False, "is_restricted": False, "is_call_in": False, "declaration_count": 0,
                      "documents": 0, "url": url})
    meeting["items_with_decisions"] = sum(1 for i in own + extra if i["minutes_source"] == DECISION)
    return extra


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
