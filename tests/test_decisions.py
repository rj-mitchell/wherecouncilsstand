"""A meeting's published decisions, read where it has no minutes (docs/DECISIONS.md, 42).

No network: the meetings are the web service's own answers, saved (tests/fixtures/modgov), or made up here."""

import json
import re
from datetime import date, timedelta
from pathlib import Path

from lxml import etree
from test_ocr import BARNSLEY, DAY, RECORDED, Site, attendance, item, meeting, settings  # noqa: F401 - the fixture

from councils import extract, gaps, ingest, store
from councils.api import checked, plaintext
from councils.api.data import Data, coverage
from councils.config import INSTRUCTIONS_VERSION
from councils.rag.prompts import system_prompt
from councils.rag.sources import DECISION_TITLE, build_sources
from councils.registry import get
from councils.sources import documents
from councils.sources import meeting as meeting_rows

FIXTURES = Path(__file__).parent / "fixtures" / "modgov"
GREATER_MANCHESTER, WEST_YORKSHIRE = "E47000001", "E47000003"
DECIDED = "RESOLVED that the budget for 2019/20 be approved and the council tax be set as in the report."


def rows(name: str, gss: str) -> tuple[dict, list[dict], list[dict]]:
    root = etree.fromstring((FIXTURES / name).read_bytes())
    ctx = meeting_rows.Context(gss, get(gss).name, get(gss).modgov_url, 1, "The board", "board")
    return meeting_rows.rows(root, ctx)


# Reading them

def test_a_meeting_with_no_minutes_is_read_from_its_published_decisions():
    m, items, _ = rows("greater_manchester_meeting_5831.xml", GREATER_MANCHESTER)
    assert m["minutes_published"] is False
    assert (m["items"], m["items_with_minutes"], m["items_with_decisions"]) == (2, 0, 2)
    assert [i["minutes_source"] for i in items] == ["decision", "decision"]
    assert items[0]["minutes_text"].startswith("That apologies be received from")
    assert "is the Chair of the GMCA (ex-officio)" in " ".join(items[1]["minutes_text"].split())


def test_a_meeting_with_minutes_is_read_from_them_alone():
    """West Yorkshire's record gives both for two of its items: the minutes are read, and the decisions are not
    added to them or put in their place."""
    m, items, _ = rows("west_yorkshire_meeting_1501.xml", WEST_YORKSHIRE)
    assert m["items_with_minutes"] == 3 and m["items_with_decisions"] == 0
    assert {i["minutes_source"] for i in items} == {"html"}


def test_minutes_found_as_a_document_take_the_decisions_place(settings, monkeypatch):  # noqa: F811
    monkeypatch.setattr(documents, "pdf_text", lambda data: "MINUTES of the meeting held on 6 March 2019. "
                        + "The budget was debated and approved. " * 20)
    later = DAY + timedelta(days=28)
    approving = json.dumps([{"title": "Minutes 6 March 2019", "url": "https://example.org/doc?ID=7"}])
    meetings = [meeting(1, DAY, items_with_decisions=1), meeting(2, later, earlier_minutes=approving)]
    items = [item(1, 10, DAY, "Budget", DECIDED, documents.DECISION)]
    res = ingest.Result(BARNSLEY)
    items = ingest._minutes_from_documents(settings, Site(b"%PDF with text"), meetings, items, res)
    assert res.documents_read == 1 and meetings[0]["items_with_decisions"] == 0
    assert meetings[0]["items_with_minutes"] == 1
    # the item is found in the document by its title, and takes the minutes' words for it
    assert [(i["title"], i["minutes_source"]) for i in items if i["minutes_text"]] == [("Budget", "document")]
    assert "The budget was debated" in items[0]["minutes_text"] and DECIDED not in items[0]["minutes_text"]


# What is made of them

def stored(settings, source: str) -> None:  # noqa: F811
    """One meeting with a recorded vote in an item's text, read from that source."""
    root = settings.parquet_dir
    decisions = source == documents.DECISION
    store.parquet.write(root, "meetings", BARNSLEY, [
        meeting(1, DAY, items_with_minutes=0 if decisions else 1, items_with_decisions=1 if decisions else 0)])
    store.parquet.write(root, "attendance", BARNSLEY, attendance(1, DAY))
    store.parquet.write(root, "items", BARNSLEY, [item(1, 1, DAY, "Motion", RECORDED, source)])
    extract.run(settings, BARNSLEY)


def test_a_vote_and_a_passage_from_a_decision_record_say_so_and_never_say_minutes(settings):  # noqa: F811
    stored(settings, documents.DECISION)
    assert store.parquet.decision_items(settings.parquet_dir, BARNSLEY) == {f"{BARNSLEY}:1:1"}
    data = Data(settings)
    vote = data.vote(f"{BARNSLEY}:1:1:0")
    assert vote["decision_record"] is True and "scanned" not in vote
    page = plaintext.vote_text(vote)
    assert f'<p class="small decision-record">{plaintext.DECISION_VOTE}</p>' in page
    assert "<h2>From the decision record</h2>" in page and "From the minutes" not in page
    assert "The item on the council’s own site" in page and "own minutes" not in page
    # a passage of it among a briefing's sources: titled for the model as a decision record, and marked for the page
    passage = {"record_id": f"{BARNSLEY}:1:1", "gss": BARNSLEY, "date": DAY.isoformat(), "council_name": "Barnsley",
               "committee": "Full Council", "kind": "council", "item_title": "Motion", "item_number": "1.",
               "heading": "Barnsley — 1. Motion", "control": "LAB", "council_type": "metropolitan", "members": [],
               "text": RECORDED, "url": "https://example.org/items/1"}
    source, = build_sources(settings, [passage])
    assert source.title.startswith("Decision record of Barnsley, Full Council (full council), 6 March 2019")
    assert source.card()["decision_record"] is True
    assert f'<p class="small decision-record">{checked.DECISION_PASSAGE}</p>' in checked.sources_list([source.card()])
    # the council's page says it of the meeting
    recent = data.council(BARNSLEY)["recent"]
    assert recent[0]["decisions"] is True
    assert f"({plaintext.NO_MINUTES_BUT_DECISIONS})" in plaintext._minutes_note(recent[0])


def test_minutes_are_marked_as_nothing_but_minutes(settings):  # noqa: F811
    stored(settings, "html")
    data = Data(settings)
    vote = data.vote(f"{BARNSLEY}:1:1:0")
    assert "decision_record" not in vote and "<h2>From the minutes</h2>" in plaintext.vote_text(vote)
    passage = {"record_id": f"{BARNSLEY}:1:1", "gss": BARNSLEY, "date": DAY.isoformat(), "council_name": "Barnsley",
               "committee": "Full Council", "kind": "council", "item_title": "Motion", "item_number": "1.",
               "heading": "Barnsley — 1. Motion", "control": "LAB", "council_type": "metropolitan", "members": [],
               "text": RECORDED, "url": "https://example.org/items/1"}
    source, = build_sources(settings, [passage])
    assert source.title.startswith("Minutes of Barnsley") and "decision_record" not in source.card()
    assert "decisions" not in data.council(BARNSLEY)["recent"][0]


def test_the_instructions_say_how_a_decision_record_is_reported():
    system = system_prompt(date(2026, 11, 30))
    assert f'A result whose title begins "{DECISION_TITLE} of" is the council\'s published record' in system
    assert "never call it minutes" in system
    assert int(INSTRUCTIONS_VERSION) >= 6


# The rating, and the report of missing minutes

LOADED = {"loaded": True, "council_meetings": 40, "from": "2018-05-17", "to": "2026-11-05", "gss": BARNSLEY}


def test_decisions_dont_count_as_minutes_in_the_rating_and_the_reasons_say_what_is_read():
    today = date(2026, 11, 30)
    rating, why = coverage(LOADED | {"with_minutes": 0.55, "with_decisions": 0.3}, 100, 100, today)
    assert rating == "partial"
    assert why[0].startswith("Minutes text for only 55% of meetings")
    assert why[1] == ("For another 30%, which have no minutes, the council’s published decisions are read: they "
                      "say what was decided, but seldom how each member voted.")
    rating, why = coverage(LOADED | {"with_minutes": 0.8, "with_decisions": 0.1}, 100, 100, today)
    assert rating == "full" and why[1].startswith("For another 10%, which have no minutes, the council’s published")
    # nothing is said where there are none, or under half a per cent
    assert coverage(LOADED | {"with_minutes": 0.8}, 100, 100, today)[1] == \
        coverage(LOADED | {"with_minutes": 0.8, "with_decisions": 0.004}, 100, 100, today)[1]
    # a strategic authority's are the authority's
    authority = LOADED | {"type": "strategic_authority", "board_meetings": 9, "with_minutes": 0.5,
                          "with_decisions": 0.4, "created": "2011"}
    assert "the authority’s published decisions" in coverage(authority, 100, 100, today)[1][1]


def test_the_directory_and_the_gaps_report_count_meetings_read_from_decisions(settings):  # noqa: F811
    root = settings.parquet_dir
    old = date.today() - timedelta(days=400)
    store.parquet.write(root, "meetings", BARNSLEY, [
        meeting(1, old, items_with_minutes=1, items_with_decisions=0),
        meeting(2, old, items_with_minutes=0, items_with_decisions=2, minutes_gap="refused"),
        meeting(3, old, items_with_minutes=0, items_with_decisions=0, minutes_gap="no_document"),
        meeting(4, old, items_with_minutes=0, items_with_decisions=1, minutes_gap="no_document")])
    store.parquet.write(root, "attendance", BARNSLEY, attendance(1, old))
    store.parquet.write(root, "items", BARNSLEY, [item(1, 1, old, "Motion", DECIDED, "html")])
    row = next(r for r in Data(settings).directory()["councils"] if r["gss"] == BARNSLEY)
    assert (row["with_minutes"], row["with_decisions"]) == (0.25, 0.5)
    assert any("For another 50%, which have no minutes" in why for why in row["reasons"])
    # they are still meetings without minutes, each under its cause
    line = gaps.council(settings, BARNSLEY, date.today())
    assert (line["without_minutes"], line["refused"], line["no_document"], line["with_decisions"]) == (3, 1, 2, 2)


# The same words on the server's pages and in the app

def test_the_app_and_the_server_say_it_in_the_same_words():
    app = (Path(__file__).parents[1] / "web" / "src" / "format.ts").read_text()

    def constant(name: str) -> str:
        written = re.search(rf"export const {name} =(.*?);\n", app, re.S)[1]
        return "".join(re.findall(r'"([^"]*)"', written))

    assert constant("DECISION_VOTE") == plaintext.DECISION_VOTE
    assert constant("DECISION_PASSAGE") == checked.DECISION_PASSAGE
    assert constant("NO_MINUTES_BUT_DECISIONS") == plaintext.NO_MINUTES_BUT_DECISIONS
