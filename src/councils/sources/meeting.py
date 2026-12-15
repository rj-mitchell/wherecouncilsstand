"""One Modern.gov meeting (a GetMeeting response) as rows for the store: the meeting, its agenda items with their
minutes, and who attended.

Where the record holds no minutes for any item, an item's published decision is read in their place (decision 42).
Modern.gov publishes a meeting's decisions within days ("Printed decisions"), often long before its minutes, and
some councils publish only those for their cabinets. The text is stored as the item's with ``minutes_source``
"decision", so that everything shown or said from it calls it the decision record and never minutes, and the
meeting still counts as having no minutes (``items_with_minutes`` 0, ``items_with_decisions`` the number read).
Minutes found later, in the record or as a document (ingest.py), take the decisions' place."""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from datetime import date

from lxml import etree

from councils.parse.minutes import to_text, vote_tables
from councils.sources.documents import DECISION
from councils.sources.modgov import parse_date

# The agenda item at which a meeting approves the minutes of the one before; the earlier minutes are attached to it.
# Scottish councils write "Minute" for one meeting's minutes ("Minute of Council Meeting, 25 June 2026.", "MINUTE FOR
# APPROVAL": East Dunbartonshire); the word alone is read so only before "of" or "for", never "Minute's silence".
# "To approve and sign the following minutes" is Caerphilly's (the charity's plan of 7 December 2026, Batch 1, item 5).
MINUTES_ITEM = re.compile(r"^\W*(?:\d+[.)]?\s*)?(?:approval of (?:the )?|confirmation of (?:the )?|to (?:approve|confirm)"
                          r"(?: and (?:sign|confirm|adopt))? (?:the )?(?:following )?)?"
                          r"(?:minutes\b|minute\b(?=\s+(?:of|for)\b))"
                          r"|minutes of (?:the )?(?:last|previous|meeting)|^cofnodion", re.I)
# An item that only introduces the minutes to be approved, each of which is an item of its own after it, named by the
# meeting and its date with the document attached there: Caerphilly's "To approve and sign the following minutes:-",
# then "Council held on 5th December 2023.", "Special Council held on 21st November 2023.". Its own title says
# nothing of minutes, so the items it introduces are taken as minutes items while their titles say when a meeting was
# held.
FOLLOWING_MINUTES = re.compile(r"\bfollowing minutes\b|\bminutes of the following\b", re.I)
HELD_ON = re.compile(r"\bheld on\b|\bmeeting of\b.*\b\d{4}\b|\bcynhaliwyd\b", re.I)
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
# (documents.choose leaves them out; documents.own_document takes them).
THIS_MEETING = re.compile(r"^\W*(?:\d+[.)]?\s*)?minutes (?:of|for) this meeting\b", re.I)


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
    following = False       # under an item introducing the minutes to approve, each an item of its own (FOLLOWING_MINUTES)
    decisions = []          # each item's published decision, as HTML: read only if the meeting has no minutes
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
        held = bool(HELD_ON.search(title))
        if THIS_MEETING.match(title):
            earlier_minutes += [{"title": doc, "url": url, "item": title, "own": True} for doc, url in docs if url]
        elif MINUTES_ITEM.search(title) or (following and held) or MEETING_HELD.match(title):
            # the item's own title too: a document called "Minutes" is found by the date in the item's title
            # ("Council held on 5th December 2023": documents.choose)
            earlier_minutes += [{"title": doc, "url": url, "item": title} for doc, url in docs if url]
        following = bool(FOLLOWING_MINUTES.search(heading)) or (not title and bool(MINUTES_ITEM.search(heading.strip()))) \
            or (following and held)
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
    }
    return meeting, items, attendance
