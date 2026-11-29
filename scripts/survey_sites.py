"""Survey the councils with no readable meetings system: for each, the page of its own website that lists its
meetings, the site's software, the page's layout, and whether its minutes are text or scanned.

    uv run python scripts/survey_sites.py                      # every council with status "none" in councils.csv
    uv run python scripts/survey_sites.py E07000032 --out -    # the councils named, to standard output

It is run once, from the live server (docs/OPERATIONS.md, "Surveying councils with no meetings system"): many
councils' sites answer the server and refuse other networks. It writes one row per council to
docs/research/own-websites-survey.csv (or ``--out``; ``-`` is standard output), with the date of the run, and says
on standard error what it found as each council finishes.

Of each council it asks at most six things (``MAX_REQUESTS``), and reads the site's robots.txt once: the home page,
then the link most likely to lead to its meetings ("Meetings, agendas and minutes", "Committees", "Council and
democracy"), further in while there are no minutes to see, and last one minutes document, to see whether it has
text (``documents.pdf_text``, as the readers use). A redirect on the way to one of them is a request more, and each
row gives the number of requests made. Only the council's own site is read: a link to a meetings system (Modern.gov,
CMIS, CoINS, Public Minutes) is written down, which is the most useful thing the survey can find, and not followed.

The requests are made as the readers make them (decisions 2, 11 and 21): with the crawler's own user agent, one at a
time to a site, at least ``[modgov] min_interval_seconds`` apart and longer where robots.txt asks (Crawl-delay,
through sources/robots.py). A site that answers 401, 403 or 429, or with a bot check's page, is not asked again: the
council's row says "refused" and keeps what was found before. Nothing is retried. Different councils are read side by
side.

No row and no line of output carries an IP address: a refusal's page can quote the address it refused, and the
repository is public, so anything shaped like an address is taken out of everything written.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import re
import sys
import threading
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, TextIO
from urllib.parse import unquote, urljoin, urlparse

import httpx
from lxml import html as lhtml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from councils.config import STATIC_DIR, Settings, load_settings  # noqa: E402
from councils.sources import docsite, documents, robots  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "research" / "own-websites-survey.csv"
MAX_REQUESTS = 6                     # pages and documents asked of one council (robots.txt and redirects apart)
MAX_DOCUMENT_BYTES = 20_000_000      # a minutes document larger than this is not read
MIN_TEXT = 200                       # characters: under this a document is a scan, as the readers judge it
FIELDS = ["gss", "name", "website", "status", "software", "generator", "meetings_system", "meetings_system_url",
          "meetings_page", "layout", "minutes_links", "minutes_document", "minutes_text", "requests", "notes",
          "surveyed"]


# What a page says about itself

_BOT_CHECK = re.compile(r"has been blocked|request rejected|connection denied by geolocation|_Incapsula_Resource|"
                        r"<title>\s*(?:access denied|just a moment|attention required|security check)|cf-chl-", re.I)


def refusal(status: int, content_type: str, text: str) -> str:
    """Why an answer is a refusal ("HTTP 403", "a bot check"), or "" if it isn't one. A page that only mentions a
    captcha is a bot check where it has next to no links: many councils' own pages load one for their forms."""
    if status in (401, 403, 429):
        return f"HTTP {status}"
    if "html" not in content_type:
        return ""
    head = text[:5000]
    if _BOT_CHECK.search(head) or ("captcha" in head.lower() and len(re.findall(r"<a\s", text, re.I)) < 10):
        return "a bot check"
    return ""


def _doc(text: str) -> Any:
    return lhtml.fromstring(text or "<html></html>")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()


def _content(text: str) -> Any:
    """The page's own content: its <main>, without navigation, headers, footers and scripts (as docsite reads it)."""
    doc = _doc(text)
    for bad in doc.xpath("//script|//style|//noscript|//nav|//header|//footer"):
        bad.drop_tree()
    main = doc.xpath("//main") or doc.xpath('//*[@id="main" or @id="content" or @role="main"]')
    return main[0] if main else doc


def software(text: str) -> tuple[str, str]:
    """(the software the site is built with, its ``generator`` meta tag as written). The software is "" where
    nothing on the page tells: the generator, where there is one, is still given."""
    generator = _clean(" ".join(_doc(text).xpath(
        '//meta[translate(@name, "GENERATOR", "generator") = "generator"]/@content')))[:80]
    low, gen = text.lower(), generator.lower()
    if "localgov" in low and ("drupal" in gen or "drupal" in low):
        return "LocalGov Drupal", generator
    if "drupal" in gen or "drupal-settings-json" in low or "/sites/default/files/" in low:
        return "Drupal", generator
    if "wordpress" in gen or "/wp-content/" in low or "/wp-includes/" in low:
        return "WordPress", generator
    if "contensis" in gen or "contensis" in low:
        return "Contensis", generator
    if "umbraco" in gen or "umbraco" in low:
        return "Umbraco", generator
    if "jadu" in gen or re.search(r"/site/(?:scripts|styles|javascript|images)/|\bjadu\b|/directory/\d+/|"
                                  r"/directory_record/\d+|/downloads/file/\d+|/info/\d{3,}/", low):
        return "Jadu", generator
    return "", generator


# A link to a meetings system, by its address. The first four are read already, or (Public Minutes) wait for a
# reader: a council in the survey that turns out to use one was missed by the registry.
SYSTEMS = [
    ("Modern.gov", re.compile(r"moderngov|modgov|mgwebservice|ielistmeetings|ielistdocuments|iedochome|"
                              r"mgcommitteedetails|mglistcommittees|mgcalendar|mgmemberindex", re.I)),
    ("CMIS", re.compile(r"cmis", re.I)),
    ("CoINS", re.compile(r"allcommittees\.asp|agenda\.asp\?meetingid|committee\.asp\?bodyid|viewpack\.asp|"
                         r"submissiondocuments\.asp|councillorsandcommittees|/coins/", re.I)),
    ("Public Minutes", re.compile(r"public-minutes\.com", re.I)),
    ("Jadu meetings", re.compile(r"/site/scripts/meetings_|/meetings/(?:committee|meeting)/\d+", re.I)),
]
ELSEWHERE = ("Modern.gov", "CMIS", "CoINS", "Public Minutes")     # systems of their own, never followed


def system_of(url: str) -> str:
    """The meetings system an address belongs to, or ""."""
    return next((name for name, pattern in SYSTEMS if pattern.search(url)), "")


def meetings_systems(text: str, page_url: str) -> list[tuple[str, str]]:
    """(system, address) for each meetings system the page links to or frames, the first address of each."""
    found: dict[str, str] = {}
    doc = _doc(text)
    for href in doc.xpath("//a/@href | //iframe/@src"):
        url = urljoin(page_url, href.strip())
        name = system_of(url)
        if name and urlparse(url).scheme in ("http", "https"):
            found.setdefault(name, url.split("#")[0])
    return list(found.items())


# The link to follow

_STRONG = re.compile(r"agendas?,? (?:and|&) minutes|minutes,? (?:and|&) agendas?|meetings?,? agendas?|agendas?,? reports"
                     r"|committee (?:meetings|papers|minutes)|council meetings|meetings (?:and|&) (?:minutes|agendas|"
                     r"decisions)|\bminutes\b", re.I)
_GOOD = re.compile(r"\bmeetings?\b|\bcommittees?\b|\bagendas?\b|democra|decision[- ]making", re.I)
_WEAK = re.compile(r"\bcouncillors\b|\b(?:your|the|about the|about your) council\b|how the council works|"
                   r"council (?:and|&)", re.I)
# on a meetings page: the committees whose minutes matter most, and the years they are filed under
_COMMITTEE = re.compile(r"\bfull council\b|^\W*council\W*$|\bcabinet\b|\bexecutive\b|policy (?:and|&) resources", re.I)
_YEAR = re.compile(r"\b20\d\d\b")
_NEVER = re.compile(r"council tax|parish|town council|community council|planning|licen[cs]|\bjobs?\b|vacanc|\bnews\b"
                    r"|contact|complain|privacy|cookie|accessib|\bbins?\b|recycl|\bpay\b|benefit|housing|school|librar"
                    r"|social care|election|register|log ?in|sign in|facebook|twitter|instagram|youtube|linkedin"
                    r"|webcast|calendar|petition", re.I)


def own(url: str, base: str) -> bool:
    """Whether an address is on the council's own site: its domain or a part of it ("committees.example.gov.uk")."""
    host = (urlparse(url).hostname or "").lower()
    return host == base or host.endswith("." + base)


def base_of(url: str) -> str:
    return re.sub(r"^www\d?\.", "", (urlparse(url).hostname or "").lower())


def _score(words: str, deeper: bool) -> float:
    if _NEVER.search(words):
        return 0.0
    score = 3.0 if _STRONG.search(words) else 2.0 if _GOOD.search(words) else 1.0 if _WEAK.search(words) else 0.0
    if deeper:
        score = max(score, 2.5 if _COMMITTEE.search(words) else 1.5 if _YEAR.search(words) else 0.0)
    return score


def candidates(text: str, page_url: str, base: str, deeper: bool = False) -> list[tuple[float, str, str]]:
    """(score, address, link text) for the links most likely to lead to the council's meetings, best first: pages of
    its own site, never documents or a meetings system. On the home page every link is read, since the way in is
    usually in its navigation; ``deeper``, the page's own content is read first, and committees and years count."""
    def links(root: Any) -> list[tuple[float, str, str]]:
        best: dict[str, tuple[float, int, str]] = {}
        for n, a in enumerate(root.iter("a")):
            href = (a.get("href") or "").strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            url = urljoin(page_url, href).split("#")[0]
            if url.rstrip("/") == page_url.split("#")[0].rstrip("/") or not own(url, base):
                continue
            if docsite.is_document(url) or system_of(url) in ELSEWHERE:
                continue
            words = _clean(a.text_content())
            path = re.sub(r"[-_/+.]+", " ", unquote(urlparse(url).path))
            # the link's own words count for more than its address
            score = max(_score(words, deeper), _score(path, deeper) - 0.5 if not _NEVER.search(words) else 0.0)
            if score > 0 and (url not in best or score > best[url][0]):
                best[url] = (score, n, words)
        return [(s, url, words) for url, (s, n, words) in sorted(best.items(), key=lambda kv: (-kv[1][0], kv[1][1]))]

    if not deeper:
        return links(_doc(text))
    return [c for c in links(_content(text)) if c[0] >= 1.5]      # not back out through "Your council"


# What a page of meetings looks like

@dataclass
class Page:
    url: str
    layout: str = "other"       # "sections", "listing" or "other", as sources/docsite.py reads them
    minutes_links: int = 0      # links that look like minutes: documents titled as minutes, or dated minutes pages
    sections: int = 0           # dated headings followed by documents
    meetings: tuple[tuple[date, str], ...] = ()     # links to a page for each meeting: (date, address)
    document: str = ""          # one minutes document to try, a PDF where there is one


def assess(text: str, page_url: str) -> Page:
    """A page's layout and its minutes. "sections": dated headings, each followed by links to documents;
    "listing": a list of links to a page for each meeting (links whose words carry a date); otherwise "other"."""
    sections = [m for m in docsite.parse_sections(text, page_url) if m.documents]
    here = (urlparse(page_url).hostname or "").lower()
    meetings: dict[str, date] = {}
    minutes: dict[str, bool] = {}        # address -> whether it is a document
    for a in _content(text).iter("a"):
        href = (a.get("href") or "").strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        url = urljoin(page_url, href).split("#")[0]
        words = re.sub(r"\(\s*(?:pdf|word|docx?)?,?\s*[\d.]+\s*[kmg]b\s*\)", "", _clean(a.text_content()), flags=re.I)
        is_doc = docsite.is_document(url)
        dated = docsite.text_date(words)
        if docsite.is_minutes(docsite.Document(words, url)) and (is_doc or dated):
            minutes.setdefault(url, is_doc)
        elif dated and not is_doc and (urlparse(url).hostname or "").lower() == here:
            meetings.setdefault(url, dated)
    if len(sections) >= 2 and len(sections) >= len(meetings):
        layout = "sections"
    elif len(meetings) >= 3:
        layout = "listing"
    else:
        layout = "sections" if sections else "other"
    docs = [u for u, is_doc in minutes.items() if is_doc and not re.search(r"\.docx?(?:$|\?)", u, re.I)]
    pdfs = [u for u in docs if re.search(r"\.pdf(?:$|\?)", u, re.I)]
    return Page(page_url, layout, len(minutes), len(sections), tuple((d, u) for u, d in meetings.items()),
                (pdfs or docs or [""])[0])


def _rank(page: Page) -> tuple[int, int, int]:
    return (page.layout != "other", page.minutes_links, len(page.meetings))


def earlier_meeting(page: Page, today: date) -> str:
    """One meeting's page from a listing: the newest that is at least two months old, whose minutes should be
    published by now; failing that, the oldest."""
    old = [(d, u) for d, u in page.meetings if d <= today - timedelta(days=60)]
    return max(old)[1] if old else min(page.meetings)[1]


# Requests

class Refused(Exception):
    """The site refused the request (401, 403, 429 or a bot check). Never retried, and never worked around."""


class Forbidden(Exception):
    """The site's robots.txt forbids the page, or couldn't be read (only where ``[robots] obey`` is on)."""


@dataclass
class Answer:
    url: str                    # the address that answered, after any redirects
    status: int
    content_type: str
    content: bytes
    text: str
    cut: bool = False           # the body was longer than the limit, and wasn't read to its end


class Site:
    """Polite requests to councils' sites, as the readers make them: one at a time to a host, at least
    ``min_interval_seconds`` apart and longer where its robots.txt asks. One of these per council; the hosts' locks
    and times are shared, so two councils on one host still take turns."""

    _guard = threading.Lock()
    _locks: dict[str, threading.Lock] = {}
    _last: dict[str, float] = {}

    def __init__(self, settings: Settings):
        cfg = settings.modgov
        self.user_agent = cfg.get("user_agent", "WhereCouncilsStand")
        self.interval = float(cfg.get("min_interval_seconds", 1.0))
        self.http = httpx.Client(headers={"User-Agent": self.user_agent},
                                 timeout=float(cfg.get("timeout_seconds", 40)), follow_redirects=False)
        self.fetches = 0        # pages and documents asked for: what MAX_REQUESTS limits
        self.requests = 0       # requests made, with each redirect followed

    def close(self) -> None:
        self.http.close()

    def get(self, url: str, limit: int | None = None) -> Answer:
        """A page or a document, following redirects. Raises ``Forbidden`` (robots.txt), ``Refused`` (the site said
        no) or ``httpx.HTTPError`` (it couldn't be reached). A redirect is a request too, so each is made and spaced
        like any other, and counted in ``requests``; ``fetches`` counts the page once."""
        self.fetches += 1
        asked = url
        for _ in range(5):
            answer, onward = self._one(url, limit)
            if onward is None:
                break
            url = onward
        else:
            raise httpx.TooManyRedirects("too many redirects")
        why = refusal(answer.status, answer.content_type, answer.text)
        if why:
            raise Refused(f"{why} at {asked}")
        return answer

    def _one(self, url: str, limit: int | None) -> tuple[Answer, str | None]:
        """One request: (the answer, the address it redirects to, if it does)."""
        host = (urlparse(url).hostname or "").lower()
        with self._guard:
            lock = self._locks.setdefault(host, threading.Lock())
        with lock:
            first = host not in self._last
            verdict = robots.check(url, self.user_agent)
            delay = robots.crawl_delay(url, self.user_agent)        # reads the site's robots.txt, once
            if first:
                self._last[host] = time.monotonic()                 # robots.txt was asked for just now
            if verdict != "allowed":
                raise Forbidden("robots.txt forbids the page" if verdict == "forbidden"
                                else "robots.txt couldn't be read")
            wait = max(self.interval, delay) - (time.monotonic() - self._last[host])
            if wait > 0:
                time.sleep(wait)
            self.requests += 1
            try:
                with self.http.stream("GET", url) as r:
                    if r.has_redirect_location:
                        return Answer(url, r.status_code, "", b"", ""), urljoin(url, r.headers["location"])
                    body, cut = b"", False
                    for chunk in r.iter_bytes():
                        body += chunk
                        if limit is not None and len(body) > limit:
                            cut = True
                            break
                    text = ""
                    if not body.startswith(b"%PDF"):
                        text = body.decode(r.charset_encoding or "utf-8", errors="replace")
                    return Answer(url, r.status_code, r.headers.get("content-type", ""), body, text, cut), None
            finally:
                self._last[host] = time.monotonic()


# One council

# IPv4, and IPv6 as runs of hexadecimal groups with at least two colons (which also takes out a time of day)
_ADDRESS = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])"
                      r"|(?<![0-9a-z:.])[0-9a-f]{0,4}(?::[0-9a-f]{0,4}){2,7}(?![0-9a-z:])", re.I)


def scrub(value: Any) -> str:
    """A value as it is written: with anything shaped like an IP address taken out, and on one line."""
    return _ADDRESS.sub("[address removed]", _clean(str(value)))


def survey(row: dict[str, str], site: Site, today: date) -> dict[str, Any]:
    """One council's row of the survey."""
    out: dict[str, Any] = {f: "" for f in FIELDS} | {
        "gss": row["gss"], "name": row["name"], "website": row.get("website") or "", "status": "ok",
        "minutes_text": "not fetched", "surveyed": today.isoformat()}
    notes: list[str] = []
    systems: dict[str, str] = {}
    try:
        if not out["website"]:
            out["status"] = "no website"
            return out
        _walk(out, notes, systems, site, today)
    except Refused as e:
        out["status"] = "refused"
        notes.append(f"the site refused a request ({e}) and was not asked again")
    except Forbidden as e:
        out["status"] = "robots"
        notes.append(str(e))
    except httpx.HTTPError as e:
        # the kind of failure only: its message can carry addresses
        if site.fetches <= 1:
            out["status"] = "unreachable"
        notes.append(f"a request failed ({type(e).__name__})")
    finally:
        if systems:
            # a system of its own first: it is what the registry missed
            name = next((s for s in ELSEWHERE if s in systems), next(iter(systems)))
            out["meetings_system"], out["meetings_system_url"] = name, systems[name]
            notes += [f"also links to {s}: {u}" for s, u in systems.items() if s != name]
            if not out["meetings_page"] and name in ELSEWHERE:
                notes.append(f"its meetings are on {name}, which was not read")
        out["requests"] = site.requests
        out["notes"] = "; ".join(notes)
    return out


def _walk(out: dict[str, Any], notes: list[str], systems: dict[str, str], site: Site, today: date) -> None:
    """Fill a council's row, page by page, so that a refusal part of the way keeps what was found before it."""
    seen: set[str] = set()

    def read(url: str) -> Answer | None:
        """A page of the site, with what it says of the site's software and meetings systems noted."""
        answer = site.get(url, limit=5_000_000)
        seen.add(url)
        seen.add(answer.url)
        if answer.status != 200 or "html" not in answer.content_type:
            notes.append(f"{url} answered HTTP {answer.status} ({answer.content_type or 'no content type'})")
            return None
        name, generator = software(answer.text)
        out["software"] = out["software"] or name
        out["generator"] = out["generator"] or generator
        for system, address in meetings_systems(answer.text, answer.url):
            systems.setdefault(system, address)
        return answer

    home = read(out["website"])
    if home is None:
        out["status"] = "error"
        return
    base = base_of(home.url)
    current, best, document, depth = home, None, "", 0
    while site.fetches < MAX_REQUESTS - 1:           # the last request is kept for a minutes document
        link = next((c for c in candidates(current.text, current.url, base, deeper=depth > 0) if c[1] not in seen),
                    None)
        if link is None:
            break
        answer = read(link[1])
        if answer is None:
            break
        if not own(answer.url, base):
            notes.append(f"\"{link[2]}\" leads off the council's site, to {answer.url}")
            break
        page = assess(answer.text, answer.url)
        if best is None or _rank(page) > _rank(best):
            best = page
            out["meetings_page"], out["layout"], out["minutes_links"] = best.url, best.layout, best.minutes_links
        document = page.document
        if document or page.layout == "sections":
            break                                    # its meetings and their documents are on this page
        if page.layout == "listing":
            # each meeting has a page of its own: one of them, for its minutes
            if site.fetches < MAX_REQUESTS - 1:
                one = read(earlier_meeting(page, today))
                if one is not None:
                    found = assess(one.text, one.url)
                    document = found.document
                    notes.append(f"links that look like minutes on the one meeting's page read ({one.url}): "
                                 f"{found.minutes_links}")
            break
        current, depth = answer, depth + 1
    if best is None:
        if len(seen) <= 2:          # nothing but the home page (as asked for, and as it answered) was read
            notes.append("no link to a page of meetings was found on the home page")
        return
    if best.layout == "sections":
        notes.append(f"{best.sections} dated headings with documents")
    elif best.layout == "listing":
        notes.append(f"{len(best.meetings)} links to a page for each meeting")
    if not document:
        notes.append("no minutes document was found to read")
        return
    out["minutes_document"] = document
    if not own(document, base):
        notes.append("the minutes document is on another site, and was not asked for")
        return
    if site.fetches >= MAX_REQUESTS:
        return
    answer = site.get(document, limit=MAX_DOCUMENT_BYTES)
    if answer.cut:
        notes.append(f"the minutes document is larger than {MAX_DOCUMENT_BYTES // 1_000_000} MB, and was not read")
    elif answer.status != 200 or not answer.content.startswith(b"%PDF"):
        notes.append(f"the minutes document is not a PDF (HTTP {answer.status}, "
                     f"{answer.content_type or 'no content type'})")
    else:
        text = documents.pdf_text(answer.content)
        out["minutes_text"] = "text" if len(text.strip()) >= MIN_TEXT else "scanned"


# Every council

def chosen(codes: Iterable[str] = ()) -> list[dict[str, str]]:
    """The councils to survey: those named by GSS code (councils or strategic authorities), or every council whose
    status in data_static/councils.csv is "none"."""
    def registry(name: str) -> list[dict[str, str]]:
        with open(STATIC_DIR / name, encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    wanted = [c.upper() for c in codes]
    if not wanted:
        return [r for r in registry("councils.csv") if r["modgov_status"] == "none"]
    by_code = {r["gss"].upper(): r for r in registry("councils.csv") + registry("strategic_authorities.csv")}
    missing = [c for c in wanted if c not in by_code]
    if missing:
        raise SystemExit(f"not in the registry: {', '.join(missing)}")
    return [by_code[c] for c in wanted]


def write(rows: Iterable[dict[str, Any]], fh: TextIO) -> None:
    writer = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({f: scrub(row.get(f, "")) for f in FIELDS})


def run(rows: list[dict[str, str]], settings: Settings, workers: int = 8, today: date | None = None,
        say: Callable[[str], None] = lambda line: print(line, file=sys.stderr)) -> list[dict[str, Any]]:
    """Survey each council, several side by side, and give the rows in order of name."""
    today = today or date.today()

    def one(row: dict[str, str]) -> dict[str, Any]:
        site = Site(settings)
        try:
            found = survey(row, site, today)
        except Exception as e:      # one council's page mustn't stop the rest
            found = {f: "" for f in FIELDS} | {
                "gss": row["gss"], "name": row["name"], "website": row.get("website") or "", "status": "error",
                "minutes_text": "not fetched", "requests": site.requests, "notes": f"not surveyed ({type(e).__name__})",
                "surveyed": today.isoformat()}
        finally:
            site.close()
        say(scrub(f"{found['gss']} {found['name']}: {found['status']}; {found['software'] or 'software not told'}; "
                  f"{found['meetings_system'] or 'no meetings system linked'}; layout {found['layout'] or 'not seen'}; "
                  f"minutes {found['minutes_text']}; {found['requests']} requests"))
        return found

    with ThreadPoolExecutor(max(1, workers)) as ex:
        return sorted(ex.map(one, rows), key=lambda r: r["name"])


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("councils", nargs="*", help="GSS codes; every council with status \"none\" if none are given")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="the CSV to write; - for standard output")
    ap.add_argument("--workers", type=int, default=8, help="councils read at once")
    args = ap.parse_args(argv)
    rows = run(chosen(args.councils), load_settings(), args.workers)
    if args.out == "-":
        write(rows, sys.stdout)
        return
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        write(rows, fh)
    print(f"{len(rows)} councils written to {path}", file=sys.stderr)


if __name__ == "__main__":
    with contextlib.suppress(BrokenPipeError):
        main()
