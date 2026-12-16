"""One Modern.gov meeting (a GetMeeting response) as rows for the store: the meeting, its agenda items with their
minutes, and who attended.

Where the record holds no minutes for any item, an item's published decision is read in their place (decision 42).
Modern.gov publishes a meeting's decisions within days ("Printed decisions"), often long before its minutes, and
some councils publish only those for their cabinets. The text is stored as the item's with ``minutes_source``
"decision", so that everything shown or said from it calls it the decision record and never minutes, and the
meeting still counts as having no minutes (``items_with_minutes`` 0, ``items_with_decisions`` the number read).
Minutes found later, in the record or as a document (ingest.py), take the decisions' place. Where the record holds
no decisions either, a decision record attached to the meeting's own agenda as a document may be read (ingest.py)."""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from datetime import date

from lxml import etree

from councils.parse.minutes import to_text, vote_tables
from councils.sources.documents import DECISION, dates_in
from councils.sources.modgov import parse_date

# The agenda item at which a meeting approves the minutes of the one before; the earlier minutes are attached to it.
# Scottish councils write "Minute" for one meeting's minutes ("Minute of Council Meeting, 25 June 2026.", "MINUTE FOR
# APPROVAL": East Dunbartonshire); the word alone is read so only before "of" or "for", never "Minute's silence".
# "To approve and sign the following minutes" is Caerphilly's (the charity's plan of 7 December 2026, Batch 1, item 5).
# "Record of Previous Decision Meeting - 9 January 2024" is Portsmouth's, for its Cabinet, with a document "Record of
# previous decision meeting - 9 January 2024" or "Minutes of meeting on 25 September 2025" (15 December 2026).
# "To agree the public minutes of the Policy and Resources Committee meeting held on 18 January 2024" is the City of
# London's; its non-public and confidential minutes, at items of their own, are never published. "To approve as a
# correct record the Minutes of the Ordinary Council meeting held on 11 February 2020" is Portsmouth's.
# The word is also read before a date ("Minute - 28 August 2025": Edinburgh), and up to two words may name the body
# whose minutes are approved ("Confirmation of Cabinet minutes - 08/09/2020": Torfaen), never "exempt" or
# "confidential" ones: the minutes of business taken in private are left out, as on Cannock Chase's packs (decision 41).
_BODY = r"(?:(?!exempt\b|confidential\b|restricted\b|private\b)[a-z&]+ ){0,2}"
_DAY = r"\s*[-–:]?\s*\d{1,2}(?:st|nd|rd|th)?(?:\s+[a-z]{3,9},?\s+|[./])(?:\d{1,2}[./])?\d{2,4}\b"
MINUTES_ITEM = re.compile(rf"^\W*(?:\d+[.)]?\s*)?(?:approval of (?:the )?{_BODY}|confirmation of (?:the )?{_BODY}"
                          r"|to (?:approve|confirm|agree)"
                          r"(?: and (?:sign|confirm|adopt))?(?: as (?:a )?(?:correct|true) records?)? (?:the )?"
                          r"(?:following )?(?:public )?)?"
                          rf"(?:minutes\b|minute\b(?=\s+(?:of|for)\b|{_DAY}))"
                          r"|minutes of (?:the )?(?:last|previous|meeting)|^cofnodion"
                          r"|\brecords? of (?:the )?(?:previous|last) (?:decision )?meetings?\b", re.I)
# An item that only introduces the minutes to be approved, each of which is an item of its own after it, named by the
# meeting and its date with the document attached there: Caerphilly's "To approve and sign the following minutes:-",
# then "Council held on 5th December 2023.", "Special Council held on 21st November 2023.". Its own title says
# nothing of minutes, so the items it introduces are taken as minutes items while their titles say when a meeting was
# held.
FOLLOWING_MINUTES = re.compile(r"\bfollowing minutes\b|\bminutes of the following\b", re.I)
HELD_ON = re.compile(r"\bheld on\b|\bmeeting of\b.*\b\d{4}\b|\bcynhaliwyd\b", re.I)
# An item titled by a day alone, under a heading item "Minutes" that has no document of its own: the City of London's
# Court of Common Council approves "9 October 2025" and "12 December 2025" so, each with its minutes ("CoCo Public
# Minutes - December 2025 (DRAFT)"), found by the item's day (documents.choose).
DAY_ONLY = re.compile(r"^\W*(?:\d+[.)]?\s+)?(?:\w+day,?\s+)?\d{1,2}(?:st|nd|rd|th)?\s+[a-z]+,?\s+(?:19|20)\d\d\.?$", re.I)
# What Caerphilly's agendas really hold (its server's cache, 7 December 2026): the heading item has no title, its words
# are in the item's text, and each minutes item is titled by the meeting alone, "Cabinet held on 22nd July 2026.",
# with a document of the same title. An item titled so, short and ending in its date, is a minutes item with or
# without the heading: a report is never titled by a meeting and the day it was held.
# The date follows "held on" at once and ends the title ("Council held on Tuesday, 5th December 2023.").
MEETING_HELD = re.compile(r"^(?=.{0,90}$)[^.:;]*\b(?:held on|cynhaliwyd ar)\s+(?:\w+day,?\s+)?\d{1,2}"
                          r"(?:st|nd|rd|th|ain|af|ed|fed|ydd)?\s+\w+,?\s+(?:19|20)\d\d\.?$", re.I)
# An item at the end of an agenda holding the meeting's own minutes, once approved ("Minutes of this Meeting",
# "Minutes for this Meeting": Ashford, whose web service holds no minutes text before 2023). Its documents are the
# meeting's own minutes, never an earlier meeting's: they are kept with the earlier minutes marked ``own``
# (documents.choose leaves them out; documents.own_document takes them). Bolton's are at "Minutes (decisions) of this
# meeting" ("minsfeb25" on 12 February 2025's agenda), which were offered to the meeting before (16 December 2026).
THIS_MEETING = re.compile(r"^\W*(?:\d+[.)]?\s*)?minutes (?:\([a-z ]+\) )?(?:of|for) this meeting\b", re.I)


def own_name_off(title: str, committee: str) -> str:
    """An item's title without the committee's own name before it ("City of Edinburgh Council - Minute of 12 March
    2020" on the council's own agenda, beside "Culture and Communities Committee - Minute of 28 January 2020", which
    stays as it is: another body's minutes are never taken for the committee's). "" where the title doesn't begin
    with the name."""
    name = r"\s+".join(re.escape(w) for w in re.sub(r"^the\s+", "", committee.strip(), flags=re.I).split())
    found = re.match(rf"^\W*(?:\d+[.)]?\s*)?(?:the\s+)?{name}\s*[-–:,]\s*", title, re.I) if name else None
    return title[found.end():] if found else ""
# A document on a meeting's own agenda, at an item that isn't a minutes item, titled as minutes and dated with the
# meeting's own day and no other: Rochford's older meetings carry every paper at one item "Papers", "Agenda Pack -
# Council - 18 June 2024" beside "Minutes - Council - 18 June 2024" (15 December 2026). It is kept as the meeting's
# own (``own`` "dated"), and taken only where no other meeting read with it fell on that day (ingest.py), so another
# meeting's minutes of the same day are never taken. Only on an agenda with no minutes item at all: a council that
# dates every paper with the meeting's day lays the last meeting's minutes before it so ("211019 03 Minutes Last
# Meeting" at an item "Agenda", beside an item "Minutes": Hertfordshire). Agendas, reports, packs, the minutes of a
# last or previous meeting, and confidential or exempt minutes are never taken so.
OWN_DATED = re.compile(r"(?<![a-z])minutes?(?![a-z])", re.I)       # "Minutes_ Council - 25_10_2022"
NOT_OWN_DATED = re.compile(r"\b(?:agenda|report|appendix|annex|pack|last|previous|earlier|prior|confidential|exempt|"
                           r"part (?:2|ii|b))\b"
                           # numbered as one of the agenda's papers: "180924 02 Minutes", "Item 3 - Minutes"
                           r"|^\W*(?:\d{6}|\d{8})\s+\d{1,2}[a-z]{0,3}\b|\bitem\s*\d", re.I)


@dataclass(frozen=True)
class Context:
    """What the meeting record doesn't say about itself."""

    gss: str                # the council's GSS code
    council: str            # the council's name
    base_url: str           # its Modern.gov site
    committee_id: int
    committee_title: str
    kind: str               # "council", "cabinet" or "policy" (committees.py)


def _t(el: etree._Element, path: str) -> str:
    found = el.find(path)
    return (found.text or "").strip() if found is not None and found.text else ""


def _plain(el: etree._Element, path: str) -> str:
    """A text field with HTML entities decoded ("Members&#39; Announcements")."""
    return html.unescape(_t(el, path))


def _bool(el: etree._Element, path: str) -> bool:
    return _t(el, path).lower() == "true"


def rows(root: etree._Element, ctx: Context, listed: date | None = None) -> tuple[dict, list[dict], list[dict]]:
    """(meeting, items, attendance) for one meeting."""
    mid = int(_t(root, "meetingid"))
    # the meeting's own date, else the one the committee's list of meetings gave (a meeting record with its date
    # missing stopped six councils loading, November 2026)
    found = parse_date(_t(root, "meetingdate")) or listed
    if found is None:
        raise ValueError(f"meeting {mid} has no date")
    d: date = found
    meeting_key = f"{ctx.gss}:{mid}"
    base = ctx.base_url.rstrip("/")

    items = []
    earlier_minutes = []
    own_dated = []          # documents titled as the meeting's own minutes, by its day (OWN_DATED)
    minutes_item = False    # whether any item is a minutes item
    following = False       # under an item introducing the minutes to approve, each an item of its own (FOLLOWING_MINUTES)
    decisions = []          # each item's published decision, as HTML: read only if the meeting has no minutes
    decision_docs = []      # the documents at the agenda's other items, among which a decision record may be
    for n, it in enumerate(root.iterfind("agendaitems/agendaitem")):
        decisions.append(_t(it, "decisionnonemptyhtmlbody"))
        iid = _t(it, "agendaitemid")
        minutes_html = _t(it, "minutesnonemptyhtmlbody")
        minutes = to_text(minutes_html)
        tables = vote_tables(minutes_html)
        docs = [(_t(doc, "title"), _t(doc, "url")) for doc in it.iterfind("linkeddocuments/linkeddoc")]
        title = _plain(it, "agendaitemtitle")
        # an item with no title introduces what follows in its text ("To approve and sign the following minutes:-")
        heading = title or to_text(_t(it, "agendatext"))
        held = bool(HELD_ON.search(title)) or (following and bool(DAY_ONLY.match(title)))
        if THIS_MEETING.match(title):
            minutes_item = True
            earlier_minutes += [{"title": doc, "url": url, "item": title, "own": True} for doc, url in docs if url]
        elif MINUTES_ITEM.search(title) or MINUTES_ITEM.search(own_name_off(title, ctx.committee_title)) \
                or (following and held) or MEETING_HELD.match(title):
            # the item's own title too: a document called "Minutes" is found by the date in the item's title
            # ("Council held on 5th December 2023": documents.choose)
            minutes_item = True
            earlier_minutes += [{"title": doc, "url": url, "item": title} for doc, url in docs if url]
        else:
            own_dated += [{"title": doc, "url": url, "item": title, "own": "dated"} for doc, url in docs
                          if url and OWN_DATED.search(doc) and not NOT_OWN_DATED.search(doc)
                          and dates_in(doc, d) == {d}]
            # the record of the meeting's decisions may be among the documents of its own agenda, read only if the
            # meeting has neither minutes nor decisions in the record (ingest.py)
            decision_docs += [{"title": doc, "url": url, "item": title} for doc, url in docs if url]
        following = bool(FOLLOWING_MINUTES.search(heading)) or (not title and bool(MINUTES_ITEM.search(heading.strip()))) \
            or (following and held) or (not docs and bool(re.fullmatch(r"\W*(?:\d+[.)]?\s*)?minutes\W*", title, re.I)))
        items.append({
            "item_id": f"{meeting_key}:{iid}",
            "meeting_id": meeting_key,
            "gss": ctx.gss,
            "date": d,
            "year": d.year,
            "position": n,
            "number": _plain(it, "fulldisplaynumberformat") or _t(it, "minutesitemnumber"),
            "title": _plain(it, "agendaitemtitle"),
            "agenda_text": to_text(_t(it, "agendatext")),
            "minutes_text": minutes,
            "minutes_source": "html" if minutes else "",
            "vote_tables": json.dumps(tables) if tables else "",
            "is_decision": _bool(it, "isdecision"),
            "is_restricted": _bool(it, "isrestricted"),
            "is_call_in": _bool(it, "iscallin"),
            "declaration_count": int(_t(it, "declarationcount") or 0),
            "documents": len(docs),
            "url": f"{base}/mgAi.aspx?ID={iid}",
        })

    if not minutes_item:
        earlier_minutes += own_dated
    with_minutes = sum(1 for i in items if len(i["minutes_text"]) > 40)
    with_decisions = 0
    if not with_minutes:
        for i, decision_html in zip(items, decisions, strict=True):
            text = "" if i["minutes_text"] else to_text(decision_html)
            if text:
                tables = vote_tables(decision_html)
                i["minutes_text"], i["minutes_source"] = text, DECISION
                i["vote_tables"] = json.dumps(tables) if tables else ""
                with_decisions += 1

    attendance = []
    for a in root.iterfind("attendees/attendee"):
        attendance.append({
            "meeting_id": meeting_key,
            "gss": ctx.gss,
            "date": d,
            "year": d.year,
            "member_id": a.get("memberid", ""),
            "member_type": a.get("membertype", ""),
            "name": a.get("name", ""),
            "role": a.get("roledescription", ""),
            "attendance": a.get("attendance", ""),
            "party_label": a.get("politicalparty", ""),
            "ward": a.get("ward", ""),
            # the body the member represents: on a strategic authority, their home council ("Bradford Council")
            "representing": a.get("representing", ""),
            "_keyposts": a.get("keyposts", ""),     # used only to tell the mayor; not stored
        })

    meeting = {
        "meeting_id": meeting_key,
        "gss": ctx.gss,
        "council": ctx.council,
        "committee_id": ctx.committee_id,
        "committee_title": ctx.committee_title,
        "kind": ctx.kind,
        "date": d,
        "year": d.year,
        "status": _t(root, "meetingstatus"),
        "location": _plain(root, "meetinglocation"),
        "webcast": _bool(root, "iswebcast"),
        "minutes_published": _bool(root, "minutepublished"),
        "items": len(items),
        "items_with_minutes": with_minutes,
        "earlier_minutes": json.dumps(earlier_minutes) if earlier_minutes else "",
        "minutes_document": "",
        "attendees": len(attendance),
        "url": f"{base}/ieListDocuments.aspx?CId={ctx.committee_id}&MId={mid}",
        "minutes_gap": "",      # set where its minutes are looked for as a document (ingest.py)
        "items_with_decisions": with_decisions,
        # not stored: the documents at items that approve no minutes, for a decision record (ingest.py)
        "_decision_documents": decision_docs,
    }
    return meeting, items, attendance
