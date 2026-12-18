"""Reader for bodies that publish their meetings as documents on their own websites, not through a meetings system
(docs/DATA.md, "Meetings: authorities' own websites"): the strategic authorities Tees Valley, Hull and East
Yorkshire, Cumbria, and Hampshire and the Solent (November 2026), and councils that publish the same way (decision
41). A council's attendance is read differently from an authority's: see ``members_attending``.

Each authority's committees in scope, and the pages that list their meetings, are in
``data_static/document_sites.csv``. These layouts are read:

* **sections**: one or more pages listing the committee's meetings under dated headings ("31st July 2026",
  "28 September 2026 @ 2.30pm"), each followed by links to its documents (Tees Valley's WordPress pages, Hampshire
  and the Solent's). A meeting is a date at the start of a heading or a short paragraph, or after the meeting's time
  ("9.30 am | Thursday 1st February 2024": Clackmannanshire), or a table's cell that holds a date ("29 Oct 26": East
  Ayrshire's table of meetings, a row for each); the document links after it, up to the next date, are its own. A
  link that opens a document in a viewer, giving it the document's address ("r?f=http://.../Minutes.pdf"), is taken
  as the document itself.
* **filtered**: as **listing**, where the list's address already asks for the one committee, so every dated link on
  it is one of its meetings whatever the meeting is called (Causeway Coast and Glens). A link whose text has no date
  takes the ``<time>`` of its list item (The Events Calendar's lists: North East Lincolnshire) or the date its
  address starts with ("/2025/25-09-29.aspx": Vale of Glamorgan).
* **documents**: one or more pages listing the committee's minutes themselves, each a document with its meeting's
  date in its link or its file's name ("council_minutes_2026-06-01.pdf", Newry, Mourne and Down;
  "C_2024.01.31_MinutesPM.docx", Ards and North Down). Each dated minutes document is a meeting. Where a page
  lists several committees' minutes, the committee's ``match`` in the file says which are its own, by the
  document's address. A link whose text gives a file's kind and size is a document wherever it leads ("Minutes -
  Council 1 December 2026 (pdf 156kb)" to "/council-1-december-2026-minutes", which redirects to the file: Stafford).
* **table**: one page with a table of every committee's meetings, a row each, with the date, the meeting's name and
  its documents in the row (Mid and East Antrim: "23 November 2026 | Full Council | 18:30 | Minutes (PDF)"). A row is
  the committee's where a cell names it, or fits the committee's ``match`` in the file ("^(?:Full Council|Annual
  Meeting)\b"), so one committee can take meetings of several names.
* **sharepoint**: a SharePoint folder shared by a link, holding a folder for each council year and in it one for
  each meeting (Mole Valley: "2025 - 2026", "3) 14 October", "Minutes - 14 October 2025.pdf"). Its minutes are read
  as **documents**' are; a file named with a day and month alone takes its year from the council year's folder. The
  link is asked for at every load: visiting it is what lets SharePoint serve the folders and files.
* **docsets**: Suffolk County Council's own committee minutes site, which is worked by its forms and links nowhere.
  Its search form is posted for the committee's minutes (the committee's name on the form is its ``match`` in the
  file, several joined by "|"); each row found is a meeting's minutes, under the meeting's own title ("(16/07/2026),
  County Council"). A document is fetched as the site serves it: the meeting's page is asked for, and its form
  posted for the document. Nothing but the form's own fields is sent.
* **feeds**: Amber Valley's committee documents service, a web service of its own behind the council's pages, which
  answer in JSON and show nothing without script. Its operations are posted the fields the site's own pages send:
  GetMeetingsByCommitteeRef for the committee's meetings (its reference in the service, "CNL", is its ``match`` in
  the file), GetCommitteeDocs for each meeting's documents, and StreamCommitteeDoc for a document, by its id. The
  file's second address, if given, is the page that shows a meeting's documents, linked as the meeting's page.
* **public-minutes**: Public Minutes, which Armagh City, Banbridge and Craigavon and Fermanagh and Omagh publish
  their meetings on: its pages are filled by script from its supplier's service (``www.decisiontime.online/face``),
  asked as the pages ask it, with the council's key from the pages' own script. Each of the committee's
  ``getMeetings`` lists in the file (``.../getMeetings/<council's key>/<committee's key>/0/0/0``, several where the
  council's annual meetings are a committee of their own) gives its meetings, each with the id of its published
  minutes, fetched as ``.../getDocument/<council's key>/<id>/pdf``. The committee's ``match`` is the council's
  Public Minutes site, where a meeting's page is ``<site>/#<meeting's key>``.
* **pages**: as **filtered**, where each meeting's own page is its minutes, written out as text and not attached as
  a document (Dundee: a list of dates, "21/09/2026", each linking to the minute). The page's text is read as the
  minutes where the page links no minutes document.
* **calendar**: an iCalendar feed of the committee's meetings, each event linking to the meeting's own page with its
  documents (Orkney's calendars, which its pages draw by script). Where the committee's minutes are published only
  on another body's meeting pages, as papers put to it, the committee's ``match`` is that body's feed and a pattern
  the minutes' addresses fit; those meetings are read for the minutes alone (Orkney's Policy and Resources
  Committee, whose minutes go to the General Meeting of the Council).
* **listing**: a list of meetings, each linking to a page of its own ("Cumbria Combined Authority Board: 17 July
  2026", "2025.09.26 - Executive Board"), with its documents. The list's further pages ("?page=1") and council years
  ("2025/26") are followed (Cumbria's LocalGov Drupal directory, Hull and East Yorkshire's Jadu directory). A meeting
  link is one whose text names the committee and a date, or, where the committee has a ``match`` in the file,
  one with a date whose text or address fits it (Lisburn and Castlereagh: "^(?:Full Council|Annual Meeting)\b";
  East Riding lists every committee's papers on one page: "entry=the_cabinet_minutes_18_november_2025"); where
  the link is in a table's row without a date, the row's date is taken (Lisburn and Castlereagh's Liferay list,
  paged "?delta=60&start=2").
* **packs**: as **listing**, where a meeting's only document is its papers pack, and its minutes are published only
  inside the pack of a later meeting, as the first item put to it (Cannock Chase: "Full Papers - Council - 18
  November 2026" holds "Minutes of the Meeting of the Council ... On Wednesday 30 September 2026"). The packs of the
  committee's next three meetings are read for a section headed as the minutes of a meeting on its date, which is cut
  out of the pack, up to "The meeting closed" (``minutes_in_pack``). Minutes a meeting's own page does publish
  (Hartlepool's "Download the Minutes", now and then) are read as **listing** reads them, and no pack then.

A meeting's minutes are the document titled as minutes that carries its date, in its title or its file name
("Cabinet-minutes-25-July-2025.pdf", "Minutes-280619.pdf", "260928_Board-Minutes-Final.pdf"), from its own documents
or, failing that, from a later meeting's ("Draft Minutes 27 June 2024" on the next agenda). Approved or final minutes
are preferred to drafts, and a link whose file carries another meeting's date is never taken (Tees Valley's page links
one meeting's minutes from another's). Minutes of an annual meeting held the same day as an ordinary one (Tees Valley's
AGM) are read with them. The text is kept whole as one "Minutes" item: these minutes number their items in ways that
don't survive the PDF's columns, and there is no agenda to split them by.

Attendance is the minutes' list of who was present ("Present:", "ATTENDEES / Members"), its sections ("Associate
Members", "Apologies", "In attendance", "Officers") and the roles and councils written beside names. A councillor
named without their council ("Councillors Handley, Ross", "Cllr M Fryer") is matched to the authority's member
councils' records (authority.find_member). Members are then classed by ``authority.classify`` (decision 20):
councillors and the mayor are named; anyone else who is a member (business board chairs, a police and crime
commissioner) is counted but not named; officers aren't stored.

Every response is cached, gzipped, under ``raw/docsite/<authority>/``. Requests to a site are one at a time, at least
``min_interval_seconds`` apart (longer if robots.txt asks, with Crawl-delay), with the crawler's own user agent. A
refusal (401, 403, 429, a bot check) stops the authority's load: it is asked, never worked around (decision 21).
"""

from __future__ import annotations

import contextlib
import csv
import gzip
import hashlib
import json
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlparse

import httpx
from lxml import html as lhtml

from councils import authority
from councils import committees as committee_kinds
from councils.config import STATIC_DIR, Settings
from councils.parse.minutes import to_text
from councils.reference import lists
from councils.registry import Council, councils, mayor_on
from councils.sources import cmis, coins, documents, robots

log = logging.getLogger(__name__)

# "One moment, please..." is the title of the bot check Tees Valley's site served to a development machine on
# 16 December 2026, with 200: it was kept as the meetings page, and read as one listing no meetings
_REFUSAL = re.compile(r"has been blocked|request rejected|connection denied by geolocation|_Incapsula_Resource|"
                      r"<title>\s*(?:access denied|just a moment|attention required|one moment,? please)|cf-chl-|captcha",
                      re.I)


class SiteError(RuntimeError):
    pass


class Refused(SiteError):
    """The site refused the request (401, 403, 429 or a bot check). Not retried, and never worked around."""


# Configuration

@dataclass(frozen=True)
class Committee:
    gss: str
    id: int                 # its position among the authority's committees in the file, from 1
    title: str
    layout: str             # "sections", "listing", "filtered", "pages", "calendar", "documents", "table",
                            # "sharepoint", "docsets", "feeds", "public-minutes" or "packs"
    pages: tuple[str, ...]
    # "documents": a pattern its documents' addresses match, where a page lists others' too. "docsets": the
    # committee's names on the site's search form, joined by "|". "listing", "filtered" and "packs": a pattern its meetings'
    # links fit, by text then address ("^(?!.*cancelled)"), in place of the committee's title. "table": a pattern
    # the meeting's name fits. "calendar": another body's feed, a space, and a pattern: the committee's minutes on
    # that body's meeting pages. "feeds": the committee's references in the service ("CNL"), joined by "|".
    # "public-minutes": the council's Public Minutes site, for links to its meetings
    match: str = ""


@lru_cache(maxsize=1)
def sites() -> dict[str, list[Committee]]:
    """The committees read from each authority's own website, by authority (data_static/document_sites.csv)."""
    out: dict[str, list[Committee]] = {}
    with open(STATIC_DIR / "document_sites.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            own = out.setdefault(r["gss"], [])
            own.append(Committee(r["gss"], len(own) + 1, r["committee_title"], r["layout"],
                                 tuple(r["pages"].split()), (r.get("match") or "").strip()))
    return out


# Dates

_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?" \
         r"|nov(?:ember)?|dec(?:ember)?)"
_WEEKDAY = r"(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day,?\s+)?"
_DAY_MONTH_YEAR = re.compile(rf"(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH})\.?,?\s+(\d{{4}})", re.I)
_TIME_FIRST = r"(?:\d{1,2}(?:[.:]\d\d)?\s*[ap]\.?m\.?\s*[|,\-–]?\s*)?"         # "9.30 am | " before the date
_LEADING_DATE = re.compile(rf"^\s*{_TIME_FIRST}{_WEEKDAY}(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH})\.?,?\s+(\d{{4}})\b",
                           re.I)
# a date that is the whole of the text, with the year in two figures ("29 Oct 26"): only whole, since two figures
# after a month could be anything in a longer text
_SHORT_YEAR = re.compile(rf"^\s*{_WEEKDAY}(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH})\.?,?\s+(\d\d)\s*$", re.I)
_ISO_DOTTED = re.compile(r"\b(20\d\d)[.\-/](\d{1,2})[.\-/](\d{1,2})\b")
_DAY_SLASHED = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(20\d\d)\b")


def _month(word: str) -> int:
    w = word.lower().rstrip(".")
    return documents.MONTHS.get(w) or documents.MONTHS[w[:3]]


def leading_date(text: str) -> date | None:
    """A date at the start of a heading: "31st July 2026", "28 September 2026 @ 2.30pm", "Friday 28th June 2019",
    after the time of the meeting ("9.30 am | Thursday 1st February 2024 | Kilncraigs": Clackmannanshire); or the
    whole of it, with the year in two figures ("29 Oct 26", in a table of meetings: East Ayrshire)."""
    m = _LEADING_DATE.match(text)
    short = None if m else _SHORT_YEAR.match(text)
    if not m and not short:
        return None
    with contextlib.suppress(ValueError, KeyError):
        if short:
            # this century's, unless that is more than a year ahead ("16 Dec 99" is 1999: East Ayrshire's list
            # goes back to 1995)
            year = 2000 + int(short.group(3))
            return date(year if year <= date.today().year + 1 else year - 100, _month(short.group(2)),
                        int(short.group(1)))
        return date(int(m.group(3)), _month(m.group(2)), int(m.group(1)))
    return None


def text_date(text: str) -> date | None:
    """The first date written in a link's text: "Cumbria Combined Authority Board: 17 July 2026",
    "2025.09.26 - Executive Board", "Full Council 15/10/2026" (day first, as East Cambridgeshire's list writes it),
    "the_cabinet_minutes_18_november_2025" (words joined by underscores, as East Riding's list writes them)."""
    text = text.replace("_", " ")
    found = []
    for m in _DAY_MONTH_YEAR.finditer(text):
        with contextlib.suppress(ValueError, KeyError):
            found.append((m.start(), date(int(m.group(3)), _month(m.group(2)), int(m.group(1)))))
    for m in _ISO_DOTTED.finditer(text):
        with contextlib.suppress(ValueError):
            found.append((m.start(), date(int(m.group(1)), int(m.group(2)), int(m.group(3)))))
    for m in _DAY_SLASHED.finditer(text):
        with contextlib.suppress(ValueError):
            found.append((m.start(), date(int(m.group(3)), int(m.group(2)), int(m.group(1)))))
    return min(found)[1] if found else None


def _words_dates(t: str) -> set[date]:
    """Dates in a link's text or a file's name: "25th Sept 2026", "18.06.25", "280619" (day, month, year),
    "260928_Board-Minutes" (year, month, day: Hampshire and the Solent's)."""
    out: set[date] = set()
    # as written but for its underscores and pluses, for a date whose parts are joined by them or by hyphens
    # ("council_minutes_06_07_2020", "Council_Minutes-04-09-2023": Newry, Mourne and Down; "MM+27+10+2026",
    # Lisburn and Castlereagh)
    out |= documents.dates_in(re.sub(r"[_+]+", "-", t))
    t = re.sub(r"[-_+]+", " ", t)
    out |= documents.dates_in(t)
    for run in re.findall(r"(?<!\d)(\d{6})(?!\d)", t):      # also year, month, day
        with contextlib.suppress(ValueError):
            out.add(date(2000 + int(run[:2]), int(run[2:4]), int(run[4:])))
    # and two figures each, year first, where they start the name: "25-09-29-Minutes.pdf" (Vale of Glamorgan), read
    # both ways as six are. Elsewhere in a name they are a reference or a date the other way round
    # ("doc31532_20050113_cab_13_01_05_minute": Wyre Forest; "7r20-10-25_CRPG_Mins": Mid and East Antrim)
    for y, m, d in re.findall(r"^\s*(\d\d) (\d\d) (\d\d)(?![\d.])", t):
        with contextlib.suppress(ValueError):
            out.add(date(2000 + int(y), int(m), int(d)))
    # day, month and year apart by spaces: "07 Minute IC 28 10 2026" (Inverclyde)
    for d, m, y in re.findall(r"(?<![\d.])(\d{1,2}) +(\d{1,2}) +(20\d\d)(?![\d.])", t):
        with contextlib.suppress(ValueError):
            out.add(date(int(y), int(m), int(d)))
    for m in _ISO_DOTTED.finditer(t.replace(" ", ".")):
        with contextlib.suppress(ValueError):
            out.add(date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
    # a year more than one ahead is no meeting's: Mid and East Antrim's site puts two characters of its own before a
    # file's name, which can run into a date ("2515.06.26_CRPG_Mins")
    return {d for d in out if d.year <= date.today().year + 1}


def _file_name(url: str) -> str:
    """The name of a document's file (``file_name``) without its ".pdf" or ".docx"."""
    return re.sub(r"\.(?:pdf|docx?)$", "", file_name(url), flags=re.I)


def document_dates(label: str, url: str) -> set[date]:
    """Dates in a document's link text and file name (``_words_dates``); where its file's name has none, those in
    the name of the folder it is in ("/Cabinet/2026/26-01-08/Minutes.pdf": Vale of Glamorgan)."""
    own = _words_dates(_file_name(url))
    if not own:
        folders = unquote(urlparse(url).path).rsplit("/", 2)
        own = _words_dates(folders[-2]) if len(folders) == 3 else set()
    return _words_dates(label) | own


# Pages

@dataclass(frozen=True)
class Document:
    label: str
    url: str


@dataclass
class Meeting:
    date: date
    url: str                                   # the page it is listed on, or its own page
    documents: list[Document] = field(default_factory=list)
    text: str = ""                             # its own page as text, where the page is the minutes ("pages")
    # another body's meeting, whose page carries this committee's minutes: read for them, never stored as a meeting
    elsewhere: bool = False


def _doc(text: str):
    return lhtml.fromstring(text or "<html></html>")


def _content(doc):
    """The page's own content: its <main>, without navigation, headers, footers and scripts. A header inside an
    <article> is the article's own, and kept (The Events Calendar's lists put each meeting's link in one)."""
    for bad in doc.xpath("//script|//style|//noscript|//nav|//header[not(ancestor::article)]|//footer"):
        bad.drop_tree()
    main = doc.xpath("//main") or doc.xpath('//*[@id="main" or @id="content" or @role="main"]')
    return main[0] if main else (doc.body if doc.body is not None else doc)


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()


# a file's name ends its address, or, on two systems, comes before the end: Kentico serves "...-2026.pdf.aspx"
# (Antrim and Newtownabbey), and Liferay ".../MM+27+10+2026++Ratified+Minutes.pdf/aa387b76-d038-..." (Lisburn and
# Castlereagh)
_DOCUMENT = re.compile(r"\.(?:pdf|docx?)(?:\.aspx)?(?:/[^/.?]+)?(?:$|\?)|/downloads/file/|/download/", re.I)
_FILE = re.compile(r"\.(?:pdf|docx?)(?:\.aspx)?$", re.I)


def is_document(href: str) -> bool:
    # the address unquoted: Newry, Mourne and Down writes the dot itself as "%2E" ("...%2D06%2D01%2Epdf")
    href = viewed(href)
    return bool(_DOCUMENT.search(unquote(urlparse(href).path) + ("?" if urlparse(href).query else "")))


def file_name(url: str) -> str:
    """The name of the file a document's address serves: the last part of the address, or the last part that names
    a PDF or Word file (Liferay's, above), without the ".aspx" Kentico adds."""
    parts = [unquote(p) for p in urlparse(url).path.split("/")]
    named = [p for p in parts if _FILE.search(p)]
    return re.sub(r"\.aspx$", "", named[-1] if named else parts[-1], flags=re.I)


_VIEWER = re.compile(r"(?:^|&)(?:f|file|url)=(https?(?::|%3A)[^&#]+)", re.I)


def viewed(url: str) -> str:
    """The document itself, where a link opens it in a viewer that is given its address
    ("https://docs.east-ayrshire.gov.uk/r?f=http://docs.east-ayrshire.gov.uk/.../Council%20-%2029%20October%202026.pdf":
    East Ayrshire's PDF viewer, which is a page, not the document); any other link as it is."""
    m = _VIEWER.search(urlparse(url).query)
    if not m:
        return url
    target = m.group(1)
    if re.match(r"https?%3A", target, re.I):
        target = unquote(target)
    return target if _DOCUMENT.search(unquote(urlparse(target).path)) else url


# a link's text that gives the file's kind and size ("Minutes - Council 1 December 2026 (pdf 156kb)", "(PDF, 1.14MB)"):
# a document whatever its address, which may be a page that redirects to the file ("/council-1-december-2026-minutes",
# Stafford)
_SIZED = re.compile(r"\(\s*(?:pdf|word|docx?)\b[\s,.a-z]{0,8}?[\d.]+\s*[kmg]b\s*\)", re.I)


def _label(a) -> str:
    """A link's text without its size ("(PDF, 1.14MB)", "(3.03mb)")."""
    return re.sub(r"\(\s*(?:pdf|word|docx?)?,?\s*[\d.]+\s*[kmg]b\s*\)", "", _clean(a.text_content()), flags=re.I).strip()


def parse_sections(text: str, page_url: str) -> list[Meeting]:
    """Meetings under dated headings on a page, or in the dated cells of a table of meetings, each with the document
    links that follow it."""
    root = _content(_doc(text))
    out: list[Meeting] = []
    current: Meeting | None = None
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        if el.tag == "a":
            href = el.get("href") or ""
            if current is not None and href and is_document(href):
                url = viewed(urljoin(page_url, href))
                if all(d.url != url for d in current.documents):
                    current.documents.append(Document(_label(el), url))
            continue
        if el.tag not in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "strong", "b", "dt", "summary", "button", "td", "th"):
            continue
        if el.xpath("ancestor::a"):
            continue
        words = _clean(el.text_content())
        d = leading_date(words)
        if d is None or (el.tag in ("p", "dt") and len(words) > 240) or (el.tag in ("td", "th") and len(words) > 60):
            continue
        if current is None or current.date != d:
            current = next((m for m in out if m.date == d), None)
            if current is None:
                current = Meeting(d, page_url)
                out.append(current)
    return out


def _key(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower().replace("&", " and ")).split())


_SPRIG_PAGE = re.compile(r"""\bs-val:page=["'](\d+)["']""")


def _with_page(url: str, n: int) -> str:
    """The list's address for its page ``n``: the same address with ``page`` set."""
    u = urlparse(url)
    query = [kv for kv in u.query.split("&") if kv and not kv.startswith("page=")] + [f"page={n}"]
    return u._replace(query="&".join(query)).geturl()


_WP_PAGE = re.compile(r"/page/\d+/?$")
_ADDRESS_DATE = re.compile(r"^(\d\d)-(\d\d)-(\d\d)(?!\d)")


def _links_beside(block, a) -> bool:
    """Whether ``block`` links to another page beside the one ``a`` links to, in the same folder."""
    href = (a.get("href") or "").split("#")[0]
    parent = href.rsplit("/", 1)[0] + "/"
    return bool({x.get("href") for x in block.iter("a") if (x.get("href") or "").startswith(parent)} - {href})


def _own_block(a):
    """The nearest of a link's enclosing elements, a few levels up, with a ``<time>`` in it: only if it holds one
    ``<time>`` and no link to another page beside the link's own, so that the date is the link's (Jadu's meeting
    search, Inverclyde: a row of ``<div>``s, the date in one and the link in another, 17 December 2026)."""
    href = (a.get("href") or "").split("#")[0]
    parent = href.rsplit("/", 1)[0] + "/"
    for n, block in enumerate(a.iterancestors()):
        if n >= 6:
            return None
        times = list(block.iter("time"))
        if not times:
            continue
        others = {x.get("href") for x in block.iter("a") if (x.get("href") or "").startswith(parent)} - {href}
        return block if len(times) == 1 and not others else None
    return None


def _listed_date(a) -> date | None:
    """The date of a link on a list already narrowed to one committee whose text gives none: the date in the
    ``<time datetime>`` of the list item it is in (The Events Calendar's lists, North East Lincolnshire) or of the
    block it is the only link of (``_own_block``), the
    one its address starts its last part with, year first ("/2025/25-12-01.aspx": Vale of Glamorgan), or the date its
    address's last part is ("/cabinet/8-september-2026": East Lothian)."""
    item = next((x for x in a.iterancestors() if x.tag in ("article", "li", "tr")), None)
    if item is not None and _links_beside(item, a):
        item = None         # a list item that holds every row of the list is no row's own (Inverclyde)
    if item is not None:
        for t in item.iter("time"):
            with contextlib.suppress(ValueError):
                return date.fromisoformat((t.get("datetime") or "")[:10])
    elif (block := _own_block(a)) is not None:
        with contextlib.suppress(ValueError):
            return date.fromisoformat((next(block.iter("time")).get("datetime") or "")[:10])
    last = unquote(urlparse(a.get("href") or "").path.rstrip("/").rsplit("/", 1)[-1])
    m = _ADDRESS_DATE.match(last)
    if m:
        with contextlib.suppress(ValueError):
            return date(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if re.fullmatch(r"\d{4}-\d\d-\d\d", last):          # ".../council/2026-12-07" (East Staffordshire)
        with contextlib.suppress(ValueError):
            return date.fromisoformat(last)
    # LocalGov Drupal names a meeting's page after its date: ".../cabinet/8-september-2026" (East Lothian)
    return text_date(re.sub(r"[-_]+", " ", last)) if re.fullmatch(r"\d{1,2}[-_][a-z]+[-_]\d{4}", last, re.I) else None


def parse_listing(text: str, page_url: str, committee: str, filtered: bool = False, match: str = ""
                  ) -> tuple[list[tuple[date, str]], list[str]]:
    """(meetings as (date, page), further pages of the list) on a page listing a committee's meetings: links whose
    text names the committee and a date; and the list's other pages ("?page=1", Liferay's "?delta=60&start=2",
    WordPress's "/page/2/") and council years ("2025/26"). A link without a date in a table's row takes the date written in its row
    (Lisburn and Castlereagh: "Full Council" beside "Tuesday, 27 October 2026").

    ``filtered``: the list's address already asks for this committee alone ("?category=67106"), so every link with
    a date in its text is one of its meetings, whatever it is called ("The Annual Meeting", "Special Council Meeting
    Thursday 17 September 2026": Causeway Coast and Glens); a link whose text has no date takes its list item's
    or its address's (``_listed_date``). A pager that changes the page by script and links nowhere (Craft CMS's
    Sprig: ``s-val:page="3"``) is followed by setting ``page`` in the list's own address.

    ``match``: where the list holds every committee's papers, a pattern the committee's own links fit, by address or
    text, in place of its name (East Riding: "entry=the_cabinet_minutes_18_november_2025")."""
    doc = _doc(text)
    here = urlparse(page_url)
    meetings, more = [], []
    last = max((int(n) for n in _SPRIG_PAGE.findall(text)), default=1)
    more += [_with_page(page_url, n) for n in range(2, min(last, 60) + 1)]
    base = _WP_PAGE.sub("", here.path.rstrip("/") + "/").rstrip("/")
    for a in doc.iter("a"):            # the list's pager is often in a <nav>, so the whole page is read first
        url = urljoin(page_url, a.get("href") or "").split("#")[0]
        u = urlparse(url)
        if u.netloc.lower() != here.netloc.lower():
            continue
        if (u.path.rstrip("/") == here.path.rstrip("/")
                and re.search(r"(?:^|&)(?:page|start)=\d+(?:&|$)", u.query) and not re.search(r"(?:^|&)f(?:%5B|\[)", u.query)):
            more.append(url)
        elif _WP_PAGE.search(u.path.rstrip("/") + "/") and _WP_PAGE.sub("", u.path.rstrip("/") + "/").rstrip("/") == base \
                and u.query == here.query:
            more.append(url)        # WordPress's pager: ".../list/page/2/?eventDisplay=past"
    for a in _content(doc).iter("a"):
        href = a.get("href") or ""
        if not href or href.startswith(("#", "mailto:")):
            continue
        url = urljoin(page_url, href)
        u = urlparse(url)
        if u.netloc.lower() != here.netloc.lower() or is_document(url):
            continue
        words = _clean(a.text_content())
        d = text_date(words)
        if d is None and filtered:
            d = _listed_date(a)
        elif d is None and (row := a.xpath("ancestor::tr[1]")):
            d = text_date(_clean(row[0].text_content()))
        # the text first, so that a pattern can be anchored to it
        ours = re.search(match, f"{words} {unquote(url)}", re.I) if match else filtered or _key(committee) in _key(words)
        if d and ours and url.split("#")[0] != page_url.split("#")[0]:
            meetings.append((d, url.split("#")[0]))
        elif re.fullmatch(r"(?:19|20)\d\d\s*/\s*\d\d", words):
            more.append(url.split("#")[0])
    return meetings, list(dict.fromkeys(more))


def parse_calendar(text: str) -> list[tuple[date, str]]:
    """The meetings in an iCalendar feed of a committee's meetings, as (date, page): each event's start and its
    address, the meeting's own page (Orkney's calendars, which its pages draw by script and which link nowhere)."""
    text = re.sub(r"\r?\n[ \t]", "", text)                 # a long line is folded onto the next
    out = []
    for event in re.findall(r"^BEGIN:VEVENT\s*$(.*?)^END:VEVENT", text, re.M | re.S):
        start = re.search(r"^DTSTART[^:\r\n]*:(\d{4})(\d\d)(\d\d)", event, re.M)
        url = re.search(r"^URL[^:\r\n]*:(https?://\S+)", event, re.M)
        if start and url:
            with contextlib.suppress(ValueError):
                out.append((date(int(start[1]), int(start[2]), int(start[3])), url[1]))
    return out


_EARLIEST = date(2010, 1, 1)        # no page read here lists minutes older than this as a meeting to load


def parse_documents(text: str, page_url: str, match: str = "") -> list[Meeting]:
    """The meetings on a page that lists a committee's minutes as documents: each document titled as minutes that
    carries one date, in its link or its file's name, is the minutes of the meeting on that date. ``match`` keeps
    only the documents whose address it fits, where the page lists other committees' minutes too."""
    return dated_minutes(parse_meeting_page(text, page_url), page_url, match)


def dated_minutes(docs: list[Document], page_url: str, match: str = "") -> list[Meeting]:
    """The meetings that a list of documents gives (``parse_documents``)."""
    found: dict[date, Meeting] = {}
    for doc in docs:
        if not is_minutes(doc) or (match and not re.search(match, unquote(doc.url), re.I)):
            continue
        # six figures can be read two ways ("070621": 7 June 2021, or 21 June 2007): only a date a meeting on
        # these pages could have is kept, and a document still left with two is not taken
        dates = {d for d in document_dates(doc.label, doc.url) if _EARLIEST <= d <= date.today()}
        if len(dates) == 1:
            d = next(iter(dates))
            found.setdefault(d, Meeting(d, page_url)).documents.append(doc)
    return sorted(found.values(), key=lambda m: m.date)


def parse_table(text: str, page_url: str, committee: str, match: str = "") -> list[Meeting]:
    """The committee's meetings in a table of every committee's meetings, a row each: a cell with the date ("23
    November 2026"), a cell with the meeting's name ("Full Council (special)"), and the meeting's documents in the
    row (Mid and East Antrim). A row is the committee's where a cell's text names it, or, with ``match``, where a
    cell's text fits that pattern ("^(?:Full Council|Annual Meeting)\b")."""
    found: dict[date, Meeting] = {}
    for tr in _content(_doc(text)).iter("tr"):
        cells = [_clean(c.text_content()) for c in tr if c.tag in ("td", "th")]
        d = next((text_date(c) for c in cells if len(c) <= 40 and text_date(c)), None)
        named = any(re.search(match, c, re.I) if match else _key(committee) in _key(c) for c in cells)
        if d is None or not named:
            continue
        meeting = found.setdefault(d, Meeting(d, page_url))
        for a in tr.iter("a"):
            href = a.get("href") or ""
            if href and is_document(href):
                url = urljoin(page_url, href)
                if all(x.url != url for x in meeting.documents):
                    meeting.documents.append(Document(_label(a), url))
    return sorted(found.values(), key=lambda m: m.date)


# A SharePoint folder shared by a link ("sharepoint": Mole Valley)

_LIST_DATA = "g_listData = "


def sharepoint_folder(text: str) -> dict | None:
    """What a SharePoint library's page for a folder lists (its script's ``g_listData``): None if the page has no
    list, as when SharePoint asks the visitor to sign in."""
    at = text.find(_LIST_DATA)
    if at < 0:
        return None
    with contextlib.suppress(ValueError):
        data, _ = json.JSONDecoder().raw_decode(text, at + len(_LIST_DATA))
        if isinstance(data, dict) and isinstance(data.get("ListData", {}).get("Row"), list):
            return data
    return None


def sharepoint_entries(data: dict, link: str) -> tuple[list[tuple[str, str]], list[Document]]:
    """(its folders as (name, page), its files as documents) in a folder's list. A folder's page is the library's
    page with the folder's path as ``id``; a file's address is its path on the site."""
    u = urlparse(link)
    site = f"{u.scheme}://{u.netloc}"
    library = data.get("listUrlDir") or quote(data.get("ListUrl") or "")
    folders, files = [], []
    for row in data["ListData"]["Row"]:
        name, ref = row.get("FileLeafRef") or "", row.get("FileRef") or ""
        if not name or not ref.startswith("/"):
            continue
        if str(row.get("FSObjType")) == "1":
            folders.append((name, f"{site}{library}/Forms/AllItems.aspx?id={quote(ref, safe='')}"))
        else:
            files.append(Document(name, site + quote(ref)))
    return folders, files


def _council_years(name: str) -> list[int]:
    """The years a folder is named for: "2025 - 2026", "2026-2027", "2024"."""
    return [int(y) for y in re.findall(r"(?<!\d)((?:19|20)\d\d)(?!\d)", name)]


_DAY_MONTH = re.compile(rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH})\b", re.I)


def _in_council_year(names: list[str], years: list[int]) -> date | None:
    """The date of a day and month written without a year ("Minutes - 2nd December.pdf", in a folder "4) 2 December"),
    in a folder named for a council year, which runs from May: "2025 - 2026" holds 2 December 2025 and 17 February
    2026."""
    for name in names:
        for m in _DAY_MONTH.finditer(name):
            with contextlib.suppress(ValueError, KeyError):
                month = _month(m.group(2))
                return date(years[0] if month >= 5 or len(years) == 1 else years[-1], month, int(m.group(1)))
    return None


def sharepoint_documents(client: Client, link: str, start: date) -> list[Document]:
    """Every document in a shared SharePoint folder and its folders, three deep (Mole Valley's: the committee, its
    council years, "2025 - 2026", and a folder for each meeting, "3) 14 October"). The link is asked for at every
    load, since visiting it is what lets SharePoint serve the folders and files it shares to anyone; a folder named
    for years all before ``start`` is not opened. A folder named for no year before this one is asked for again if
    over a day old, and an older year's folders are kept as they were."""
    data = sharepoint_folder(client.page(link, max_age_days=0))
    if data is None:
        raise SiteError(f"{client.authority}: the shared folder lists nothing: {link}")
    out: list[Document] = []
    todo: list[tuple[dict, int, bool, list[int], str]] = [(data, 1, True, [], "")]
    while todo:
        data, depth, recent, years, here = todo.pop(0)
        if data["ListData"].get("NextHref"):
            log.warning("%s: a SharePoint folder lists more than one page; only its first is read: %s",
                        client.authority, data.get("rootFolder"))
        folders, files = sharepoint_entries(data, link)
        for doc in files:
            # a file named with a day and month but no year takes the year from its council year's folder
            d = None if _words_dates(_file_name(doc.url)) or not years else \
                _in_council_year([doc.label, here], years)
            out.append(Document(f"{doc.label} ({d.day} {d:%B %Y})", doc.url) if d else doc)
        if depth >= 3:
            continue
        for name, url in folders:
            named = _council_years(name)
            if named and max(named) < start.year:
                continue
            current = recent and (not named or max(named) >= date.today().year)
            text = client.page(url, max_age_days=0.9 if current else None)
            inner = sharepoint_folder(text)
            if inner is None:
                with contextlib.suppress(OSError):
                    client._path("pages", url, ".html").unlink()       # not a folder's list: never kept
                raise SiteError(f"{client.authority}: SharePoint served no list for the folder: {url}")
            todo.append((inner, depth + 1, current, named or years, name))
    return out


# Suffolk County Council's committee minutes site ("docsets")

_POSTBACK = re.compile(r"__doPostBack\('([^']+)'")
_DOCSET = "#docset="          # a document's address here: its meeting's page, then the document's title
_TITLE_DATE = re.compile(r"\((\d{1,2})[/-](\d{1,2})[/-](\d{4})\)")


def form_fields(text: str) -> dict[str, str]:
    """The fields a page's form would send as it stands: its hidden fields, and its text boxes and lists with
    nothing chosen."""
    doc = _doc(text)
    out = {i.get("name"): i.get("value") or "" for i in doc.iter("input")
           if i.get("name") and (i.get("type") or "text").lower() in ("hidden", "text")}
    out |= {s.get("name"): "" for s in doc.iter("select") if s.get("name")}
    return out


def docset_entry(entry: str) -> tuple[str, str, str]:
    """(the committee to choose on the form, the words to search titles for, the committee whose rows are kept) for
    one entry of a committee's ``match``: "County Council" chooses that committee; "title:Cabinet=The Cabinet"
    searches titles for "Cabinet" and keeps The Cabinet's rows. The second form is for a committee the form can't
    be asked for: the site answers "Please select a Committee" when The Cabinet is chosen (November 2026)."""
    entry = entry.strip()
    if entry.lower().startswith("title:"):
        words, _, keep = entry[6:].partition("=")
        return "", words.strip(), keep.strip()
    return entry, "", entry


def docset_search(text: str, committee: str = "", title: str = "") -> dict[str, str] | None:
    """The search form's fields, filled in for minutes: a committee's (None if the form doesn't list it), or those
    with ``title`` in their titles. The committee is sent as the form writes it."""
    fields = form_fields(text)
    doc = _doc(text)
    chosen = {}
    box = next((i.get("name") for i in doc.iter("input") if (i.get("name") or "").endswith("txtIDSearch")), None)
    if title and box:
        chosen[box] = title
    for name, wanted in ((("ddlCommittee", committee),) if committee else ()) + (("ddlDocType", "Minutes"),):
        select = next((s for s in doc.iter("select") if (s.get("name") or "").endswith(name)), None)
        option = next((o for o in (select.iter("option") if select is not None else [])
                       if _clean(o.text_content()).lower() == wanted.lower()), None)
        if option is None:
            return None
        chosen[select.get("name")] = option.get("value") if option.get("value") is not None else option.text or ""
    button = next((i.get("name") for i in doc.iter("input") if (i.get("name") or "").endswith("btnSearch")), None)
    return fields | chosen | ({button: "Search"} if button else {})


def parse_docset_results(text: str, page_url: str, committee: str = "") -> list[Meeting]:
    """The meetings in the search's table of minutes: a row for each document, with its title, its kind and its
    meeting's title, which gives the date. The meeting's own page is ``DocSetPage.aspx?MeetingTitle=`` and the
    folder the document is filed in ("(16-07-2026), County Council"). With ``committee``, only that committee's
    rows are kept."""
    doc = _doc(text)
    found: dict[tuple[date, str], Meeting] = {}
    for table in doc.iter("table"):
        rows = [[_clean(c.text_content()) for c in tr if c.tag in ("td", "th")] for tr in table.iter("tr")]
        head = next((r for r in rows if "Meeting Title" in r and "Document Type" in r and "Title" in r), None)
        if not head:
            continue
        col = {name: head.index(name) for name in ("Title", "Document Type", "Meeting Title", "ServerRelativeUrl",
                                                    "Committee") if name in head}
        for r in rows:
            if len(r) != len(head) or r is head or r[col["Document Type"]].lower() != "minutes":
                continue
            if committee and "Committee" in col and r[col["Committee"]].lower() != committee.lower():
                continue
            m = _TITLE_DATE.search(r[col["Meeting Title"]])
            folder = re.search(r"/Documents/([^/]+)/", r[col.get("ServerRelativeUrl", 0)])
            if not m or not folder or not r[col["Title"]]:
                continue
            with contextlib.suppress(ValueError):
                d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                url = urljoin(page_url, "DocSetPage.aspx?MeetingTitle=" + quote(folder.group(1)))
                meeting = found.setdefault((d, url), Meeting(d, url))
                document = Document(r[col["Title"]], url + _DOCSET + quote(r[col["Title"]]))
                if all(x.url != document.url for x in meeting.documents):
                    meeting.documents.append(document)
    return sorted(found.values(), key=lambda m: m.date)


def docset_target(text: str, title: str) -> str | None:
    """On a meeting's page, the link that serves the document of that title: what its form is posted with."""
    for a in _doc(text).iter("a"):
        m = _POSTBACK.search(a.get("href") or "")
        if m and _clean(a.text_content()) == title:
            return m.group(1)
    return None


# Amber Valley's committee documents service ("feeds")

_FEEDS = "#feeds"     # a document's address here: the service's StreamCommitteeDoc, with the document's id and committee


def _json(text: str) -> list[dict]:
    """A list the service answered, bare or wrapped as ASP.NET's web services wrap it ({"d": [...]})."""
    try:
        data = json.loads(text)
    except ValueError as e:
        raise SiteError(f"the service didn't answer in JSON: {text[:80]!r}") from e
    if isinstance(data, dict):
        data = data.get("d", [])
    return [x for x in data if isinstance(x, dict)] if isinstance(data, list) else []


def feeds_meetings(text: str) -> list[tuple[date, str]]:
    """(date, the meeting's reference) for each meeting in the answer to GetMeetingsByCommitteeRef
    ([{"meetingRef": "2503", "meetingDate": "2026-09-23T00:00:00", ...}]), oldest first."""
    out = []
    for x in _json(text):
        m = re.match(r"(\d{4})-(\d\d)-(\d\d)", str(x.get("meetingDate") or ""))
        ref = str(x.get("meetingRef") or "").strip()
        if m and ref:
            with contextlib.suppress(ValueError):
                out.append((date(int(m.group(1)), int(m.group(2)), int(m.group(3))), ref))
    return sorted(out)


def feeds_documents(text: str, service: str, committee: str) -> list[Document]:
    """The documents in the answer to GetCommitteeDocs, each under its title, but those marked confidential, which
    the service serves only to those signed in. A document's address is the service's StreamCommitteeDoc with the
    document's id and committee, which the site's own form posts to fetch it (``Client.document``)."""
    out = []
    for x in _json(text):
        doc_id, title = str(x.get("docId") or "").strip(), _clean(str(x.get("documentTitle") or ""))
        if not doc_id or not title or x.get("confidential"):
            continue
        query = urlencode({"docId": doc_id, "committeeRef": str(x.get("committeeRef") or committee)})
        out.append(Document(title, f"{service}/StreamCommitteeDoc?{query}{_FEEDS}"))
    return out


def feeds_form(url: str) -> tuple[str, dict[str, str]]:
    """(where to post, the fields) to fetch a "feeds" document: the fields of the site's own form for it, with no
    one signed in."""
    u = urlparse(url.removesuffix(_FEEDS))
    q = dict(parse_qsl(u.query))
    return u._replace(query="").geturl(), {"docId": q.get("docId", ""), "uniqueToken": "", "authUserName": "",
                                           "committeeRef": q.get("committeeRef", "")}


# Public Minutes: the list of a committee's meetings its pages ask its supplier's service for
_PUBLIC_MINUTES = re.compile(r"^(?P<service>https?://[^?#]+/face)/getMeetings/(?P<key>[0-9a-f]+)/[0-9a-f]+/", re.I)


def public_minutes_meetings(text: str, list_url: str, site: str = "") -> list[Meeting]:
    """A "public-minutes" committee's meetings from its list (``getMeetings``), each with its published minutes as a
    document, under the meeting's title and date ("Minutes of Full Council Meeting (Officers), 26 October 2026"),
    and linked to its page on the council's Public Minutes ``site``. Meetings the service marks as not public are
    left out."""
    m = _PUBLIC_MINUTES.match(list_url)
    if not m:
        raise SiteError(f"not a Public Minutes list of meetings: {list_url}")
    try:
        rows = json.loads(text)
    except ValueError as e:
        raise SiteError(f"the list of meetings isn't JSON: {list_url}") from e
    out = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or str(r.get("publicStatus")) != "1":
            continue
        try:
            d = date.fromisoformat(str(r.get("date") or "")[:10])
        except ValueError:
            continue
        key = str(r.get("meetingKey") or "")
        link = f"{site.rstrip('/')}/#{key}" if site and key else list_url
        docs = []
        minute = str(r.get("publicMinuteID") or "")
        if r.get("publicMinutes") and minute.isdigit():
            title = _clean(str(r.get("title") or r.get("committeeName") or ""))
            docs.append(Document(f"Minutes of {title}, {d.day} {d:%B %Y}",
                                 f"{m['service']}/getDocument/{m['key']}/{minute}/pdf"))
        out.append(Meeting(d, link, docs))
    return out


def page_text(text: str) -> str:
    """A meeting's own page as text, one paragraph to a line, without the site's navigation: the minutes, where a
    council writes them on the page (Dundee)."""
    root = _content(_doc(text))
    for bad in root.xpath('.//*[contains(@class, "breadcrumb") or @aria-label="Breadcrumb" or @role="navigation"]'):
        bad.drop_tree()
    return to_text(lhtml.tostring(root, encoding="unicode"))


def _document_link(a, page_url: str) -> str | None:
    """The address of the document a link on a meeting's page gives: its own address, or the document's address in
    an attribute the page's script downloads from (East Riding: ``data-asset-directory-download``), or an address
    below the meeting's own page, which is a WordPress attachment's and leads to its file (North East
    Lincolnshire: ".../meetings/council-24/3-minutes-council-24th-september-2026/"). A link whose text gives a file's
    kind and size ("(pdf 156kb)") is a document wherever it leads, and a link that opens a document in a viewer is
    the document's (``viewed``). A link holding two documents' addresses run together (Comhairle nan Eilean Siar's
    "...Minute-...-24-September-2025.pdfhttps://cms.cne-siar.gov.uk/...", 17 December 2026) is taken as the first."""
    href = a.get("href") or ""
    if (doubled := re.match(r"(https?://\S+?\.(?:pdf|docx?))(?=https?://)", href, re.I)):
        href = doubled.group(1)
    if href and not href.startswith(("#", "mailto:")) and (is_document(href) or _SIZED.search(_clean(a.text_content()))):
        return viewed(urljoin(page_url, href))
    for name, value in a.attrib.items():
        if name.startswith("data-") and "download" in name and value and is_document(value):
            return urljoin(page_url, value)
    if href and not href.startswith(("#", "mailto:")):
        here, u = urlparse(page_url), urlparse(urljoin(page_url, href))
        own = here.path.rstrip("/") + "/"
        if (u.netloc.lower() == here.netloc.lower() and not u.query and own.count("/") > 2
                and u.path.startswith(own) and u.path.rstrip("/") != own.rstrip("/")):
            return u.geturl()
    return None


def parse_meeting_page(text: str, page_url: str) -> list[Document]:
    """The documents linked from a meeting's own page (``_document_link``)."""
    root = _content(_doc(text))
    out: list[Document] = []
    for a in root.iter("a"):
        url = _document_link(a, page_url)
        if url and all(d.url != url for d in out):
            out.append(Document(_label(a), url))
    return out


# Minutes

_MINUTES = re.compile(r"minute|\bmins?\b", re.I)   # also "DraftMinutesFinal", "IC Min 02 10 2025" (Inverclyde)
# a minute book holds the minutes of other committees put to the meeting ("02 PUBLIC Minute Book for 02 10 2025":
# Inverclyde), never the meeting's own
_NOT_MINUTES = re.compile(r"\bminute\s*book\b|\bextract\b|\bappendi|\baction|decision record|\bagenda\b|\bpapers?\b|\bpack\b"
                          r"|development corporation|\bstdc\b|\bmdc\b|\bhdc\b", re.I)
_FINAL = re.compile(r"\b(?:approved|confirmed|final|signed)\b", re.I)
_DRAFT = re.compile(r"\bdraft\b", re.I)
_ANNUAL = re.compile(r"\bagm\b|annual (?:general )?meeting", re.I)
# an extraordinary or special meeting's minutes ("Minutes - Extraordinary Council 14 April 2026",
# "20251112_special_council_minute.pdf")
_EXTRAORDINARY = re.compile(r"(?<![a-z])(?:extraordinary|special)(?![a-z])", re.I)
_ITEM_PAPER = re.compile(r"^\s*(?:agenda\s+)?item\s*\d", re.I)         # "Item 18. Volume of Minutes": a paper for an item
# a link labelled by an item's number ("15. Minutes", "12. Confirmation of Minutes", "10.i Central Safety Committee
# Minutes": Highland), not by a date: never a meeting's own undated minutes
_NUMBERED = re.compile(r"^\s*\d{1,3}(?:\.(?:\d{1,2}|[ivx]{1,4}|[a-z])\b|\.|\))\s*[a-z]", re.I)


_PREVIOUS = re.compile(r"\bminutes?\b.{0,12}\b(?:last|previous)\b", re.I)      # "Minutes of last meeting"
_ITEM_IN_NAME = re.compile(r"\bitem \d", re.I)


def _is_item_paper(doc: Document) -> bool:
    """A paper for an item of business, by its label ("Item 18. Volume of Minutes") or its file's name
    ("261103-CM-Item-6-260923-Planning-Committee-Minutes-Final-Confirmed.pdf")."""
    name = file_name(doc.url).replace("-", " ").replace("_", " ").replace("+", " ")
    return bool(_ITEM_PAPER.match(doc.label) or _ITEM_IN_NAME.search(name))


def is_minutes(doc: Document) -> bool:
    name = file_name(doc.url).replace("-", " ").replace("_", " ").replace("+", " ")
    both = f"{doc.label} {name}"
    return bool(_MINUTES.search(both)) and not _NOT_MINUTES.search(both)


def _rank(doc: Document, own: bool) -> tuple[int, int]:
    name = file_name(doc.url).replace("-", " ").replace("_", " ").replace("+", " ")
    final = bool(_FINAL.search(name) or _FINAL.search(doc.label))
    # a file called "...Final" is final whatever its link says ("Draft HSCCA Board Minutes" -> "...Minutes-Final.pdf")
    draft = bool(_DRAFT.search(name) and not _FINAL.search(name)) or (bool(_DRAFT.search(doc.label)) and not final)
    return (0 if final else 1 if not draft else 2, 0 if own else 1)


# Minutes inside a later meeting's papers pack ("packs": Cannock Chase)

_PACK = re.compile(r"\b(?:full\s+papers|full\s+agenda|agendas?|reports?\s+pack|papers\s+pack)\b", re.I)
# "Minutes of the Meeting of the Council", "Minutes of the Extraordinary Meeting of the Council", or a heading broken
# over lines whose first ends "of the" ("Minutes of the Meeting of the", "Cabinet")
_PACK_MINUTES = re.compile(r"^\s*Minutes\s+of\s+(?:the|an?)\b.*\bmeeting\b", re.I)
# or "MINUTES OF PROCEEDINGS" (to 2025) or "Minutes and Decision Record" (since 2026) on a line of its own, under the
# body's name and over the date (Hartlepool, whose packs are "Download the Agendas and Reports"). Its packs print
# other bodies' minutes so too ("Finance & Corporate Affairs Committee"), so only the council's are read
_PACK_RECORD = re.compile(r"^\s*minutes\s+(?:of\s+proceedings|and\s+decision\s+record)\s*$", re.I)
_PACK_COUNCIL = re.compile(r"^\s*(?:(?:extraordinary|special|annual|budget)\s+)?council\s*$", re.I)
# an extract of minutes printed as a report's appendix, "EXTRACT" over the heading (Hartlepool): part of the minutes
# only, never read
_PACK_EXTRACT = re.compile(r"^\s*extract\s*$", re.I)
_PACK_CLOSED = re.compile(r"^\s*(?:the\s+)?meeting\s+(?:closed|ended|finished|concluded|terminated)\b", re.I)
_PACK_REPORT = re.compile(r"^\s*(?:Item\s+No\.?\s*\d|Report\s+of\s*:)", re.I)   # a report: "Item No. 6.1", "Report of:  Constitution Committee" (Hartlepool)
# a page's footer: the meeting's name and date ("Council 30/09/26"), and the page's number on a line of its own
_PACK_FOOTER = re.compile(r"^\s*(?:[A-Z][\w&,' -]{1,60}\s+\d{1,2}/\d{1,2}/\d{2,4}(?:\s+\d{1,3})?|\d{1,3})\s*$")


def minutes_in_pack(text: str, d: date) -> str:
    """The minutes of the meeting on ``d`` inside a papers pack: each section headed as the minutes of a meeting
    ("Minutes of the Meeting of the Council", of the Cabinet, of an extraordinary or annual meeting) whose date, in
    the next few lines ("On Wednesday 30 September 2026 at 6:00 p.m."), is ``d``, up to the line saying the meeting
    closed, or to the next such heading or the next report ("Item No. 6.1"). A date written without its year is
    taken by its day and month. Two meetings held that day give two sections, joined; the minutes of a meeting's
    exempt business ("Part 2"), printed after its public minutes under the same heading, are left out. A line saying minutes are to be approved ("To approve the Minutes of the meeting held on ...")
    is no heading: it doesn't start with them. Page footers ("Council 30/09/26", "19") are left out. Hartlepool heads
    its council's minutes "COUNCIL", "MINUTES OF PROCEEDINGS" (or "Minutes and Decision Record"), then the date, and
    ends them "The meeting concluded"; a report starts "Report of:". Any heading of minutes, a committee's too, ends
    the section before it, and an "EXTRACT" of minutes printed as an appendix is not read. Empty if none."""
    lines = text.split("\n")

    def body(i: int) -> str:       # the line above a heading, blank lines aside
        return next((ln for ln in reversed(lines[max(0, i - 4):i]) if ln.strip()), "")
    def above(i: int) -> list[str]:  # the lines above a heading, blank lines aside, nearest first
        return [ln for ln in reversed(lines[max(0, i - 6):i]) if ln.strip()]
    # every heading of minutes ends the section before it, whosever minutes it heads (a committee's above its record
    # ends there too, at the line naming the committee); only the council's are read
    bounds = {i: i for i, ln in enumerate(lines) if _PACK_MINUTES.match(ln)}
    bounds |= {i: next((j for j in range(i - 1, max(0, i - 5), -1) if lines[j].strip()), i)
               for i, ln in enumerate(lines) if _PACK_RECORD.match(ln)}
    heads = [i for i in sorted(bounds) if (_PACK_MINUTES.match(lines[i]) or _PACK_COUNCIL.match(body(i)))
             and not any(_PACK_EXTRACT.match(ln) for ln in above(i)[:3])]
    out = []
    for i in heads:
        top = [ln.strip() for ln in lines[i:i + 10] if ln.strip()]
        near = " ".join(top)[:300]
        when = text_date(near)
        if when is None:
            # a date written without its year ("On Wednesday 9 October at 6:00 p.m."): its day and month
            m = _DAY_MONTH.search(near)
            with contextlib.suppress(KeyError):
                if m and (int(m.group(1)), _month(m.group(2))) == (d.day, d.month):
                    when = d
        if when != d or "Part 2" in top[:8]:
            # the minutes of another meeting, or of the meeting's exempt business, printed in the public pack
            # under a heading of their own ("Part 2", "115. Request for Flexible Retirement"), which are not read
            continue
        end = min([b for h, b in bounds.items() if h > i], default=len(lines))
        for j in range(i + 1, end):
            if _PACK_CLOSED.match(lines[j]):
                end = j + 1
                break
            if _PACK_REPORT.match(lines[j]):
                end = j
                break
        out.append("\n".join(ln for ln in lines[i:end] if not _PACK_FOOTER.match(ln)).strip())
    return "\n\n".join(x for x in out if x)


def choose_minutes(meeting: Meeting, later: list[Meeting]) -> list[Document]:
    """The meeting's minutes: documents titled as minutes carrying its date, its own first, then those on the
    committee's next three meetings; approved or final ones before drafts. An annual meeting's minutes, and an
    extraordinary or special meeting's, held the same day are kept with the ordinary meeting's (a document for each
    kind: Stafford held an ordinary and an extraordinary council on 14 April 2026). An undated minutes document is taken only where it is
    the meeting's only one and no date is written on it at all; where the others are papers for items of business
    ("Download the Minutes" beside "Item 18. Volume of Minutes", on Jadu's meetings pages), it is the only one that
    isn't. A paper for an item on the meeting's own agenda is never its minutes, and one titled as the minutes
    of the last or previous meeting, on the next meeting's agenda, is. Where the meeting's own undated minutes are
    found, no paper put to a later meeting is taken."""
    found: list[tuple[tuple[int, int], Document]] = []
    later_papers: list[Document] = []
    undated_own = False
    for n, m in enumerate([meeting] + later[:3]):
        for doc in m.documents:
            if not is_minutes(doc):
                continue
            dates = document_dates(doc.label, doc.url)
            paper = _is_item_paper(doc)
            if paper and _PREVIOUS.search(doc.label):
                # "Item 3 - Minutes of last meeting": the minutes of the meeting before the one it was put to,
                # whatever date is written on it (Pendle)
                if n == 1 and not dates - {m.date}:
                    found.append(((3, 1), doc))
                    later_papers.append(doc)
                continue
            if paper and n == 0:
                # a paper put to the meeting is never the minutes of that meeting, which hadn't been held:
                # "261103-CM-Item-5-261006-Council-Meeting-unconfirmed" on the agenda of 3 November (Causeway
                # Coast and Glens), "Item 03 - Minutes of the 28th May Executive meeting" on June's (Pendle)
                continue
            named = _words_dates(_file_name(doc.url))
            if named and meeting.date not in named:
                # its file is named for another meeting, whatever its link says (Vale of Glamorgan's cabinet links
                # "23rd July 2026" to the council's "26-07-13-Minutes.pdf")
                continue
            if meeting.date in dates:
                found.append((_rank(doc, n == 0), doc))
                if paper and n:
                    later_papers.append(doc)
            elif n == 0 and not (named or _words_dates(doc.label)) and not _NUMBERED.match(doc.label) and sum(
                    1 for d in meeting.documents if is_minutes(d) and not _is_item_paper(d)
                    and not _NUMBERED.match(d.label)) == 1:
                # no date on it, though its folder may have one: East Ayrshire's June row links "Previous
                # Minutes.pdf" in the folder of August's meeting, to which they were put. Links labelled by an
                # item's number are papers for items ("15. Minutes" beside "Read the Minutes": Highland)
                found.append(((3, 0), doc))
                undated_own = True
    if undated_own:
        # the meeting's own minutes, undated, before any paper put to a later meeting: Highland's council of 29 May
        # 2025 has its own "Read the Minutes", and its next meeting a paper "Item 3ii. Draft Minute - Economy and
        # Infrastructure Committee - 29 May 2025", another body's minutes of that day
        found = [(r, d) for r, d in found if all(d is not x for x in later_papers)]
    if not found:
        return []
    def kind(d: Document) -> str:
        words = f"{d.label} {d.url}"
        return "annual" if _ANNUAL.search(words) else "extraordinary" if _EXTRAORDINARY.search(words) else ""

    out: list[Document] = []
    for k in ("annual", "", "extraordinary"):   # the annual meeting's minutes first, then the ordinary meeting's
        # by rank alone: two documents of the same rank keep the order they were found in
        same = sorted(((r, d) for r, d in found if kind(d) == k), key=lambda x: x[0])
        if same:
            out.append(same[0][1])
    return out


# Attendance

@dataclass(frozen=True)
class Attendee:
    name: str           # "Councillor Ian Blades", "Mayor Ben Houchen", "Darren Holbeck"
    role: str           # "Chair", "Vice Chair", "Substitute", "Associate member", "" (a member)
    attendance: str     # "Present", "Apologies", "In attendance"
    representing: str   # the body written beside the name: "Middlesbrough Council", "HEY Skills Board Chair"


# "Committee Members Present:", "Cabinet Members Present:" (East Lothian)
_START = re.compile(r"^\s*(?:present|attendees|attendance|(?:(?:committee|cabinet|board|panel|council)\s+)?members present)\s*(?::-|:|–|-)?\s*(.*)$", re.I)
_SECTION = re.compile(
    r"^\s*(?P<h>(?:(?:committee|cabinet|board|panel|council)\s+)?members(?:\s+present)?|present|other\s+(?:councill?ors|members)\s+present|council\s+officials(?:\s+present)?|(?:associate|advisory|non[- ]constituent|co-?opted|independent|"
    r"substitute|voting|non[- ]voting)\s+members?|substitutes?|apolog(?:y|ies)(?:\s+for\s+absence)?(?:\s+received)?"
    r"|absent|also\s+(?:present|in\s+attendance|attending)|in\s+attendance|officers?(?:\s+(?:and\s+others\s+)?"
    r"(?:in\s+attendance|present))?|officials|observers?)\s*(?::-|:|–|-)?\s*(?P<rest>.*)$", re.I)
# a line that ends the list: the first item of business, or the note under it
_END = re.compile(r"^\s*(?:\d{1,3}\s*\.?\s*$|\d{1,3}\.?\s+(?-i:[A-Z])|(?:TVCA|OSC|HEY|CCA|HSCCA)\s*\d|[A-Z]{2,6}\s*$"
                  r"|minute\s+no|these minutes|chair'?s opening|apologies for absence\s*$|declarations? of interest"
                  r"|welcome|the (?:chair|mayor|meeting|board|committee)\b|description/decision)", re.I)
_ROLE_LINE = re.compile(r"\b(?:leader|council\b|mayor of|deputy mayor|mayor\s*$|member of|chair (?:of|,)|chair$|vice[- ]chair of"
                        r"|director|officer|executive|manager|head of|governance|authority|lep\b|board|committee"
                        r"|commissioner|secretary|solicitor|clerk|advis[eo]r|lead\b|partnership|university|college)",
                        re.I)
# the end of a role wrapped onto the next line: "Council", "Borough Council", "Tees Valley Combined Authority"
_WRAPPED = re.compile(r"(?!.*\b(?:leader|mayor|chair|member|director|officer|chief|head|manager)\b)\s*"
                      r"(?:[A-Z][\w&'-]*\s+){0,3}(?:council|authority)\s*", re.I)
_OFFICER_ROLE = re.compile(r"\bofficer\b|chief executive|director|manager|head of|clerk|solicitor|secretary"
                           r"|returning|governance|section 73|\bhr\b", re.I)
_TITLE = re.compile(r"^(?:the\s+)?(?:(?:deputy|elected|city)\s+)?(?:councill?ors?|cllrs?\.?|mayor(?!\s+of\b))\s+", re.I)
_PLURAL = re.compile(r"^(?:councill?ors|cllrs)\.?\s+", re.I)
_NOT_NAME = {"none", "nil", "no", "apologies", "members", "officers", "present", "the", "and", "all", "of", "for",
             "were", "was", "received", "absence", "attendance", "minutes", "meeting", "chair", "vice", "noted",
             "did", "not", "attend", "attended", "services", "service", "item", "items", "page", "agenda", "public",
             "press", "via", "remotely", "online", "teams", "substitute", "substitutes", "in", "on", "at", "by"}


def _split(block: str) -> list[tuple[str, bool]]:
    """A list in sentences into (token, ends a "Councillors ..." run): split at commas, semicolons, "and" and full
    stops, outside brackets. A token after "and", or before a full stop, ends a run of names under "Councillors"."""
    tokens: list[tuple[str, bool]] = []
    depth, cur = 0, ""
    flat = re.sub(r"\s*\n\s*", " ", block)
    i = 0
    after_and = False
    while i < len(flat):
        ch = flat[i]
        depth += ch == "("
        depth -= ch == ")"
        if depth <= 0:
            m = re.match(r"\s+(?:and|&)\s+", flat[i:])
            if m and not _TITLE.match(cur.strip()) and _is_body(re.split(r"[,;]|\.\s", flat[i + m.end():])[0]):
                m = None           # "Redcar and Cleveland Borough Council": one body, not two names
            if ch in ",;" or (ch == "." and (i + 1 == len(flat) or flat[i + 1] == " ")
                              and not re.search(r"(?:^|\s)[A-Z]$", cur)) or m:
                if cur.strip(" ,;."):
                    tokens.append((cur.strip(" ,;."), after_and or ch == "."))
                after_and = bool(m)
                cur = ""
                i += m.end() if m else 1
                continue
        cur += ch
        i += 1
    if cur.strip(" ,;."):
        tokens.append((cur.strip(" ,;."), True))
    return tokens


# words of a body or an office, never of a person's name: "Darlington Borough Council", "Tees Valley Mayor"
_BODY = re.compile(r"\b(?:council|councils|authority|combined|borough|county|district|board|committee|partnership"
                   r"|commissioner|lep|mayor|university|college|chamber|police|limited|ltd|plc|nhs|trust|group"
                   r"|enterprise|leader|chair|officer|director|executive|manager|head|member|representative)\b", re.I)


def _is_body(text: str) -> bool:
    return bool(_BODY.search(_TITLE.sub("", re.sub(r"\([^)]*\)", " ", text)).strip()))


def _looks_like_name(name: str, titled: bool) -> bool:
    words = name.replace("’", "'").split()
    if not words or len(words) > 5 or re.search(r"\d", name) or (len(words) == 1 and not titled):
        return False
    if _BODY.search(name):
        return False
    if any(w.lower().strip(".,") in _NOT_NAME for w in words):
        return False
    return all(re.match(r"^[A-Z][\w'’.-]*$", w) or w.lower() in {"de", "van", "von", "der", "le", "la", "du", "di"}
               for w in words)


def _person(token: str, attendance: str, section_role: str, titled_run: bool) -> Attendee | None:
    """One name in the list, with what is written beside it: "Councillor Ian Blades (Middlesbrough Council) (Chair)",
    "Tock (substituting for Councillor Dad)", "J. Eastcote (Humberside Police and Crime Commissioner)"."""
    token = token.replace("’", "'").strip(" .:-–")
    role, representing = section_role, ""
    sub = re.search(r"\s+(?:as\s+(?:a\s+)?substitute\s+for|substituting\s+for|on\s+behalf\s+of)\b.*$", token, re.I)
    if sub:
        role, token = "Substitute", token[:sub.start()]
    for p in re.findall(r"\(([^)]*)\)", token):
        if re.search(r"substitut", p, re.I):
            role = "Substitute"
        # Scottish councils' "Convener" is the chair: "(Convener)", "(Provost and Convener)", "(Depute Convener)"
        elif re.fullmatch(r"\s*(?:the\s+)?(?:(?:provost\s+and\s+)?conven[eo]r|chair(?:man|woman|person)?|in the chair)"
                          r"\s*", p, re.I):
            role = "Chair"
        elif re.fullmatch(r"\s*(?:vice|depute|deputy)[-\s]+(?:chair(?:man|woman|person)?|conven[eo]r)\s*", p, re.I):
            role = "Vice Chair"
        elif re.search(r"[A-Za-z]{3}", p) and not re.search(r"\bminute", p, re.I):
            representing = representing or p.strip()
    name = _clean(re.sub(r"\([^)]*\)?", " ", token))
    name = re.sub(r"\s+in\s+the\s+chair$", "", name, flags=re.I)
    titled = bool(_TITLE.match(name)) or titled_run
    if _TITLE.match(name):
        title = "Mayor" if re.match(r"^(?:the\s+)?(?:elected\s+)?mayor\b", name, re.I) else "Councillor"
        rest = _TITLE.sub("", name).strip()
    else:
        title, rest = ("Councillor" if titled_run else ""), name
    if not _looks_like_name(rest, titled):
        return None
    return Attendee(f"{title} {rest}".strip(), role, attendance, representing)


def _section(header: str) -> tuple[str, str] | None:
    """(attendance, role) for a section of the list, or None for officers, whose names aren't kept."""
    h = re.sub(r"\s+", " ", header.lower())
    if re.match(r"apolog|absent", h):
        return "Apologies", ""
    if re.match(r"(?:council\s+)?(?:officer|official|observer)", h) or "in attendance" in h \
            or h.startswith(("also", "other")):
        return "In attendance", ""
    if re.match(r"substitute", h):
        return "Present", "Substitute"
    m = re.match(r"(associate|advisory|non[- ]constituent|co-?opted|independent|non[- ]voting)", h)
    if m:
        return "Present", {"co-opted": "Co-opted member", "coopted": "Co-opted member"}.get(
            m.group(1).replace(" ", "-"), f"{m.group(1).capitalize()} member")
    return "Present", ""


def _is_role_line(line: str, block: list[str]) -> bool:
    """A line of the column of roles printed beside the names ("Leader, Hartlepool Borough Council", "Tees Valley
    Mayor", "Member of Tees Valley LEP"), not a name or the rest of a sentence the line before began."""
    if _TITLE.match(line) or re.search(r"[()]", line):
        return False
    if block and (block[-1].rstrip().endswith((",", "(", "and", "&")) or block[-1].count("(") > block[-1].count(")")
                  or ("," in "".join(block) and not block[-1].rstrip().endswith("."))):
        return False                          # the rest of a sentence the lines before began
    if re.match(r"^(?:and|&)\s", line):
        return False
    if "," in line and not re.match(r"^(?:deputy\s+)?(?:leader|chair|vice[- ]chair|member|chief|director|head|mayor of)\b",
                                    line, re.I):
        return False
    return bool(_ROLE_LINE.search(line))


def _sentences(body: str) -> bool:
    """A block written as a sentence ("Councillors Adams-King (Chair), Bacon, ... and Pitt.") rather than a name a
    line: commas, semicolons or "and" outside brackets."""
    return bool(re.search(r"[,;]|\s(?:and|&)\s", re.sub(r"\([^)]*\)", " ", body)))


def attendees(text: str) -> list[Attendee]:
    """Who attended, from the list at the top of a meeting's minutes. Members and associate and other members are
    kept; under "Apologies", "In attendance" or "Officers", only councillors and mayors (those written as such), so
    officers and guests aren't stored. A column of roles printed beside the members' names ("Leader, Hartlepool
    Borough Council"), which comes out of the PDF after the names, is matched to them in order where it has at least
    as many lines as there are members."""
    lines = [ln.strip() for ln in text[:9000].replace("\r", "").split("\n")]
    start = next((n for n, ln in enumerate(lines) if _START.match(ln)), None)
    if start is None:
        return []
    out: list[Attendee] = []
    roles: list[str] = []
    attendance, section_role = "Present", ""
    block: list[str] = []

    def flush() -> None:
        if not block:
            return
        body = "\n".join(block)
        block.clear()
        tokens = _split(body) if _sentences(body) else [(ln, True) for ln in body.split("\n")]
        run = False
        added: list[Attendee] = []
        for tok, ends in tokens:
            if _PLURAL.match(tok):
                run, tok = True, _PLURAL.sub("", tok)
            elif _TITLE.match(tok) or re.match(r"^[A-Z]\.\s", tok):
                run = False
            if _is_body(tok):
                # the body or office written after a name: "Councillor Ian Haszeldine, (Chair) Darlington Borough
                # Council", "Mayor Ben Houchen, Tees Valley Mayor"
                if added and not added[-1].representing:
                    prev = added[-1]
                    role = next((r for r in ("Vice Chair", "Chair") if re.search(rf"\({r.replace(' ', '[- ]')}\)", tok,
                                                                                  re.I)), prev.role)
                    body_text = _clean(re.sub(r"\([^)]*\)", " ", tok))
                    added[-1] = Attendee(prev.name, role, prev.attendance, body_text)
                    if out and out[-1] is prev:
                        out[-1] = added[-1]
                if run and ends:
                    run = False
                continue
            p = _person(tok, attendance, section_role, run)
            if run and ends:
                run = False
            if p is None:
                continue
            added.append(p)
            if attendance == "In attendance" and not p.name.startswith(("Councillor ", "Mayor ")):
                continue           # officers and guests aren't stored (decision 9)
            out.append(p)

    first = _START.match(lines[start])
    todo = ([first.group(1)] if first and first.group(1) else []) + lines[start + 1:]
    read, stop = 0, len(todo)
    for n, line in enumerate(todo):
        read += len(line) + 1
        if read > 6000:
            stop = n
            break
        if not line:
            flush()
            continue
        sec = _SECTION.match(line)
        if sec and (sec.group("rest") == "" or re.match(r"^[^:]{0,60}(?::-|:|–)", line)):
            flush()
            attendance, section_role = _section(sec.group("h"))
            if sec.group("rest"):
                block.append(sec.group("rest"))
            continue
        if _END.match(line) and not (block and block[-1].count("(") > block[-1].count(")")):
            stop = n
            break
        if re.search(r"\d", line):
            continue                           # page numbers, times, addresses
        if roles and not block and _WRAPPED.fullmatch(line):
            roles[-1] = f"{roles[-1]} {_clean(line)}"     # a role wrapped onto a second line: "... Borough" / "Council"
            continue
        if _is_role_line(line, block):
            flush()
            roles.append(_clean(line))
            continue
        block.append(line)
    flush()
    if not roles:                              # the column of roles may come after the list ("TVCA 01/22", then roles)
        for line in todo[stop:stop + 60]:
            if not line or re.search(r"\d", line) or _END.match(line):
                if roles and line and not re.search(r"\d", line):
                    break
                continue
            if roles and _WRAPPED.fullmatch(line):
                roles[-1] = f"{roles[-1]} {_clean(line)}"
            elif _is_role_line(line, []):
                roles.append(_clean(line))
            elif roles:
                break
    seen, unique = set(), []
    for a in out:                              # one person listed twice: keep the first
        k = a.name.lower()
        if k not in seen:
            seen.add(k)
            unique.append(a)
    members = [a for a in unique if a.attendance == "Present"]
    # only a column of members' roles: officers' roles under "In attendance" (Cumbria's) aren't the members'
    if members and len(roles) >= len(members) and not any(a.representing for a in members) \
            and not any(_OFFICER_ROLE.search(r) for r in roles[:len(members)]):
        paired = dict(zip(map(id, members), roles, strict=False))
        unique = [Attendee(a.name, a.role, a.attendance, paired[id(a)]) if id(a) in paired else a for a in unique]
    unique = [_titled(a) for a in unique]
    # apologies from anyone not written as a councillor or mayor aren't kept: Tees Valley's lists officers' apologies
    # with the members', and nothing in the list tells them apart
    return [a for a in unique if a.attendance != "Apologies" or _TITLE.match(a.name)]


def _titled(a: Attendee) -> Attendee:
    """A member written without a title whose role says they are a council's leader or elected mayor ("Andy Preston",
    "Mayor of Middlesbrough"): titled as the councillor or mayor they are."""
    if _TITLE.match(a.name):
        return a
    if re.match(r"^(?:deputy\s+)?(?:elected\s+)?mayor\s+of\b", a.representing, re.I):
        return Attendee(f"Mayor {a.name}", a.role, a.attendance, a.representing)
    if re.match(r"^(?:deputy\s+)?leader\b|^cabinet member\b|^councill?or\b", a.representing, re.I):
        return Attendee(f"Councillor {a.name}", a.role, a.attendance, a.representing)
    return a


def representing_council(text: str) -> str:
    """The council in a role written beside a name: "Leader, Hartlepool Borough Council" -> "Hartlepool Borough
    Council"; "Mayor of Middlesbrough" -> "Middlesbrough"; "Mayor of Middlesbrough, Middlesbrough Council" ->
    "Middlesbrough Council"."""
    t = re.sub(r"^(?:deputy\s+)?(?:leader|mayor|elected mayor|cabinet member|portfolio holder)\b,?\s*(?:of\s+)?", "",
               text.strip(), flags=re.I)
    parts = [p.strip() for p in t.split(",") if p.strip()]
    # "Middlesbrough, Middlesbrough Council" (from "Mayor of Middlesbrough, Middlesbrough Council"): the council
    return next((p for p in parts if re.search(r"\bcouncil\b", p, re.I)), t.strip(" ,"))


# Transport

class Client:
    """One authority's website: polite, cached requests."""

    _locks: dict[str, threading.Lock] = {}

    def __init__(self, settings: Settings, gss: str):
        cfg = settings.modgov
        self.settings = settings        # for reading scanned minutes (documents.minutes_text)
        self.authority = gss
        self.cache = settings.raw_dir / "docsite" / gss
        self.store = settings.parquet_dir      # the member councils' records (authority.find_member)
        self.lists = lists.load(settings)      # Open Council Data's yearly lists: a council's members by year
        self.user_agent = cfg.get("user_agent", "WhereCouncilsStand")
        self.interval = float(cfg.get("min_interval_seconds", 1.0))
        self.retries = int(cfg.get("retries", 3))
        self.refetch_days = int(cfg.get("refetch_days", 120))
        self.http = httpx.Client(headers={"User-Agent": self.user_agent},
                                 timeout=float(cfg.get("timeout_seconds", 40)), follow_redirects=True)
        self._last = 0.0
        self._lock = self._locks.setdefault(gss, threading.Lock())
        self.requests = 0

    def close(self) -> None:
        self.http.close()

    def __enter__(self) -> Client:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _get(self, url: str, form: dict[str, str] | None = None) -> httpx.Response:
        """The page at ``url``; with ``form``, what the site answers when that page's form is posted with those
        fields (Suffolk's site is worked by its forms)."""
        if not robots.allowed(url, self.user_agent):
            raise Refused(f"robots.txt forbids crawling: {url}")
        interval = max(self.interval, robots.crawl_delay(url, self.user_agent))
        with self._lock:
            last_error: Exception | None = None
            for attempt in range(self.retries):
                wait = interval - (time.monotonic() - self._last)
                if wait > 0:
                    time.sleep(wait)
                try:
                    r = self.http.get(url) if form is None else self.http.post(url, data=form)
                    self._last = time.monotonic()
                    self.requests += 1
                    if r.status_code in (401, 403, 429) or (
                            r.status_code == 200 and not r.content.startswith(b"%PDF")
                            and "html" in r.headers.get("content-type", "") and _REFUSAL.search(
                                re.sub(r'<input type="hidden"[^>]*>', "", r.text[:20000])[:5000])):
                        raise Refused(f"{self.authority}: the site refused the request (HTTP {r.status_code}): {url}")
                    if r.status_code == 200:
                        return r
                    last_error = SiteError(f"{self.authority}: HTTP {r.status_code}: {url}")
                    if r.status_code in (400, 404, 410):
                        break
                except httpx.HTTPError as e:
                    self._last = time.monotonic()
                    last_error = SiteError(f"{self.authority}: {type(e).__name__}: {url}")
                    last_error.__cause__ = e
                time.sleep(2 * (attempt + 1))
            raise last_error or SiteError(url)

    def _path(self, kind: str, url: str, suffix: str) -> Path:
        return self.cache / kind / f"{hashlib.sha1(url.encode()).hexdigest()[:20]}{suffix}.gz"

    def page(self, url: str, max_age_days: float | None = None) -> str:
        """A page, from the cache unless it isn't cached or is older than ``max_age_days``. If fetching again fails,
        the cached copy is used: a server that is down mustn't lose what is already known."""
        path = self._path("pages", url, ".html")
        fresh = path.exists() and (max_age_days is None or time.time() - path.stat().st_mtime <= max_age_days * 86_400)
        if fresh:
            return gzip.decompress(path.read_bytes()).decode("utf-8")
        try:
            r = self._get(url)
        except SiteError as e:
            if path.exists() and not isinstance(e, Refused):
                log.warning("%s; using the cached copy", e)
                return gzip.decompress(path.read_bytes()).decode("utf-8")
            raise
        _write(path, gzip.compress(r.text.encode("utf-8")))
        return r.text

    def searched(self, url: str, committee: str = "", title: str = "", max_age_days: float | None = None) -> str:
        """What a "docsets" site's search form answers for a committee's minutes, or for minutes with ``title`` in
        their titles, kept as a page is (``page``)."""
        key = f"{url}#search={committee}#title={title}"
        path = self._path("pages", key, ".html")
        fresh = path.exists() and (max_age_days is None or time.time() - path.stat().st_mtime <= max_age_days * 86_400)
        if fresh:
            return gzip.decompress(path.read_bytes()).decode("utf-8")
        try:
            fields = docset_search(self._get(url).text, committee, title)
            if fields is None:
                raise SiteError(f"{self.authority}: the search form lists no committee called {committee!r}: {url}")
            r = self._get(url, fields)
        except SiteError as e:
            if path.exists() and not isinstance(e, Refused):
                log.warning("%s; using the cached copy", e)
                return gzip.decompress(path.read_bytes()).decode("utf-8")
            raise
        _write(path, gzip.compress(r.text.encode("utf-8")))
        return r.text

    def answered(self, url: str, fields: dict[str, str], max_age_days: float | None = None) -> str:
        """What a "feeds" service's operation answers when posted ``fields``, kept as a page is (``page``)."""
        path = self._path("pages", f"{url}#post={urlencode(sorted(fields.items()))}", ".json")
        fresh = path.exists() and (max_age_days is None or time.time() - path.stat().st_mtime <= max_age_days * 86_400)
        if fresh:
            return gzip.decompress(path.read_bytes()).decode("utf-8")
        try:
            r = self._get(url, fields)
        except SiteError as e:
            if path.exists() and not isinstance(e, Refused):
                log.warning("%s; using the cached copy", e)
                return gzip.decompress(path.read_bytes()).decode("utf-8")
            raise
        _write(path, gzip.compress(r.text.encode("utf-8")))
        return r.text

    def document(self, url: str) -> bytes | None:
        """A document, cached by its address (a new version of a document is published at a new address); None if it
        is neither a PDF nor a Word document. A "docsets" document's address is its meeting's page and its title:
        the page is asked for, and its form posted for the document."""
        path = self._path("documents", url, ".pdf")
        if path.exists():
            return gzip.decompress(path.read_bytes())
        if _DOCSET in url:
            page, _, title = url.partition(_DOCSET)
            text = self._get(page).text
            target = docset_target(text, unquote(title))
            if target is None:
                raise SiteError(f"{self.authority}: no document called {unquote(title)!r} on {page}")
            r = self._get(page, form_fields(text) | {"__EVENTTARGET": target, "__EVENTARGUMENT": ""})
        elif url.endswith(_FEEDS):
            r = self._get(*feeds_form(url))
        else:
            r = self._get(url)
        if not (r.content.startswith(b"%PDF") or documents.is_word(r.content)):
            return None
        _write(path, gzip.compress(r.content))
        return r.content


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


# Reading an authority

def list_meetings(client: Client, committee: Committee, start: date, end: date) -> list[Meeting]:
    """The committee's meetings from its pages, with their documents, oldest first. Lists are fetched again if over
    a day old, and a meeting's own page if it is also within ``refetch_days`` (minutes are added after the meeting,
    and drafts replaced by approved minutes)."""
    age = 0.9
    found: dict[date, Meeting] = {}
    if committee.layout in ("sections", "documents", "table"):
        for url in committee.pages:
            text = client.page(url, max_age_days=age)
            listed = parse_sections(text, url) if committee.layout == "sections" else \
                parse_table(text, url, committee.title, committee.match) if committee.layout == "table" else \
                parse_documents(text, url, committee.match)
            for m in listed:
                had = found.setdefault(m.date, m)
                if had is not m:
                    had.documents += [d for d in m.documents if all(d.url != x.url for x in had.documents)]
    elif committee.layout == "sharepoint":
        for url in committee.pages:
            for m in dated_minutes(sharepoint_documents(client, url, start), url, committee.match):
                had = found.setdefault(m.date, m)
                if had is not m:
                    had.documents += [d for d in m.documents if all(d.url != x.url for x in had.documents)]
    elif committee.layout == "docsets":
        for url in committee.pages:
            for entry in committee.match.split("|"):
                chosen, words, keep = docset_entry(entry)
                for m in parse_docset_results(client.searched(url, chosen, words, max_age_days=age), url, keep):
                    had = found.setdefault(m.date, m)
                    if had is not m:
                        had.documents += [d for d in m.documents if all(d.url != x.url for x in had.documents)]
    elif committee.layout == "feeds":
        # the service's address, then (if given) the site's page that shows a meeting's documents
        service = committee.pages[0].rstrip("/")
        public = committee.pages[1] if len(committee.pages) > 1 else service
        for ref in committee.match.split("|"):
            listed = feeds_meetings(client.answered(f"{service}/GetMeetingsByCommitteeRef",
                                                    {"committeeRef": ref, "sortOrder": "DESC"}, max_age_days=age))
            for d, meeting_ref in listed:
                if d < start or d > end or d > date.today():
                    continue
                recent = (date.today() - d).days < client.refetch_days
                text = client.answered(f"{service}/GetCommitteeDocs", {"meetingRef": meeting_ref, "publicOnly": "false"},
                                       max_age_days=age if recent else None)
                page = f"{public}?{urlencode({'CommitteeRef': ref, 'MeetingRef': meeting_ref})}"
                m = found.setdefault(d, Meeting(d, page))
                m.documents += [x for x in feeds_documents(text, service, ref)
                                if all(x.url != y.url for y in m.documents)]
    elif committee.layout == "public-minutes":
        for url in committee.pages:
            for m in public_minutes_meetings(client.page(url, max_age_days=age), url, committee.match):
                had = found.setdefault(m.date, m)
                if had is not m:
                    had.documents += [d for d in m.documents if all(d.url != x.url for x in had.documents)]
    elif committee.layout in ("listing", "filtered", "pages", "calendar", "packs"):
        todo, seen = list(committee.pages), set()
        refs: dict[str, date] = {}
        while todo and len(seen) < 60:
            url = todo.pop(0)
            if url in seen:
                continue
            seen.add(url)
            text = client.page(url, max_age_days=age)
            got, more = (parse_calendar(text), []) if committee.layout == "calendar" else \
                parse_listing(text, url, committee.title, filtered=committee.layout in ("filtered", "pages"),
                              match=committee.match)
            for d, link in got:
                refs.setdefault(link, d)
            todo += [u for u in more if u not in seen]
        for link, d in sorted(refs.items(), key=lambda x: x[1]):
            if d < start or d > end:
                continue
            recent = (date.today() - d).days < client.refetch_days
            text = client.page(link, max_age_days=age if recent else None)
            m = found.setdefault(d, Meeting(d, link))
            m.documents += [x for x in parse_meeting_page(text, link) if all(x.url != y.url for y in m.documents)]
            if committee.layout == "pages" and not m.text:
                m.text = page_text(text)
    else:
        raise SiteError(f"unknown layout {committee.layout!r}")
    return sorted(list(found.values()) + _minutes_elsewhere(client, committee, start, end), key=lambda m: m.date)


def _minutes_elsewhere(client: Client, committee: Committee, start: date, end: date) -> list[Meeting]:
    """Another body's meetings whose pages carry this committee's minutes, as papers put to them: a "calendar"
    committee's ``match`` is that body's feed and a pattern its minutes' addresses fit ("...ical-feed?calendars=36864
    minute-policy-and-resources": Orkney's Policy and Resources Committee, whose minutes are published only on the
    pages of the General Meeting of the Council they go to). Each is a later meeting for ``choose_minutes``, with only
    the documents that fit."""
    if committee.layout != "calendar" or not committee.match:
        return []
    feed, _, pattern = committee.match.partition(" ")
    out = []
    for d, link in sorted(parse_calendar(client.page(feed, max_age_days=0.9)), key=lambda x: x[0]):
        if d < start or d > min(end, date.today()):
            continue
        recent = (date.today() - d).days < client.refetch_days
        docs = [x for x in parse_meeting_page(client.page(link, max_age_days=0.9 if recent else None), link)
                if re.search(pattern.strip(), unquote(x.url), re.I)]
        if docs:
            out.append(Meeting(d, link, docs, elsewhere=True))
    return out


def fetch(settings: Settings, council: Council, start: date, end: date, update: bool = False):
    """``(Result, meetings, items, attendance)``, rows as the Modern.gov path makes them (sources/meeting.py). The
    attendance isn't classified yet: ingest does that, as for an authority on Modern.gov (authority.classify)."""
    from councils.ingest import Result

    res = Result(council.gss)
    committees = sites().get(council.gss)
    if not committees:
        res.error = "no website pages listed in data_static/document_sites.csv"
        return res, [], [], []
    start = max(start, _created(council) or start)
    meetings: list[dict] = []
    items: list[dict] = []
    attendance: list[dict] = []
    with Client(settings, council.gss) as client:
        for c in committees:
            kind = committee_kinds.kind(c.title, council.gss)
            if not kind:
                continue
            res.committees[c.id] = (c.title, kind)
            try:
                listed = list_meetings(client, c, start, end)
            except Refused as e:
                res.error = f"refused: {e}"
                return res, [], [], []
            except SiteError as e:
                # not an authority with a committee missing: nothing is stored, so the next load tries again
                res.error = f"committee {c.title}: {e}"
                return res, [], [], []
            listed = [m for m in listed if m.date <= date.today()]
            for n, m in enumerate(listed):
                if m.date < start or m.date > end or m.elsewhere:
                    continue
                try:
                    row, its, att = _meeting(client, council, c, kind, m, listed[n + 1:], res)
                except Refused as e:
                    res.error = f"refused: {e}"
                    return res, [], [], []
                meetings.append(row)
                items += its
                attendance += att
    res.meetings = len(meetings)
    return res, meetings, items, attendance


def _created(council: Council) -> date | None:
    """The day the authority was created, where the registry gives a whole date ("24 February 2026")."""
    m = _LEADING_DATE.match(council.created or "")
    return leading_date(council.created) if m else None


def _meeting(client: Client, council: Council, committee: Committee, kind: str, m: Meeting, later: list[Meeting],
             res) -> tuple[dict, list[dict], list[dict]]:
    gss = council.gss
    key = f"{gss}:{committee.id}-{m.date:%Y%m%d}"
    texts, used, scanned = [], [], False
    if committee.layout == "docsets":
        # each document listed is this meeting's own minutes, by the site's own filing: the confirmed minutes
        # where both they and the unconfirmed are listed, and one from each meeting held that day
        by_meeting: dict[str, list[Document]] = {}
        for doc in m.documents:
            by_meeting.setdefault(doc.url.partition(_DOCSET)[0], []).append(doc)
        chosen = [min(docs, key=lambda d: _rank(d, True)) for docs in by_meeting.values()]
    else:
        chosen = choose_minutes(m, later)
    gap = "" if chosen else "no_document"      # why there is no minutes text, where known (for `councils gaps`)
    if committee.layout == "packs" and not chosen:
        # the first of the next three meetings' packs that holds this meeting's minutes, cut out of it
        for doc in (doc for x in later[:3] for doc in x.documents if _PACK.search(doc.label)):
            try:
                data = client.document(doc.url)
            except Refused:
                raise
            except SiteError as e:
                log.warning("%s pack: %s", key, e)
                continue
            text, source = documents.minutes_text(client.settings, data, cmis.pdf_text) if data else ("", "")
            cut = minutes_in_pack(text, m.date)
            if len(cut) >= documents.MIN_TEXT:
                res.documents_read += 1
                texts, used, gap, scanned = [cut], [doc.url], "", source == documents.SCAN
                break
    for doc in chosen:
        try:
            data = client.document(doc.url)
        except Refused:
            raise
        except SiteError as e:
            log.warning("%s minutes: %s", key, e)
            res.failed.append(key)
            continue
        # the document's own text, or a scanned document's read by OCR (decision 40)
        text, source = documents.minutes_text(client.settings, data, cmis.pdf_text) if data else ("", "")
        if not text:
            if data:
                gap = "scanned"                # no text, and none could be read from its pages
            continue
        scanned = scanned or source == documents.SCAN
        res.documents_read += 1
        texts.append(text)
        used.append(doc.url)
    on_page = not texts and not chosen and len(m.text) >= documents.MIN_TEXT
    if on_page:
        # the meeting's own page is its minutes, written out as text (the "pages" layout)
        texts, used, gap = [m.text], [m.url], ""
    text = "\n\n".join(t.strip() for t in texts)
    # no minutes: the record of the meeting's decisions on its own page, read in their place (decision 42)
    decided = ([], []) if text else _decision_record(client, committee, kind, m, key, res)
    items = []
    if text:
        items.append({"item_id": f"{key}:minutes", "meeting_id": key, "gss": gss, "date": m.date,
                      "year": m.date.year, "position": 0, "number": "", "title": "Minutes", "agenda_text": "",
                      # one document read by OCR marks the whole item: its text is all held to the stricter rule
                      "minutes_text": text,
                      "minutes_source": "html" if on_page else documents.SCAN if scanned else documents.DOCUMENT,
                      "vote_tables": "", "is_decision": False,
                      "is_restricted": False, "is_call_in": False, "declaration_count": 0, "documents": len(used),
                      "url": used[0]})
    attendance = []
    mayor = mayor_on(gss, m.date)
    if not council.is_authority:
        # a council's own meeting: its councillors, told from everyone else by the year's list of them
        for name, role, attended in members_attending(texts, gss, m.date, client.lists):
            attendance.append({
                "meeting_id": key, "gss": gss, "date": m.date, "year": m.date.year,
                "member_id": cmis.slug(name), "member_type": "", "name": name, "role": role, "attendance": attended,
                "party_label": "", "ward": "", "representing": ""})
    for a in _attending(texts) if council.is_authority else []:
        name, representing, member_id = a.name, a.representing, ""
        is_mayor = mayor is not None and _surname(name) == _surname(mayor.name)
        if representing and not is_mayor:
            representing = representing_council(representing)
        if not is_mayor and name.startswith(("Councillor ", "Mayor ")):
            found = authority.find_member(client.store, gss, name, m.date)
            written = authority.home_council(representing, gss, m.date) if representing else ""
            # the council written beside the name wins over a namesake found at another
            if found and (not written or written == found[0]):
                home, mid, full = found
                representing = councils()[home].name
                name = f"{'Mayor' if name.startswith('Mayor ') else 'Councillor'} {full}"
                member_id = f"{home}:{mid}"
        # A name read by OCR that is neither the mayor nor a councillor found in a member council's record is kept
        # as read, for the rules of decision 20, but marked: a vote's names are never matched to it (decision 40;
        # extract.py).
        unknown = scanned and not member_id and not is_mayor
        attendance.append({
            "meeting_id": key, "gss": gss, "date": m.date, "year": m.date.year,
            "member_id": member_id or cmis.slug(re.sub(r"^(?:Mayor|Councillor)\s+", "", name)),
            "member_type": documents.SCAN if unknown else "",
            "name": name, "role": a.role, "attendance": a.attendance, "party_label": "", "ward": "",
            "representing": representing,
        })
    meeting = {
        "meeting_id": key, "gss": gss, "council": council.name, "committee_id": committee.id,
        "committee_title": committee.title, "kind": kind, "date": m.date, "year": m.date.year,
        "status": "", "location": "", "webcast": False, "minutes_published": bool(text), "items": len(items),
        "items_with_minutes": len(items), "earlier_minutes": "",
        "minutes_document": used[0] if used and not on_page else "",
        "attendees": len(attendance), "url": m.url, "minutes_gap": "" if text else gap,
        "items_with_decisions": 0,
    }
    if decided[0]:
        items = documents.put_decisions(meeting, [], "\n\n".join(decided[0]), decided[1][0])
        meeting["items"] = len(items)
    return meeting, items, attendance


def _decision_record(client: Client, committee: Committee, kind: str, m: Meeting, key: str,
                     res) -> tuple[list[str], list[str]]:
    """(texts, addresses) of the record of a meeting's decisions among its own documents, for a meeting with no
    minutes: "Decision Notice – Cabinet 7th December 2026" on North East Lincolnshire's page for the meeting, before
    its minutes are published (documents.decision_documents, by the link's text; the dates in the file's name count
    as the title's, and its words may not say it is anything else). Never a document on another meeting's page."""
    docs = [{"title": d.label, "url": d.url, "item": re.sub(r"[-_+]+", " ", _file_name(d.url)), "_doc": d}
            for d in m.documents]
    texts, used = [], []
    for doc, dated in documents.decision_documents(docs, m.date, committee.title, kind,
                                                   dates=lambda d: document_dates(d["_doc"].label, d["_doc"].url)):
        try:
            data = client.document(doc["url"])
        except Refused:
            raise
        except SiteError as e:
            log.warning("%s decision record: %s", key, e)
            continue
        text = documents.decision_text(data, cmis.pdf_text) if data else ""
        if text and documents.decision_heading(text, m.date, dated):
            res.documents_read += 1
            texts.append(text.strip())
            used.append(doc["url"])
    return texts, used


# the headings of a list of who was there ("MEMBERS PARTICIPATING:" and "OFFICERS PARTICIPATING:" at East Ayrshire)
_LIST_HEADER = re.compile(
    r"^\s*(?P<h>present|members\s+(?:present|participating)|councill?ors\s+present|in\s+attendance|"
    r"also\s+(?:present|in\s+attendance)|"
    r"apolog(?:y|ies)(?:\s+for\s+absence)?(?:\s+(?:were\s+)?(?:received|submitted)(?:\s+(?:from|by))?)?|absent|"
    r"officers?(?:\s+(?:in\s+attendance|present|participating))?)\b\s*(?::-|:|–|—|-)?\s*(?P<rest>.*)$", re.I)
# The headings of a roll written by rank, which need their colon to be read as headings ("Aldermen:", "Councillors:"
# and "In the Chair:" at Ards and North Down): without it they are the start of any sentence about councillors.
_ROLL_HEADER = re.compile(r"^\s*(?:in\s+the\s+chair|alderm[ae]n|councill?ors)\s*:\s*(?P<rest>.*)$", re.I)
# "Irvine, S" where the initial ends the piece: not "Brown, A Smith", which is two members, initials first
_SURNAME_INITIAL = re.compile(r"\b([A-Z][\w'’-]+),\s+([A-Z])\.?\s*(?=$|[,;|])")
# "Aspin K M", "Jones E G R": a surname, then initials alone (Stafford's roll, a member to a line)
_SURNAME_THEN_INITIALS = re.compile(r"^([A-Z][\w'’-]+)((?:\s+[A-Z]\.?){1,4})$")
_NAME_TITLES = re.compile(r"\b(?:the|councill?ors?|cllrs?|aldermen|alderman|alderwoman|ald|provost|depute|bailie|"
                          r"baillie|convener|mayor|deputy|lord|chair(?:man|woman|person)?|vice|mr|mrs|ms|miss|dr)\b\.?",
                          re.I)


_ONLY_DATE = re.compile(rf"^\s*{_WEEKDAY}\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH}\.?,?\s+\d{{4}}\s*$", re.I)
_ITEM_START = re.compile(r"^\s*(?:\d{1,3}\s*[.)]?\s*(?:$|(?-i:[A-Z]))|minute\s+no|declarations? of interest)", re.I)


def _plain_list(text: str) -> list[Attendee]:
    """The simplest reading of a list of who was there: under "Present" and "Apologies", every piece between commas,
    semicolons, "and" and line ends, without its titles. It keeps anything that might be a name, since a council's
    list of its councillors decides which are (``members_attending``)."""
    out: list[Attendee] = []
    section, lines = "", 0
    text = text[:9000].replace("\r", "")
    # a name broken at its hyphen across two lines is one name ("S Marshall-" then "Clarke"), and a role in brackets
    # that runs onto the next line ("(Regulation and Community" then "Safety)") is dropped whole: Amber Valley
    text = re.sub(r"(?<=[A-Za-z])-[ \t]*\n\s*(?=[A-Z])", "-", text)
    text = re.sub(r"\([^()\n]{0,80}\n[^()\n]{0,80}\)", " ", text)
    for raw in text.split("\n"):
        line = raw.strip()
        m = _LIST_HEADER.match(line)
        if m:
            h = m.group("h").lower()
            section = ("Apologies" if h.startswith(("apolog", "absent")) else "" if h.startswith("officer") else
                       "In attendance" if "attendance" in h or h.startswith("also") else "Present")
            line, lines = m.group("rest"), 0
        elif m := _ROLL_HEADER.match(line):
            # a rank heads a list in the section it is in ("Apologies:" then "Councillors: ...": Amber Valley), or
            # those present where none is open
            section, line, lines = section or "Present", m.group("rest"), 0
        elif section and _ITEM_START.match(line) and not _ONLY_DATE.match(line):
            # the list is over: the first item of business, but not the meeting's date printed beside "Present:"
            # ("Present:", "23 September 2026", "Councillors North (Chairman), South, ...": East Riding)
            section = ""
        if not section or not line:
            continue
        lines += 1
        if lines > 60:                # nor does any list run on this long (a whole council's roll, a member to a
                                      # line: Stafford's 40)
            section = ""
            continue
        # "The Mayor (Councillor C. Cape)": the name is in the brackets; "(in the Chair)", "(in part)": nothing is
        line = re.sub(r"\(\s*((?:councill?or|cllr)\b[^)]*)\)", r", \1", line, flags=re.I)
        line = _SURNAME_INITIAL.sub(r"\2 \1", re.sub(r"\([^)]*\)", " ", line))      # "Irvine, S" is S Irvine
        for piece in re.split(r"[,;|]|\band\b|\s{3,}", line):
            name = " ".join(lists.without_titles(piece.strip(), _NAME_TITLES).split()).strip(" .:-")
            name = _SURNAME_THEN_INITIALS.sub(lambda m: f"{m.group(2).strip()} {m.group(1)}", name)
            if 2 < len(name) < 40 and re.search(r"[A-Za-z]{2}", name) and not re.search(r"\d", name):
                out.append(Attendee(name, "", section, ""))
    return out


def members_attending(texts: list[str], gss: str, d: date, held: lists.Lists | None) -> list[tuple[str, str, str]]:
    """A council's own councillors at its meeting, as (name, role, attendance), from the list at the top of the
    minutes. Councils lay these lists out in many ways, so the list is read three ways (this reader's, the CoINS
    reader's sederunt, and the plain reading above) and each name is looked up in Open Council Data's list of the
    council's members for the council year, or the next (reference/lists.py, decision 37). Only a name the list has
    is kept, under the name the list gives, so officers, guests and members of the public named in the list are never
    stored (decision 9). The reading that finds the most members present is used. With no list held for the council,
    nothing is stored: who is a councillor is never guessed."""
    if not held:
        return []
    year = lists.council_year(d)
    years = [y for y in (year, year + 1) if held.members(gss, y)] or [y for y in (year - 1,) if held.members(gss, y)]
    if not years:
        return []

    def member(name: str) -> lists.Listed | None:
        return next((m for y in years if (m := held.find(gss, name, y))), None)

    def there(found: dict[str, tuple[str, str, str]]) -> int:
        return sum(1 for _, _, att in found.values() if att != "Apologies")

    best: dict[str, tuple[str, str, str]] = {}
    for text in texts:
        for read in (attendees, coins.sederunt, _plain_list):
            found: dict[str, tuple[str, str, str]] = {}
            for a in read(text):
                m = member(a.name)
                if m:                   # the first mention wins: listed as present, then again among the apologies
                    found.setdefault(m.name, (f"Councillor {m.name}", a.role or "", a.attendance))
            if there(found) > there(best):
                best = found
        if best:
            break
    # Headings printed beside their lists come out of a PDF before them ("PRESENT:", "IN ATTENDANCE:", then the
    # councillors, then the officers: Rossendale), so the members land under the second heading: with no one under
    # "Present", those "in attendance" are the members present.
    if not any(att == "Present" for _, _, att in best.values()):
        best = {k: (n, r, "Present" if att == "In attendance" else att) for k, (n, r, att) in best.items()}
    return list(best.values())


def _attending(texts: list[str]) -> list[Attendee]:
    """The attendance of the first minutes document that has a list (an annual meeting's and an ordinary meeting's
    held the same day list the same members)."""
    for t in texts:
        if found := attendees(t):
            return found
    return []


def _surname(name: str) -> str:
    words = re.sub(r"^(?:mayor|councill?or|cllr)\.?\s+", "", name.strip(), flags=re.I).split()
    return words[-1].lower() if words else ""

