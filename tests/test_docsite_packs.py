"""Minutes published only inside a later meeting's papers pack ("packs": Cannock Chase), on made-up packs."""

from datetime import date

from councils.sources import docsite

PACK = """Example District Council
Agenda
3. Minutes
To approve the Minutes of the meeting held on 30 September 2026 (enclosed).
4. Minutes of the Extraordinary Meeting
To approve the Minutes of the Extraordinary Meeting held on 30 September 2026 (enclosed).

Example District Council

Minutes of the Meeting of the Council

Held in the Council Chamber, Civic Centre

On Wednesday 30 September 2026 at 6:00 p.m.

Present

Councillor Ann Other (Chair)

26. Apologies

None received.

Council 30/09/26

19

27. Motion on Wildfires

Resolved: that the motion be agreed.

The meeting closed at 7:13 p.m.

__________________________

Chair

Council 30/09/26

20

Minutes of the Extraordinary Meeting of the Council

On Wednesday 30 September 2026 at 7:20 p.m.

Present

Councillor Ann Other (Chair)

1. Honorary Alderman

Resolved: that the title be conferred.

Item No. 6.1

Allocation of Seats to Committees

Committee: Council

Date of Meeting: 18 November 2026
"""


def test_the_minutes_of_the_meeting_are_cut_out_of_the_pack():
    text = docsite.minutes_in_pack(PACK, date(2026, 9, 30))
    # the agenda's lines asking for the minutes to be approved are no heading
    assert text.startswith("Minutes of the Meeting of the Council")
    assert "To approve" not in text
    # up to the line saying the meeting closed; the page's footer is left out
    assert "The meeting closed at 7:13 p.m." in text and "Council 30/09/26" not in text and "\n19\n" not in text
    # a second meeting held that day is read too, up to the next report
    assert "Resolved: that the title be conferred." in text
    assert "Allocation of Seats" not in text and "Item No." not in text


def test_a_meeting_whose_minutes_the_pack_does_not_hold_gets_none():
    assert docsite.minutes_in_pack(PACK, date(2026, 11, 18)) == ""
    assert docsite.minutes_in_pack(PACK, date(2026, 7, 8)) == ""


def test_a_heading_broken_over_lines():
    pack = ("Minutes of the Meeting of the\n\nCabinet\n\nHeld on Thursday 22 October 2026 at 6:00 p.m.\n\n"
            "Present:\nCouncillor Ann Other\n\n1. Budget\nResolved: that the budget be agreed.\n\n"
            "Meeting closed at 6:45pm\n\nItem No. 5.1\nA report")
    text = docsite.minutes_in_pack(pack, date(2026, 10, 22))
    assert text.startswith("Minutes of the Meeting of the") and text.endswith("Meeting closed at 6:45pm")


def test_the_list_of_a_committee_s_meetings_by_its_match():
    page = """<html><body><main>
    <a href="/council/meetings/agendas-reports-minutes/council/20261118">Council - 18th November 2026</a>
    <a href="/council/meetings/agendas-reports-minutes/scrutiny/20261214">Responsible Council Scrutiny Committee - 14th
    December 2026</a>
    <a href="/council/meetings/agendas-reports-minutes/extraordinary-council/20261208">Extraordinary Council - 8th
    December 2026</a>
    <a href="?page=1">Page 2</a>
    </main></body></html>"""
    url = "https://www.example.gov.uk/committees/council"
    meetings, more = docsite.parse_listing(page, url, "Council", match="^(?:Extraordinary )?Council - ")
    assert meetings == [
        (date(2026, 11, 18), "https://www.example.gov.uk/council/meetings/agendas-reports-minutes/council/20261118"),
        (date(2026, 12, 8),
         "https://www.example.gov.uk/council/meetings/agendas-reports-minutes/extraordinary-council/20261208")]
    assert more == [url + "?page=1"]


def test_a_pack_is_told_by_its_title():
    assert docsite._PACK.search("Full Papers - Council - 18 November 2026")
    assert docsite._PACK.search("Council 9 April 2025 agenda")
    assert not docsite._PACK.search("Housing Revenue Account and General Fund Budgets Reports")


def test_a_date_without_its_year_and_the_exempt_business_left_out():
    pack = ("Minutes of the Meeting of the\n\nCabinet\n\nHeld on Thursday 24 October at 6:00 p.m.\n\nPart 1\n\n"
            "Present:\nCouncillor Ann Other\n\n1. Budget\nResolved: that the budget be agreed.\n\n"
            "Meeting closed at 6:45pm\n\n"
            "Minutes of the Meeting of the\n\nCabinet\n\nHeld on Thursday 24 October at 6:00 p.m.\n\nPart 2\n\n"
            "2. A Personnel Matter\nResolved: that the request be granted.\n\nMeeting closed at 6:50pm\n")
    text = docsite.minutes_in_pack(pack, date(2024, 10, 24))
    assert "the budget be agreed" in text and "Personnel" not in text and "request be granted" not in text
    assert docsite.minutes_in_pack(pack, date(2024, 10, 23)) == ""
