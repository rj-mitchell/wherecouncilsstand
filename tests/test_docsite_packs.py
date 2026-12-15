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


def test_minutes_of_proceedings_in_an_agendas_and_reports_pack():
    """Hartlepool's council (December 2026): the minutes are printed in the next meeting's "Download the Agendas and
    Reports", headed "COUNCIL", "MINUTES OF PROCEEDINGS" and the date on lines of their own, under each page's header
    ("Council - Minutes of Proceedings – 13 July 2023"), up to "The meeting concluded"."""
    assert docsite._PACK.search("Download the Agendas and Reports")
    pack = "\n".join([
        "To approve the minutes of the last meeting of the Council held on 13 July 2023 as the correct record;",
        "d) Minutes of the meetings held by the Fire Authority held on 24 March 2023", "",
        "Council - Minutes of Proceedings – 13 July 2023", "(4)", "COUNCIL", "", "MINUTES OF PROCEEDINGS", "",
        "13 July 2023", "The meeting commenced at 6.00 pm in the Civic Centre",
        "The Ceremonial Mayor (Councillor Ann Other) presiding:", "COUNCILLORS:", "Other", "Another",
        "17. MINUTES OF PROCEEDINGS",
        "The Minutes of Proceedings of the Council held on 16 May 2023, having been laid before the Council.",
        "RESOLVED - That the minutes be confirmed. " * 6,
        "The meeting concluded at 7.50 p.m.", "CEREMONIAL MAYOR", "", "Council – 28 September 2023", "Item 6 report"])
    cut = docsite.minutes_in_pack(pack, date(2023, 7, 13))
    assert cut.startswith("MINUTES OF PROCEEDINGS") and cut.endswith("The meeting concluded at 7.50 p.m.")
    assert docsite.minutes_in_pack(pack, date(2023, 5, 16)) == ""
    # since 2026 "Minutes and Decision Record"; a committee's minutes printed so are not the council's; a meeting
    # abandoned has no closing line, and its minutes end where the next report starts ("Report of:")
    pack = "\n".join([
        "Finance & Corporate Affairs Committee", "Minutes and Decision Record", "26 November 2026",
        "Committee business. " * 20, "Meeting concluded at 4 pm",
        "Extraordinary Council", "", "Minutes and Decision Record", "26 November 2026",
        "Due to unforeseen circumstances it had been agreed that the meeting be abandoned. " * 3, "CEREMONIAL MAYOR",
        "COUNCIL", "10 December 2026", "Report of:  Constitution Committee", "Subject: REVIEW OF THE CONSTITUTION"])
    cut = docsite.minutes_in_pack(pack, date(2026, 11, 26))
    assert cut.startswith("Minutes and Decision Record") and "Committee business" not in cut
    assert cut.endswith("10 December 2026") and "Report of" not in cut
    # an "EXTRACT" of a meeting's minutes, printed as a report's appendix with no closing line, is not read; and a
    # committee's minutes that follow end it, at the line naming the committee
    pack = "\n".join([
        "COUNCIL", "MINUTES OF PROCEEDINGS", "10 July 2024", "Council business. " * 20, "The meeting concluded at 7.40 pm.",
        "Council – 3 October 2024", "9(1) Appendix A", "EXTRACT", "", "COUNCIL", "", "MINUTES OF PROCEEDINGS", "",
        "10 July 2024", "An extract of the council's business. " * 5, "Council – 3 October 2024", "Appendix B",
        "CONSTITUTION COMMITTEE", "", "MINUTES AND DECISION RECORD", "17 SEPTEMBER 2024", "Committee business. " * 5,
        "The meeting concluded at 2.40 pm."])
    cut = docsite.minutes_in_pack(pack, date(2024, 7, 10))
    assert cut.endswith("The meeting concluded at 7.40 pm.") and "extract" not in cut
    assert docsite.minutes_in_pack(pack, date(2024, 9, 17)) == ""
    cut = docsite.minutes_in_pack(pack.replace("EXTRACT", "Appendix"), date(2024, 7, 10))
    assert cut.count("MINUTES OF PROCEEDINGS") == 2 and cut.endswith("Appendix B") and "CONSTITUTION" not in cut and "Committee business" not in cut


def test_a_meetings_own_minutes_are_read_before_any_pack(monkeypatch):
    """Hartlepool's council now and then publishes a meeting's minutes on its own page ("Download the Minutes",
    12 December 2024): those are read, and no pack."""
    from councils.registry import councils
    from councils.sources.docsite import Committee, Document, Meeting

    texts = {"https://x/own": "COUNCIL MINUTES OF PROCEEDINGS 12 December 2024 " + "Agreed. " * 40,
             "https://x/pack": "\n".join(["COUNCIL", "MINUTES OF PROCEEDINGS", "12 December 2024",
                                          "Agreed from the pack. " * 20, "The meeting concluded at 7 p.m."])}
    asked = []

    class Client:
        settings, lists, store = None, None, None

        def document(self, url):
            asked.append(url)
            return texts[url].encode()

    monkeypatch.setattr(docsite.documents, "minutes_text", lambda s, data, f: (data.decode(), "document"))
    monkeypatch.setattr(docsite, "members_attending", lambda *a: [])
    committee = Committee("E06000001", 1, "Full Council", "packs", ("https://x/list",), "")
    pack = Document("Download the Agendas and Reports", "https://x/pack")
    later = [Meeting(date(2025, 2, 20), "https://x/m/2", [pack])]
    res = type("R", (), {"documents_read": 0, "failed": []})()

    def read(own: list) -> dict:
        asked.clear()
        meeting, items, _ = docsite._meeting(Client(), councils()["E06000001"], committee, "council",
                                             Meeting(date(2024, 12, 12), "https://x/m/1", own), later, res)
        return meeting
    m = read([Document("Download the Minutes", "https://x/own")])
    assert m["minutes_document"] == "https://x/own" and asked == ["https://x/own"]
    m = read([Document("Download the Agendas and Reports", "https://x/agenda")])
    assert m["minutes_document"] == "https://x/pack" and asked == ["https://x/pack"]
