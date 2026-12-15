"""What a council's page says of meetings without minutes, and of a vote where only one side could be read (the
charity's plan of 7 December 2026, Batch 1, items 4 and 5; docs/DECISIONS.md, 63).

No network: the meetings are made up here, on the fixtures of test_ocr.py."""

import re
from datetime import date, timedelta
from pathlib import Path

from test_ocr import BARNSLEY, DAY, attendance, item, meeting, settings  # noqa: F401 - the fixture

from councils import store
from councils.api import plaintext
from councils.api.data import MINUTES_GAP, Data, coverage, why_no_minutes

WEB = Path(__file__).parents[1] / "web" / "src"


# A vote where only one side could be read

def test_a_side_that_couldnt_be_read_is_never_printed_as_0():
    partial = {"counts": {"for": 70, "against": 0, "abstain": 0}, "partial": True, "outcome": "carried"}
    assert plaintext.counts_text(partial) == "Only one side could be read from the minutes: For 70"
    assert plaintext.latest_result(partial) == "Carried. Only one side could be read from the minutes: For 70."
    assert "Against 0" not in plaintext._short_tally(partial)
    # a vote whose every side was read keeps its 0s: nobody voted against
    whole = {"counts": {"for": 70, "against": 0, "abstain": 0}, "partial": False}
    assert plaintext.counts_text(whole) == "For 70, Against 0, Abstained 0"


def test_the_app_says_couldnt_read_for_an_unread_side():
    tally = (WEB / "components" / "VoteMarks.tsx").read_text()
    assert "partial && !counts[side] ? \"couldn’t read\" : counts[side]" in tally
    for page in ("vote.tsx", "council.tsx"):
        assert "partial={v.partial}" in (WEB / page).read_text(), page


# Why a meeting has no minutes

def test_minutes_not_published_yet_only_for_a_recent_meeting():
    assert plaintext._minutes_note({"items_with_minutes": 0, "gap": "not_yet"}) == " (minutes not published yet)"
    assert plaintext._minutes_note({"items_with_minutes": 0, "gap": "no_document"}) == " (no minutes found)"
    assert plaintext._minutes_note({"items_with_minutes": 0, "gap": "refused"}) == " (we couldn’t read its minutes)"
    assert plaintext._minutes_note({"items_with_minutes": 0, "gap": "scanned"}) == " (we couldn’t read its minutes)"
    assert plaintext._minutes_note({"items_with_minutes": 0}) == " (we couldn’t read its minutes)"
    assert plaintext._minutes_note({"items_with_minutes": 3, "gap": "not_yet"}) == ""


def test_the_app_has_the_same_words():
    app = (WEB / "format.ts").read_text()
    written = re.search(r"export const MINUTES_GAP: Record<string, string> = \{(.*?)\};", app, re.S)[1]
    assert dict(re.findall(r'(\w+): "([^"]*)"', written)) == MINUTES_GAP


def test_each_meeting_and_the_council_say_why(settings):  # noqa: F811
    """Caerphilly's case: old meetings for which no minutes document was found, one cancelled, one recent."""
    root = settings.parquet_dir
    recent = date.today() - timedelta(days=10)
    store.parquet.write(root, "meetings", BARNSLEY, [
        meeting(1, DAY, items_with_minutes=1, minutes_gap="", items_with_decisions=0),
        meeting(2, DAY + timedelta(days=30), minutes_gap="no_document", items_with_decisions=0),
        meeting(3, DAY + timedelta(days=60), minutes_gap="no_document", items_with_decisions=0),
        meeting(4, DAY + timedelta(days=90), minutes_gap="scanned", items_with_decisions=0),
        # a meeting withdrawn is counted as one cancelled ("Withdrawn; (Reserve Budget)": South Gloucestershire)
        meeting(5, DAY + timedelta(days=120), status="Withdrawn; (Reserve Budget)", minutes_gap="",
                items_with_decisions=0),
        meeting(6, recent, minutes_gap="", items_with_decisions=0)])
    store.parquet.write(root, "attendance", BARNSLEY, attendance(1, DAY))
    store.parquet.write(root, "items", BARNSLEY, [item(1, 1, DAY, "Motion", "Agreed.", "html")])
    page = Data(settings).council(BARNSLEY)
    assert {m["date"]: m.get("gap") for m in page["recent"]} == {
        recent.isoformat(): "not_yet", (DAY + timedelta(days=120)).isoformat(): "cancelled",
        (DAY + timedelta(days=90)).isoformat(): "scanned", (DAY + timedelta(days=60)).isoformat(): "no_document",
        (DAY + timedelta(days=30)).isoformat(): "no_document", DAY.isoformat(): None}
    assert page["gaps"] == {"no_document": 2, "scanned": 1, "cancelled": 1, "not_yet": 1}
    assert page["coverage"] == "partial"
    said = " ".join(page["reasons"])
    assert ("Minutes text for only 17% of meetings. Of the 5 without: 2 no minutes document found; 1 cancelled, "
            "postponed or withdrawn; 1 from the last 120 days, whose minutes may not be published yet; 1 minutes that are images of "
            "pages the site couldn’t read.") in said
    assert "often published only as documents" not in said
    text = plaintext.council_text(page)
    assert '<p class="wts-note">Partial coverage: minutes were read for 17% of 6 meetings. Minutes text' in text
    assert "(no minutes found)</li>" in text and "(minutes not published yet)</li>" in text


def test_a_full_council_has_no_note():
    assert plaintext.partial_note({"coverage": "full", "reasons": ["Meetings since May 2018."]}) == ""


def test_the_reason_without_causes_is_only_the_share():
    state, why = coverage({"loaded": True, "council_meetings": 3, "with_minutes": 0.5, "to": date.today().isoformat(),
                           "from": "2018-05-01"}, attendance=10, with_party=10)
    assert state == "partial" and why[0] == "Minutes text for only 50% of meetings."
    assert why_no_minutes({}) == ""


# Caerphilly: the minutes to approve are items of their own under "To approve and sign the following minutes:-"

CAERPHILLY = "W06000018"


def caerphilly_meeting(items: list[tuple[str, list[str]]]) -> str:
    """A Modern.gov meeting record with the items given: (title, its documents' titles). The first test uses the shape
    the plan expected Caerphilly's agendas to have; the next, the shape they really have."""
    agenda = "".join(
        f"<agendaitem><agendaitemid>{n}</agendaitemid><agendaitemtitle>{title}</agendaitemtitle><linkeddocuments>"
        + "".join(f"<linkeddoc><title>{d}</title><url>https://example.org/documents/{n}-{i}.pdf</url></linkeddoc>"
                  for i, d in enumerate(docs))
        + "</linkeddocuments></agendaitem>" for n, (title, docs) in enumerate(items, 1))
    return (f"<meeting><meetingid>9</meetingid><meetingdate>23/01/2024</meetingdate><meetingstatus>Confirmed"
            f"</meetingstatus><agendaitems>{agenda}</agendaitems><attendees/></meeting>")


def test_caerphillys_minutes_are_found_by_the_date_in_their_items_title():
    from lxml import etree

    from councils.sources import documents
    from councils.sources import meeting as meeting_rows

    xml = caerphilly_meeting([
        ("To receive apologies for absence.", []),
        ("Declarations of Interest.", []),
        ("To approve and sign the following minutes:-", []),
        ("Special Council held on 21st November 2023.", ["Minutes"]),
        ("Council held on 5th December 2023.", ["Minutes"]),
        ("Budget Proposals for 2024/25.", ["Report", "Appendix 1"]),
    ])
    ctx = meeting_rows.Context(CAERPHILLY, "Caerphilly Council", "https://democracy.caerphilly.gov.uk", 1, "Council",
                               "council")
    m, _, _ = meeting_rows.rows(etree.fromstring(xml), ctx)
    import json

    attached = json.loads(m["earlier_minutes"])
    assert [(d["item"], d["title"]) for d in attached] == [
        ("Special Council held on 21st November 2023.", "Minutes"), ("Council held on 5th December 2023.", "Minutes")]
    # each earlier meeting finds its own: the documents' titles give no date, their items' titles do
    assert documents.choose(date(2023, 12, 5), [m])["url"].endswith("/5-0.pdf")
    assert documents.choose(date(2023, 11, 21), [m])["url"].endswith("/4-0.pdf")
    assert documents.choose(date(2023, 10, 10), [m]) is None
    # a report after the minutes is never taken for minutes
    assert all("Budget" not in d["item"] for d in attached)


def test_caerphillys_minutes_items_as_its_agendas_really_are():
    """As Caerphilly's cached agendas show (its server, 7 December 2026): the heading items have no title, and each
    minutes item is titled by the meeting and its date, with a document of the same title."""
    import json

    from lxml import etree

    from councils.sources import documents
    from councils.sources import meeting as meeting_rows

    xml = caerphilly_meeting([
        ("To receive apologies for absence.", []),
        ("Declarations of Interest.", []),
        ("", []),
        ("", []),
        ("Cabinet held on 22nd July 2026.", ["Cabinet held on 22nd July 2026."]),
        ("", []),
        ("Cabinet Forward Work Programme.", ["Cabinet Forward Work Programme."]),
        ("Whole Authority Revenue Budget Monitoring Report (Quarter One).", ["Whole Authority Revenue Budget "
                                                                            "Monitoring Report (Quarter One).",
                                                                            "Appendix 1"]),
        ("Votes - Council 29th September 2026.", ["Votes - Council 29th September 2026.", "Agenda Item 4."]),
    ])
    ctx = meeting_rows.Context(CAERPHILLY, "Caerphilly Council", "https://democracy.caerphilly.gov.uk", 1, "Cabinet",
                               "executive")
    m, _, _ = meeting_rows.rows(etree.fromstring(xml), ctx)
    attached = json.loads(m["earlier_minutes"])
    assert [d["title"] for d in attached] == ["Cabinet held on 22nd July 2026."]
    assert documents.choose(date(2026, 7, 22), [m])["url"].endswith("/5-0.pdf")


def test_the_heading_may_be_in_an_untitled_items_text():
    import json

    from lxml import etree

    from councils.sources import meeting as meeting_rows

    xml = caerphilly_meeting([("", []), ("Special Council meeting of 21st November 2023", ["Minutes"])]).replace(
        "<agendaitemtitle></agendaitemtitle>",
        "<agendaitemtitle></agendaitemtitle><agendatext>To approve and sign the following minutes:-</agendatext>", 1)
    ctx = meeting_rows.Context(CAERPHILLY, "Caerphilly Council", "https://democracy.caerphilly.gov.uk", 1, "Council",
                               "council")
    m, _, _ = meeting_rows.rows(etree.fromstring(xml), ctx)
    assert [d["item"] for d in json.loads(m["earlier_minutes"])] == ["Special Council meeting of 21st November 2023"]


def test_a_report_is_not_taken_for_minutes_by_its_date():
    from councils.sources.meeting import MEETING_HELD

    assert MEETING_HELD.match("Council held on 30th June 2026.")
    assert MEETING_HELD.match("Special Council held on 21st November 2023")
    assert not MEETING_HELD.match("Votes - Council 29th September 2026.")
    assert not MEETING_HELD.match("Annual Report of the Statutory Director of Social Services for 2025/26.")
    assert not MEETING_HELD.match("Report on the consultation events held on 3rd and 4th May, and the responses to "
                                  "them, 2026")


def test_a_document_dated_in_its_own_title_still_wins():
    from councils.sources import documents

    later = {"earlier_minutes": '[{"title": "Minutes 05122023", "url": "u1", "item": "Minutes"}, '
                                '{"title": "Minutes", "url": "u2", "item": "Council held on 5th December 2023."}]'}
    assert documents.choose(date(2023, 12, 5), [later])["url"] == "u1"


def test_a_council_partial_for_another_reason_doesnt_say_all_its_minutes_were_read():
    c = {"coverage": "partial", "with_minutes": 1.0, "meetings": 3, "reasons": ["Records start in July 2024."]}
    assert plaintext.partial_text(c) == "Partial coverage. Records start in July 2024."
