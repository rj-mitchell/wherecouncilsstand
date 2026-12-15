"""Load one council's full council and cabinet meetings into the store, from the start date to today."""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from councils import authority, committees, extract, store
from councils.config import Settings
from councils.parse import parties
from councils.reference import lists
from councils.registry import Council, site_sharers
from councils.sources import documents
from councils.sources import meeting as meeting_rows
from councils.sources.modgov import ROBOTS_ERROR, Client, ModgovError, Refused
from councils.sources.streak import TimeoutStreak

log = logging.getLogger(__name__)


@dataclass
class Result:
    gss: str
    committees: dict[int, tuple[str, str]] = field(default_factory=dict)   # id -> (title, kind)
    meetings: int = 0
    failed: list[int] = field(default_factory=list)   # meetings that couldn't be fetched, or their minutes document
    kept: int = 0                     # of those, the meetings an update kept as they were stored
    documents_read: int = 0
    documents_refused: bool = False   # the site wouldn't serve documents to automated requests
    error: str = ""


def selected_committees(client: Client, council: Council, max_age_days: float | None = None) -> dict[int, tuple[str, str]]:
    """The council's committees in scope, by id: (title, kind)."""
    sharers = site_sharers(council)
    out = {}
    for c in client.committees(max_age_days=max_age_days):
        if c.deleted:
            continue
        title = c.title
        if sharers:  # a site shared with another council: keep only this council's committees
            own = committees.strip_prefix(title, [council.name, council.short_name])
            if own is None:
                continue
            title = own
        # full council named as the council itself: "Cornwall Council" (an authority's board so named is its board,
        # by committees.py)
        own_name = not council.is_authority and title.strip().lower() == council.name.lower()
        k = "council" if own_name else committees.kind(title, council.gss)
        if k:
            out[c.id] = (c.title, k)
    return out


def load(settings: Settings, council: Council, start: date | None = None, end: date | None = None,
         update: bool = False) -> Result:
    """Load a council's meetings in scope from its Modern.gov site (or the cache) and replace its stored rows.

    With ``update``, the committee list is fetched again if over a week old, and nothing is written unless every
    committee's meetings could be listed: a server that is down mustn't remove meetings already stored. A meeting
    that can't be fetched keeps what is stored for it (``_keep_stored``)."""
    start = start or settings.start_date
    end = end or date.today()
    if council.modgov_status == "robots":
        # marked "robots" in the registry by hand (decision 21): not asked at all; what is stored is kept, withheld
        # from the site (api/data.py)
        return Result(council.gss, error=ROBOTS_ERROR)
    if council.system != "modgov":
        return _load_other(settings, council, start, end, update)
    res = Result(council.gss)
    if not council.modgov_url:
        res.error = "no Modern.gov site"
        return res
    streak = TimeoutStreak(settings, council.gss)
    with Client(settings, council.gss, council.modgov_url) as client:
        try:
            return _load_modgov(settings, client, council, start, end, update, res, streak)
        except Refused:
            # only with [robots] obey on (decision 21): robots.txt forbids the site now, so nothing is written, what
            # is stored is kept, and the update reports it (docs/OPERATIONS.md)
            res.error = ROBOTS_ERROR
            return res


def _load_modgov(settings: Settings, client: Client, council: Council, start: date, end: date, update: bool,
                 res: Result, streak: TimeoutStreak) -> Result:
    meetings, items, attendance = [], [], []
    not_named: set[str] = set()      # an authority's appointed members who aren't councillors (decision 20)
    try:
        res.committees = selected_committees(client, council, max_age_days=7 if update else None)
    except Refused:
        raise
    except ModgovError as e:
        res.error = str(e)
        return res
    held = _stored_by_committee(settings.parquet_dir, council.gss) if update else {}
    for cid, (title, kind) in sorted(res.committees.items()):
        refs = None
        for attempt in (1, 2):
            try:
                refs = client.meetings(cid, start, end)
                break
            except Refused:
                raise
            except ModgovError as e:
                log.warning("%s committee %s (attempt %d): %s", council.gss, cid, attempt, e)
                error = e
                if attempt == 1:
                    time.sleep(10)
        if refs is None:
            # Not a council with a committee missing (East Hampshire's council meetings were lost so,
            # November 2026): nothing is stored, so the next load or update tries again.
            res.error = f"committee {title}: {error}"
            return res
        listed = sum(1 for r in refs if start <= r.date <= end)
        if listed * 2 < held.get(cid, 0):
            # A list that has lost most of what is stored is a site answering wrongly, not a council deleting its
            # meetings: about fifty councils' were taken out of the record so on 11 December 2026 (decision 78).
            # Nothing is written, and the next update asks again.
            res.error = f"committee {title}: listed {listed} meetings where {held[cid]} are stored"
            return res
        for ref in refs:
            if ref.date > end or ref.date < start:
                continue
            try:
                root = client.meeting(ref.id, ref.date)
            except Refused:
                raise
            except ModgovError as e:
                log.warning("%s meeting %s: %s", council.gss, ref.id, e)
                res.failed.append(ref.id)
                if stop := streak.failed(ref.id, e):
                    log.warning("%s %s", council.gss, stop)
                    res.error = stop
                    return res
                continue
            streak.ok()
            ctx = meeting_rows.Context(council.gss, council.name, council.modgov_url, cid, title, kind)
            try:
                m, its, att = meeting_rows.rows(root, ctx, ref.date)
            except ValueError as e:              # a record that can't be read: this meeting, not the council
                log.warning("%s meeting %s: %s", council.gss, ref.id, e)
                res.failed.append(ref.id)
                continue
            if council.is_authority:
                # roles, and parties from home councils; appointed members who aren't councillors aren't named, in
                # the attendance or the minutes (decision 20)
                att, removed = authority.classify(att, council, settings.parquet_dir, lists.load(settings))
                not_named.update(removed)
            else:
                # Members of the public and council staff in the attendance list aren't stored (decision 9).
                att = [a for a in att if extract.is_councillor(a["role"])]
                for a in att:
                    a["party"] = parties.normalise(a["party_label"], council.gss)
            meetings.append(m)
            items += its
            attendance += att
    if settings.modgov.get("read_documents", True):
        items = _minutes_from_documents(settings, client, meetings, items, res)
    # from the minutes too, whether from the web service or a document, at any of its meetings
    if council.is_authority and (names := authority.not_named(not_named, attendance, council.gss)):
        for it in items:
            it["minutes_text"] = authority.remove_names(it["minutes_text"], names)
    root = settings.parquet_dir
    if update and res.failed:
        meetings, items, attendance = _keep_stored(root, council.gss, res, meetings, items, attendance)
    # a party from Open Council Data's yearly lists where the record gives none (decision 37)
    lists.fill(attendance, council.gss, lists.load(settings))
    store.parquet.write(root, "meetings", council.gss, meetings)
    store.parquet.write(root, "items", council.gss, items)
    store.parquet.write(root, "attendance", council.gss, attendance)
    res.meetings = len(meetings)
    return res


def _load_other(settings: Settings, council: Council, start: date, end: date, update: bool) -> Result:
    """A council on another meetings system (CMIS, CoINS): its reader fetches the same rows the Modern.gov path makes,
    and they are written the same way (nothing is written if the reader reports an error)."""
    from importlib import import_module

    try:
        reader = import_module(f"councils.sources.{council.system}")
    except ModuleNotFoundError:
        return Result(council.gss, error=f"no reader for {council.system}")
    res, meetings, items, attendance = reader.fetch(settings, council, start, end, update)
    if council.is_authority:
        # roles and parties, and appointed members who aren't councillors left unnamed, in the attendance and the
        # minutes (decision 20), as for an authority on Modern.gov
        attendance, removed = authority.classify(attendance, council, settings.parquet_dir, lists.load(settings))
        names = authority.not_named(removed, attendance, council.gss)
        counts: dict[str, int] = defaultdict(int)
        for a in attendance:
            counts[a["meeting_id"]] += 1
        for m in meetings:
            m["attendees"] = counts[m["meeting_id"]]
        if names:
            for it in items:
                it["minutes_text"] = authority.remove_names(it["minutes_text"], names)
    else:
        for a in attendance:
            a["party"] = parties.normalise(a.get("party_label", ""), council.gss)
    if res.error:
        return res
    root = settings.parquet_dir
    if update:
        # as on Modern.gov: a committee that has lost most of its stored meetings is a site answering wrongly
        # (Sunderland lost all 159 so on 10 December 2026, decision 78)
        listed: dict[int, int] = defaultdict(int)
        for m in meetings:
            if m.get("committee_id") is not None:
                listed[int(m["committee_id"])] += 1
        for cid, n in _stored_by_committee(root, council.gss).items():
            if listed[cid] * 2 < n:
                res.error = f"committee {cid}: {listed[cid]} meetings read where {n} are stored"
                return res
    if update and res.failed:
        meetings, items, attendance = _keep_stored(root, council.gss, res, meetings, items, attendance)
    lists.fill(attendance, council.gss, lists.load(settings))      # decision 37, as on Modern.gov
    store.parquet.write(root, "meetings", council.gss, meetings)
    store.parquet.write(root, "items", council.gss, items)
    store.parquet.write(root, "attendance", council.gss, attendance)
    res.meetings = len(meetings)
    return res


def _stored_by_committee(root: Path, gss: str) -> dict[int, int]:
    """How many meetings are stored of each of a council's committees."""
    counts: dict[int, int] = defaultdict(int)
    for m in store.parquet.read(root, "meetings", gss):
        if m.get("committee_id") is not None:
            counts[int(m["committee_id"])] += 1
    return dict(counts)


def _keep_stored(root: Path, gss: str, res: Result, meetings: list[dict], items: list[dict],
                 attendance: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """An update's rows, with what is stored kept for each meeting that couldn't be fetched this time (the meeting's
    own record, or its minutes document). One meeting the server fails on mustn't stop a council's update, as one
    document did Falkirk's every night (November 2026), nor take away what the record had of that meeting. A meeting
    never stored is left as fetched, or left out if nothing of it was, and the next update asks again."""
    wanted = {f if str(f).startswith(f"{gss}:") else f"{gss}:{f}" for f in res.failed}
    held = {m["meeting_id"] for m in store.parquet.read(root, "meetings", gss)} & wanted
    res.kept = len(held)
    if not held:
        return meetings, items, attendance
    out = []
    for table, fresh in (("meetings", meetings), ("items", items), ("attendance", attendance)):
        stored: dict[str, list[dict]] = defaultdict(list)
        for r in store.parquet.read(root, table, gss):
            if r["meeting_id"] in held:
                stored[r["meeting_id"]].append(r)
        rows: list[dict] = []
        for r in fresh:
            # the stored rows stand where the fetched ones did, so a meeting kept changes nothing in the file
            if r["meeting_id"] in held:
                rows += stored.pop(r["meeting_id"], [])
            else:
                rows.append(r)
        for kept in stored.values():        # nothing of the meeting was fetched
            rows += kept
        out.append(rows)
    return out[0], out[1], out[2]


def _minutes_from_documents(settings: Settings, client: Client, meetings: list[dict], items: list[dict],
                            res: Result) -> list[dict]:
    """For meetings whose minutes aren't in the web service, read them from the minutes document attached to the
    meeting's own agenda as "Minutes of this Meeting", else to the committee's next meeting (sources/documents.py),
    else, for a full council meeting, to the council's next meeting held under another committee (choose_elsewhere).
    A scanned document is read by OCR, and its text marked as read from a scan (decision 40). Stops at the first
    refusal: a site that blocks one document blocks them all.

    Why a meeting was left without minutes is recorded on it (``minutes_gap``, for ``councils gaps``): no document
    was found, the site refused it (or had refused one earlier in this load, so it wasn't asked for), or the document
    held no text and none could be read from its pages. A request that failed for another reason records nothing."""
    by_meeting: dict[str, list[dict]] = defaultdict(list)
    for it in items:
        by_meeting[it["meeting_id"]].append(it)
    by_committee: dict[int, list[dict]] = defaultdict(list)
    days: dict[date, int] = defaultdict(int)       # how many meetings read fell on each day
    for m in meetings:
        by_committee[m["committee_id"]].append(m)
        days[m["date"]] += 1
    # full council meetings held, of every committee (annual, extraordinary and ordinary councils may each be one),
    # for minutes approved under another committee (documents.choose_elsewhere)
    council = sorted((m for m in meetings if m.get("kind") == "council"
                      and not documents.NOT_HELD.search(m.get("status") or "")), key=lambda m: m["date"])
    extra = []
    for ms in by_committee.values():
        ms.sort(key=lambda m: m["date"])
        # A meeting that wasn't held (documents.NOT_HELD, as ``councils gaps`` counts it) has no minutes, and the next
        # meeting's minutes of "the previous meeting" are those of the last one held: so it is neither given minutes
        # nor counted between the two (Lichfield's council meetings cancelled in 2021 were given the minutes of the
        # meeting before them, 15 December 2026).
        ms = [m for m in ms if not documents.NOT_HELD.search(m.get("status") or "")]
        for n, m in enumerate(ms):
            if m["items_with_minutes"] or (date.today() - m["date"]).days < 21:
                continue
            # a full council meeting held under another committee before this committee's next (Kirklees's annual
            # council) may be the one whose minutes a document giving no day is: none is taken so then
            nxt = ms[n + 1]["date"] if n + 1 < len(ms) else date.max
            between = m.get("kind") == "council" and any(
                x["committee_id"] != m["committee_id"] and m["date"] <= x["date"] <= nxt for x in council)
            doc = documents.own_document(m, same_day=days[m["date"]] > 1) or \
                documents.choose(m["date"], ms[n + 1:], [x["date"] for x in ms if x is not m], undated=not between)
            if not doc and m.get("kind") == "council" and days[m["date"]] == 1:
                doc = documents.choose_elsewhere(m["date"], [x for x in council if x["date"] > m["date"]])
            if not doc:
                m["minutes_gap"] = "no_document"
                continue
            if res.documents_refused and not client.has_document(doc["url"]):
                # refused earlier in this load, so not asked for; a document already held is still read, so a site
                # that starts refusing doesn't take away minutes the record had
                m["minutes_gap"] = "refused"
                continue
            try:
                data = client.document(doc["url"])
            except ModgovError as e:
                log.warning("%s document: %s", m["meeting_id"], e)
                continue
            if data is None:
                res.documents_refused = True
                m["minutes_gap"] = "refused"
                continue
            text, source = documents.minutes_text(settings, data)
            if not text:
                m["minutes_gap"] = "scanned"
                continue
            res.documents_read += 1
            own = sorted(by_meeting.get(m["meeting_id"], []), key=lambda i: i["position"])
            for it in own:
                # the minutes are found: they take the place of the published decisions read for want of them
                # (decision 42)
                if it.get("minutes_source") == documents.DECISION:
                    it["minutes_text"] = it["minutes_source"] = it["vote_tables"] = ""
            m["items_with_decisions"] = 0
            parts = documents.split_into_items(text, own)
            if parts:
                for it in own:
                    if it["item_id"] in parts:
                        it["minutes_text"], it["minutes_source"] = parts[it["item_id"]], source
            else:   # the items couldn't be found in the document: keep it whole
                extra.append({**(own[0] if own else {}), "item_id": f"{m['meeting_id']}:minutes",
                              "meeting_id": m["meeting_id"], "gss": m["gss"], "date": m["date"], "year": m["year"],
                              "position": -1, "number": "", "title": "Minutes", "agenda_text": "",
                              "minutes_text": text.strip(), "minutes_source": source, "vote_tables": "",
                              "is_decision": False, "is_restricted": False, "is_call_in": False,
                              "declaration_count": 0, "documents": 0, "url": doc["url"]})
            m["minutes_document"] = doc["url"]
            m["items_with_minutes"] = sum(1 for i in own if len(i["minutes_text"]) > 40) or (1 if not parts else 0)
    extra += _decisions_from_documents(client, meetings, by_meeting, res)
    for m in meetings:
        m.pop("_decision_documents", None)
    return items + extra


def _decisions_from_documents(client: Client, meetings: list[dict], by_meeting: dict[str, list[dict]],
                              res: Result) -> list[dict]:
    """For meetings left with neither minutes nor decisions in the record, the record of the meeting's decisions
    attached to its own agenda as a document (documents.decision_documents: Hertfordshire's "Executive Decision
    Record", at an item of its own), read in the minutes' place and stored as the decision record (decision 42).
    Never a document at an item approving minutes or records: there it is an earlier meeting's. A scanned record is
    not read (documents.decision_text). Minutes found at a later load take its place, since each load reads minutes
    first. Returns the items to add."""
    extra: list[dict] = []
    for m in meetings:
        if m["items_with_minutes"] or m.get("items_with_decisions") or documents.NOT_HELD.search(m.get("status") or ""):
            continue
        texts, urls = [], []
        for doc, dated in documents.decision_documents(m.get("_decision_documents") or [], m["date"],
                                                       m.get("committee_title") or "", m.get("kind") or ""):
            if res.documents_refused and not client.has_document(doc["url"]):
                return extra                # refused earlier in this load: not asked for
            try:
                data = client.document(doc["url"])
            except ModgovError as e:
                log.warning("%s decision record: %s", m["meeting_id"], e)
                continue
            if data is None:
                res.documents_refused = True
                return extra
            text = documents.decision_text(data)
            if not text or not documents.decision_heading(text, m["date"], dated):
                log.info("%s: %s isn't read as its decision record", m["meeting_id"], doc["title"])
                continue
            texts.append(text.strip())
            urls.append(doc["url"])
        if texts:
            res.documents_read += len(texts)
            extra += documents.put_decisions(m, by_meeting.get(m["meeting_id"], []), "\n\n".join(texts), urls[0])
    return extra
