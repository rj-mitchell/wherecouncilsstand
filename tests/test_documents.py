"""Minutes published only as a document."""

import json
from datetime import date

from councils.sources.documents import choose, dates_in, split_into_items


def test_dates_in_titles():
    assert date(2023, 11, 1) in dates_in("02 Minutes 011123")
    assert date(2024, 1, 17) in dates_in("Minutes 17 January 2024")
    assert date(2024, 1, 17) in dates_in("Minutes of 17th Jan 2024")
    assert date(2024, 1, 17) in dates_in("Council minutes 17.01.24")
    assert date(2024, 1, 17) in dates_in("2024-01-17 Council minutes")
    assert dates_in("Minutes") == set()


def later(d, *titles):
    return {"date": d, "earlier_minutes": json.dumps([{"title": t, "url": f"u/{t}"} for t in titles])}


def test_choose_by_date():
    ms = [later(date(2024, 2, 21), "02 Minutes 170124", "Minutes of extraordinary meeting 31 January 2024")]
    assert choose(date(2024, 1, 17), ms)["title"] == "02 Minutes 170124"
    assert choose(date(2024, 1, 31), ms)["title"].startswith("Minutes of extraordinary")
    assert choose(date(2023, 12, 1), ms) is None


def test_single_undated_document_only_from_the_next_meeting():
    assert choose(date(2024, 1, 17), [later(date(2024, 2, 21), "Minutes")])["title"] == "Minutes"
    assert choose(date(2024, 1, 17), [later(date(2024, 2, 21)), later(date(2024, 3, 1), "Minutes")]) is None


def test_split_into_items():
    items = [{"item_id": "a", "title": "Apologies for Absence"}, {"item_id": "b", "title": "Declarations of Interest"},
             {"item_id": "c", "title": "Council Tax Support Scheme 2024-25"}]
    text = ("NORTHUMBERLAND COUNTY COUNCIL\n1. APOLOGIES FOR ABSENCE\nApologies were received from Councillor X.\n"
            "2. DECLARATIONS OF INTEREST\nNone.\n3. COUNCIL TAX SUPPORT SCHEME 2024-25\nRESOLVED that the scheme be "
            "approved.")
    parts = split_into_items(text, items)
    assert parts["a"].startswith("APOLOGIES") and "Councillor X" in parts["a"]
    assert parts["c"].endswith("approved.")


def test_split_gives_up_when_titles_are_missing():
    items = [{"item_id": "a", "title": "Something else entirely"}, {"item_id": "b", "title": "Nothing like it"}]
    assert split_into_items("1. Apologies\n2. Minutes", items) is None


# East Dunbartonshire writes six figures year first ("260604 P&R Final"), under an item "Minute of ..." (15 December 2026)

def test_six_figures_are_read_year_first_only_where_that_is_the_latest_day_before_the_agenda():
    # day first, as always, with no agenda date to weigh the two readings against
    assert dates_in("260604 P&R Final") == {date(2004, 6, 26)}
    # year first: 4 June 2026, on an agenda of 10 September 2026 (day first would be 26 June 2004)
    assert dates_in("260604 P&R Final", date(2026, 9, 10)) == {date(2026, 6, 4)}
    # both readings are recent: the later one on or before the agenda (25 June 2026, not 26 June 2025)
    assert dates_in("260625 Council Minute - Final", date(2026, 10, 1)) == {date(2026, 6, 25)}
    # a council writing day first keeps its dates: 25 June 2026, not 26 June 2025
    assert dates_in("Minutes 250626", date(2026, 7, 20)) == {date(2026, 6, 25)}
    assert dates_in("02 Minutes 011123", date(2023, 12, 6)) == {date(2023, 11, 1)}
    # year first would be after the agenda: day first stands
    assert dates_in("Minutes 260625", date(2025, 7, 1)) == {date(2025, 6, 26)}


def test_east_dunbartonshires_minute_is_found_at_the_next_meeting():
    import json as json_
    from datetime import date as d_

    from lxml import etree

    from councils.sources import meeting as meeting_rows

    def agenda(items):
        return "".join(
            f"<agendaitem><agendaitemid>{n}</agendaitemid><agendaitemtitle>{title}</agendaitemtitle><linkeddocuments>"
            + "".join(f"<linkeddoc><title>{d}</title><url>https://example.org/mgConvert2PDF.aspx?ID={n}{i}</url>"
                      "</linkeddoc>" for i, d in enumerate(docs))
            + "</linkeddocuments></agendaitem>" for n, (title, docs) in enumerate(items, 1))

    xml = ("<meeting><meetingid>9</meetingid><meetingdate>01/10/2026</meetingdate><meetingstatus>Confirmed"
           "</meetingstatus><agendaitems>" + agenda([
               ("Sederunt and Apologies", []),
               ("MINUTE FOR APPROVAL", []),
               ("Minute of Council Meeting, 25 June 2026.", ["260625 Council Minute - Final"]),
               ("MINUTES FOR NOTING", []),
               ("Minute of Meeting of the Education Committee, 26 May 2026.", ["260526 Education Ctte Minute"]),
               ("One Minute's Silence", ["Order of service"]),
               ("Treasury Strategy Report 2026/27", ["Treasury Strategy Report 2026/27"]),
           ]) + "</agendaitems><attendees/></meeting>")
    ctx = meeting_rows.Context("S12000045", "East Dunbartonshire Council", "https://example.org", 1,
                               "East Dunbartonshire Council", "council")
    m, _, _ = meeting_rows.rows(etree.fromstring(xml), ctx)
    attached = json_.loads(m["earlier_minutes"])
    assert [d["title"] for d in attached] == ["260625 Council Minute - Final", "260526 Education Ctte Minute"]
    assert choose(d_(2026, 6, 25), [m])["title"] == "260625 Council Minute - Final"
    assert choose(d_(2025, 6, 26), [m]) is None


def test_a_minute_silence_is_not_a_minutes_item():
    from councils.sources.meeting import MINUTES_ITEM

    assert MINUTES_ITEM.search("Minute of Council Meeting, 25 June 2026.")
    assert MINUTES_ITEM.search("MINUTE FOR APPROVAL")
    assert MINUTES_ITEM.search("Minutes")
    assert not MINUTES_ITEM.search("Minute's silence")
    assert not MINUTES_ITEM.search("Minute silence for the late Councillor")


def test_minutes_of_this_meeting_are_the_meetings_own_and_never_an_earlier_ones():
    """Ashford attaches a meeting's own minutes to its own agenda, at a last item "Minutes of this Meeting", beside
    the earlier meeting's at "Minutes" (its web service holds no minutes text before 2023)."""
    import json as json_
    from datetime import date as d_

    from lxml import etree

    from councils.sources import meeting as meeting_rows
    from councils.sources.documents import own_document

    def agenda(items):
        return "".join(
            f"<agendaitem><agendaitemid>{n}</agendaitemid><agendaitemtitle>{title}</agendaitemtitle><linkeddocuments>"
            + "".join(f"<linkeddoc><title>{d}</title><url>https://example.org/mgConvert2PDF.aspx?ID={n}{i}</url>"
                      "</linkeddoc>" for i, d in enumerate(docs))
            + "</linkeddocuments></agendaitem>" for n, (title, docs) in enumerate(items, 1))

    def rows(day, items):
        xml = (f"<meeting><meetingid>9</meetingid><meetingdate>{day}</meetingdate><meetingstatus>Confirmed"
               f"</meetingstatus><agendaitems>{agenda(items)}</agendaitems><attendees/></meeting>")
        ctx = meeting_rows.Context("E07000105", "Ashford Borough Council", "https://example.org", 1, "Cabinet",
                                   "cabinet")
        return meeting_rows.rows(etree.fromstring(xml), ctx)[0]

    july = rows("29/07/2021", [("Apologies", []), ("Minutes", ["Minutes"]), ("Budget Monitoring", ["Report"]),
                               ("Minutes of this Meeting", ["Minutes of this Meeting"])])
    assert [d.get("own", False) for d in json_.loads(july["earlier_minutes"])] == [False, True]
    assert own_document(july)["url"].endswith("ID=40")
    # the meeting before takes the one document at "Minutes", undated, as before; never July's own
    assert choose(d_(2021, 6, 24), [july])["url"].endswith("ID=20")
    # with no "Minutes" document, the meeting before finds nothing (it would have taken July's own minutes)
    alone = rows("29/07/2021", [("Minutes of this Meeting", ["Minutes of this Meeting"])])
    assert choose(d_(2021, 6, 24), [alone]) is None
    # a document there titled with another day is not taken for the meeting's own
    other = rows("29/07/2021", [("Minutes for this Meeting", ["Minutes 24.06.21"])])
    assert own_document(other) is None


# Councils whose minutes documents were missed (15 December 2026): Rochford, Lichfield and Portsmouth

def _meeting(day, items, gss="E07000075", committee="Council"):
    from lxml import etree

    from councils.sources import meeting as meeting_rows

    body = "".join(
        f"<agendaitem><agendaitemid>{n}</agendaitemid><agendaitemtitle>{title}</agendaitemtitle><linkeddocuments>"
        + "".join(f"<linkeddoc><title>{d}</title><url>https://example.org/mgConvert2PDF.aspx?ID={n}{i}</url>"
                  "</linkeddoc>" for i, d in enumerate(docs))
        + "</linkeddocuments></agendaitem>" for n, (title, docs) in enumerate(items, 1))
    xml = (f"<meeting><meetingid>9</meetingid><meetingdate>{day}</meetingdate><meetingstatus>Confirmed"
           f"</meetingstatus><agendaitems>{body}</agendaitems><attendees/></meeting>")
    ctx = meeting_rows.Context(gss, "A Council", "https://example.org", 1, committee, "council")
    return meeting_rows.rows(etree.fromstring(xml), ctx)[0]


def test_a_meetings_own_minutes_among_its_papers_are_found_by_their_day():
    """Rochford's older meetings carry every paper at one item, "Papers": the agenda pack, the reports and the
    meeting's own minutes, titled with its day."""
    from councils.sources.documents import own_document

    june = _meeting("18/06/2024", [("Papers", ["Agenda Pack - Council - 18 June 2024", "Item 8 Report - Budget",
                                               "Minutes - Council - 18 June 2024"])])
    assert own_document(june)["title"] == "Minutes - Council - 18 June 2024"
    # underscores between the figures, and right after the word (Rochford's 2022 meetings)
    old = _meeting("25/10/2022", [("Papers", ["Agenda_ Council - 25_10_2022", "Minutes_ Council - 25_10_2022"])])
    assert own_document(old)["title"] == "Minutes_ Council - 25_10_2022"
    # never another meeting's of the same day, which it may be: none is taken
    assert own_document(june, same_day=True) is None
    # never a pack, a report, confidential minutes, a document with another day, or one with no day
    for title in ("Agenda Pack - Council - 18 June 2024", "Report on the Minutes Procedure 18 June 2024",
                  "Confidential Minutes - Council - 18 June 2024", "Minutes - Council - 21 May 2024",
                  "Minutes - Council - 18 June 2024 (amended 16.07.2024)", "Minutes"):
        assert own_document(_meeting("18/06/2024", [("Papers", [title])])) is None, title
    # nor offered to an earlier meeting as its minutes
    assert choose(date(2024, 5, 21), [june]) is None
    # never on an agenda with a minutes item: a council dating every paper with the meeting's day lays the last
    # meeting's minutes before it so (Hertfordshire's "211019 03 Minutes Last Meeting", beside an item "Minutes")
    herts = _meeting("19/10/2021", [("Agenda", ["211019 02 Summons and Agenda", "211019 03 Minutes"]),
                                    ("Minutes", ["Minutes"])], gss="E10000015")
    assert own_document(herts) is None
    for title in ("211019 03 Minutes", "211019 Minutes Last Meeting", "Item 3 - Minutes 19.10.2021"):
        assert own_document(_meeting("19/10/2021", [("Agenda", [title])])) is None, title
    assert own_document(_meeting("24/09/2018", [("Agenda", ["180924 01 Agenda", "180924 Minutes"])]))["title"] == \
        "180924 Minutes"


def test_the_previous_meetings_minutes_are_told_from_other_committees_at_a_council_agenda():
    """Lichfield's council agenda approves the council's minutes at "To Approve as a Correct Record The Minutes of the
    Previous Meeting", titled by month or not at all, and carries other committees' minutes for noting at items of
    their own."""
    from councils.sources.documents import choose

    def agenda(day, previous):
        return _meeting(day, [("Apologies For Absence (if any)", []),
                              ("To Approve as a Correct Record The Minutes of the Previous Meeting", previous),
                              ("Minutes of the Overview &amp; Scrutiny Committee", ["O&amp;S Minutes 19.12.2023",
                                                                                     "O&amp;S April 2025"]),
                              ("Minutes of the Planning Committee", ["Planning Minutes 15.01.24"])],
                        gss="E07000194")

    dec = agenda("25/02/2025", ["December Council Minutes"])
    assert choose(date(2024, 12, 10), [dec], others=[date(2024, 10, 15), date(2025, 2, 25)])["title"] == \
        "December Council Minutes"
    # not another month's meeting, nor one with another meeting of the committee in that month
    assert choose(date(2024, 11, 5), [dec], others=[date(2025, 2, 25)]) is None
    assert choose(date(2024, 12, 10), [dec], others=[date(2024, 12, 2), date(2025, 2, 25)]) is None
    # nor without the committee's other meetings to tell
    assert choose(date(2024, 12, 10), [dec]) is None
    # two months at one item, each to its own meeting, a meeting between them or not
    two = agenda("15/04/2025", ["February 2025 Council Minutes", "March 2025 Council Minutes"])
    assert choose(date(2025, 3, 18), [two], others=[date(2025, 2, 25), date(2025, 4, 15)])["title"] == \
        "March 2025 Council Minutes"
    assert choose(date(2025, 2, 25), [{"date": date(2025, 3, 18)}, two],
                  others=[date(2025, 3, 18), date(2025, 4, 15)])["title"] == "February 2025 Council Minutes"
    # "O&S April 2025", at another committee's item, is never the council's
    assert choose(date(2025, 4, 15), [agenda("13/05/2025", [])], others=[date(2025, 5, 13)]) is None
    # one document with no date at the item: the meeting before's, from the very next meeting only
    plain = agenda("10/12/2024", ["Council - Minutes of the Previous Meeting"])
    assert choose(date(2024, 10, 15), [plain], others=[])["title"] == "Council - Minutes of the Previous Meeting"
    assert choose(date(2024, 7, 9), [{"date": date(2024, 10, 15)}, plain], others=[]) is None
    # a year given must be the meeting's
    assert choose(date(2024, 2, 27), [agenda("16/04/2024", ["February 2025 Full Council Minutes"])],
                  others=[]) is None


def test_portsmouths_record_of_the_previous_decision_meeting_is_its_minutes_item():
    from councils.sources.meeting import MINUTES_ITEM

    assert MINUTES_ITEM.search("Record of Previous Decision Meeting - 9 January 2024")
    assert MINUTES_ITEM.search("Record of the last meeting")
    assert not MINUTES_ITEM.search("Record of Decisions of the Cabinet Member for Housing")
    cabinet = _meeting("06/02/2024", [("Record of Previous Decision Meeting - 9 January 2024",
                                       ["Record of previous decision meeting - 9 January 2024"]),
                                      ("Council Tax Support Fund", ["Council Tax Support Fund"])], gss="E06000044")
    assert choose(date(2024, 1, 9), [cabinet])["title"] == "Record of previous decision meeting - 9 January 2024"


def test_a_paper_at_a_minutes_item_is_never_taken_for_the_minutes():
    """Portsmouth's council agendas attach the reports and amendments of the meeting whose minutes they approve, dated
    with its day, at the item approving them."""
    def item(day, title, docs):
        return _meeting(day, [(title, docs)], gss="E06000044")

    feb = item("16/03/2021", "To approve as a correct record the Minutes of the Ordinary Council meeting held on 9 "
                             "February 2021", ["1. Report - Capital Strategy Report March 2021 9-2-21 FINAL",
                                               "Item 2 - Draft Feb92021council Minutes"])
    assert choose(date(2021, 2, 9), [feb])["title"] == "Item 2 - Draft Feb92021council Minutes"
    march = item("19/05/2020", "Minutes of the Ordinary Council meeting held on 17 March 2020",
                 ["Proposition (Agenda Items 9 through to 14, to be taken together)- Appointments",
                  "Allocation of Committee seats 2020-2021"])
    assert choose(date(2020, 3, 17), [march]) is None
    # a document bearing the item's own title is still taken (Caerphilly)
    held = item("01/10/2026", "Cabinet held on 22nd July 2026.", ["Cabinet held on 22nd July 2026."])
    assert choose(date(2026, 7, 22), [held])["title"] == "Cabinet held on 22nd July 2026."


def test_a_document_dated_with_the_day_of_two_meetings_is_taken_only_where_it_is_the_one():
    both = _meeting("08/12/2020", [("To approve as a correct record the Minutes of the Extraordinary and Ordinary "
                                    "Council meetings held on 10 November 2020",
                                    ["draft  Extraordinary Minutes - 10 Nov 20 - Copy",
                                     "draft Ordinary Minutes - 10 Nov 20"])], gss="E06000044")
    day = date(2020, 11, 10)
    assert choose(day, [both], others=[day, date(2020, 12, 8)]) is None
    assert choose(day, [both], others=[date(2020, 12, 8)])["title"].startswith("draft  Extraordinary")
    one = _meeting("08/12/2020", [("Minutes", ["Minutes 10 Nov 20"])])
    assert choose(day, [one], others=[day])["title"] == "Minutes 10 Nov 20"
    # nor by any rule but its own date
    assert choose(day, [_meeting("08/12/2020", [("Minutes", ["Minutes"])])], others=[day]) is None


def test_the_year_mistyped_in_january_is_read_from_the_item():
    pr = _meeting("22/02/2024", [("To agree the public minutes of the Policy and Resources Committee meeting held on "
                                  "18 January 2024", ["P&amp;R Public DRAFT Mins 18.01.23"]),
                                 ("* To note the public minutes of the Capital Buildings Board meeting on 22 November "
                                  "2023", ["CBB APPROVED Public Mins 22.11.22"])], gss="E09000001")
    assert choose(date(2024, 1, 18), [pr])["title"] == "P&R Public DRAFT Mins 18.01.23"
    # never another day and month, nor at an item that doesn't give the meeting's day
    assert choose(date(2023, 11, 22), [pr]) is None
    assert choose(date(2024, 1, 19), [pr]) is None


def test_days_alone_under_a_minutes_heading_are_minutes_items():
    """The City of London's Court of Common Council: a heading "Minutes" with no document, then an item for each
    meeting, titled by its day alone."""
    court = _meeting("15/01/2026", [("Minutes", []), ("9 October 2025", ["October 2025 Public Court Minutes"]),
                                    ("12 December 2025", ["CoCo Public Minutes - December 2025 (DRAFT) x"]),
                                    ("Non-Public Minutes", []), ("Mayoral Engagements", []),
                                    ("15 March 2026", ["Calendar"])], gss="E09000001")
    assert choose(date(2025, 12, 12), [court])["title"] == "CoCo Public Minutes - December 2025 (DRAFT) x"
    assert choose(date(2025, 10, 9), [court])["title"] == "October 2025 Public Court Minutes"
    assert choose(date(2026, 3, 15), [court]) is None


def test_meetings_not_held():
    from councils.sources.documents import NOT_HELD

    for status in ("Cancelled", "Confirmed; Cancelled", "Postponed", "Moved; moved to 19 June",
                   "Moved; This meeting has been moved to 20 October", "Withdrawn; (Reserve Budget)",
                   "Confirmed; Gohiriwyd"):
        assert NOT_HELD.search(status), status
    for status in ("Confirmed", "Moved", "Confirmed; Special", "New; Rescheduled"):
        assert not NOT_HELD.search(status), status


# Kirklees, Edinburgh, Torfaen, Bristol and South Gloucestershire (15 December 2026)

def test_minutes_items_named_by_their_body_or_a_date():
    from councils.sources.meeting import MINUTES_ITEM

    assert MINUTES_ITEM.search("Minute - 28 August 2025")
    assert MINUTES_ITEM.search("Minute 12.03.20")
    assert MINUTES_ITEM.search("Confirmation of Cabinet minutes - 08/09/2020 / Cadarnhau cofnodion y Cabinet")
    assert MINUTES_ITEM.search("Approval of the Council Minutes")
    # minutes of business taken in private are never read for the site
    assert not MINUTES_ITEM.search("Confirmation of Exempt Cabinet Minutes - 24/11/2020")
    assert not MINUTES_ITEM.search("Confirmation of Cabinet Exempt minutes")
    assert not MINUTES_ITEM.search("Approval of confidential minutes")
    # still no minute's silence, and no minute of agreement inside another title
    assert not MINUTES_ITEM.search("One Minute silence, 5 May 2020")
    assert not MINUTES_ITEM.search("Supplementary Agreement to Minute of Agreement for the City Region Deal")


def test_a_minute_under_the_committees_own_name_is_its_minutes_and_another_bodys_is_not():
    m = _meeting("30/06/2020", [
        ("City of Edinburgh Council - Minute of 12 March 2020", ["Item 4.1 - The City of Edinburgh Council - Minute"]),
        ("Culture and Communities Committee - Minute of 28 January 2020", ["Item 4.3 - Culture and Communities"]),
        ("Leader's Report", ["Leader's Report"]),
    ], gss="S12000036", committee="City of Edinburgh Council")
    assert [d["title"] for d in json.loads(m["earlier_minutes"])] == [
        "Item 4.1 - The City of Edinburgh Council - Minute"]
    assert choose(date(2020, 3, 12), [m])["url"].endswith("ID=10")
    assert choose(date(2020, 1, 28), [m]) is None


def test_a_day_and_month_without_a_year_is_the_latest_such_day_before_the_agenda():
    november = later(date(2026, 11, 10), "Full Council 8 Sep Draft Minutes")
    assert choose(date(2026, 9, 8), [november])["title"] == "Full Council 8 Sep Draft Minutes"
    assert choose(date(2025, 9, 8), [november]) is None
    # so dated, it is no undated document to give the last meeting before, whatever its day
    assert choose(date(2026, 10, 1), [november]) is None
    assert choose(date(2025, 10, 16), [later(date(2026, 1, 20), "16 October Minutes")])["title"] == "16 October Minutes"
    # not where the committee met twice that day (Bristol's two full councils of 10 November 2026)
    assert choose(date(2026, 9, 8), [november], [date(2026, 9, 8)]) is None


def _council(d, committee, *docs):
    """A full council meeting held (Kirklees keeps its annual and extraordinary councils as committees of their own),
    with the documents attached for approving earlier minutes: (title, item)."""
    return {"date": d, "committee_id": committee, "kind": "council", "status": "Confirmed", "earlier_minutes":
            json.dumps([{"title": t, "url": f"u/{d}/{n}", "item": i} for n, (t, i) in enumerate(docs)])}


def test_a_council_meetings_minutes_approved_under_another_committee():
    from councils.sources.documents import choose_elsewhere

    annual = _council(date(2021, 5, 19), 2, ("7. Minutes 17.03.21", "Minutes of the Ordinary Meeting of the Council"))
    july = _council(date(2021, 7, 14), 1, ("1. 19.05.21 Annual Council", "Minutes of Previous Meeting"),
                    ("12. Minutes 18.11.20", "Minutes of Cabinet and Cabinet Committee - Local Issues"),
                    ("Minutes 2021-05-19", "Minutes of Other Committees"))
    # March's ordinary council, approved at May's annual council; May's at July's ordinary one, not the other
    # committee's minutes of the same day
    assert choose_elsewhere(date(2021, 3, 17), [annual, july])["title"] == "7. Minutes 17.03.21"
    assert choose_elsewhere(date(2021, 5, 19), [july])["title"] == "1. 19.05.21 Annual Council"
    # only at an item naming no other body
    assert choose_elsewhere(date(2020, 11, 18), [july]) is None
    # never an undated document
    undated = _council(date(2021, 7, 14), 1, ("Minutes of Previous Meeting", "Minutes of Previous Meeting"))
    assert choose_elsewhere(date(2021, 5, 19), [undated]) is None
    # two documents of the day: neither is taken
    two = _council(date(2021, 7, 14), 1, ("19.05.21 minutes", "Minutes"), ("19.05.21 Annual", "Minutes"))
    assert choose_elsewhere(date(2021, 5, 19), [two]) is None


def test_no_undated_document_where_the_caller_says_another_meeting_came_between():
    october = _council(date(2019, 10, 16), 1, ("$$Minutes", "Minutes of Previous Meeting"),
                       ("03. Minutes 16.07.19", "Minutes of Cabinet"))
    assert choose(date(2019, 9, 18), [october])["title"] == "$$Minutes"
    assert choose(date(2019, 9, 18), [october], undated=False) is None
    assert choose(date(2019, 9, 18), [later(date(2019, 10, 16), "Minutes")], undated=False) is None
    # a dated document is still taken
    assert choose(date(2019, 7, 16), [october], undated=False)["title"] == "03. Minutes 16.07.19"


def test_the_load_looks_under_another_council_committee(tmp_path, monkeypatch):
    from dataclasses import replace

    from councils import ingest
    from councils.config import load_settings
    from councils.sources import documents

    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    settings = replace(load_settings(), data_dir=tmp_path)

    def stored(mid, d, committee, kind="council", em=""):
        return {"meeting_id": f"X:{mid}", "gss": "X", "date": d, "year": d.year, "committee_id": committee,
                "kind": kind, "status": "Confirmed", "items_with_minutes": 0, "earlier_minutes": em,
                "minutes_gap": "", "minutes_document": "", "items_with_decisions": 0}

    class Site:
        council = "X"

        def has_document(self, url):
            return False

        def document(self, url):
            return b"%PDF"

    monkeypatch.setattr(documents, "pdf_text", lambda data: "The minutes of the meeting. " * 20)
    em = json.dumps([{"title": "1. 19.05.21 Annual Council", "url": "u/1", "item": "Minutes of Previous Meeting"}])
    rows = [stored(1, date(2021, 5, 19), 2), stored(2, date(2021, 7, 14), 1, em=em)]
    ingest._minutes_from_documents(settings, Site(), rows, [], ingest.Result("X"))
    assert (rows[0]["minutes_document"], rows[0]["minutes_gap"]) == ("u/1", "")
    # with a cabinet held the same day, whose minutes the document might be, it is not taken
    rows = [stored(1, date(2021, 5, 19), 2), stored(2, date(2021, 7, 14), 1, em=em),
            stored(3, date(2021, 5, 19), 3, kind="cabinet")]
    ingest._minutes_from_documents(settings, Site(), rows, [], ingest.Result("X"))
    assert (rows[0]["minutes_document"], rows[0]["minutes_gap"]) == ("", "no_document")
    # March's ordinary council: the one undated document at July's is not March's, with May's annual council between
    undated = json.dumps([{"title": "Minutes", "url": "u/2", "item": "Minutes of Previous Meeting"}])
    rows = [stored(1, date(2021, 3, 17), 1), stored(2, date(2021, 5, 19), 2),
            stored(3, date(2021, 7, 14), 1, em=undated)]
    ingest._minutes_from_documents(settings, Site(), rows, [], ingest.Result("X"))
    assert [r["minutes_document"] for r in rows] == ["", "", ""]
    rows = [stored(1, date(2021, 3, 17), 1), stored(3, date(2021, 7, 14), 1, em=undated)]
    ingest._minutes_from_documents(settings, Site(), rows, [], ingest.Result("X"))
    assert rows[0]["minutes_document"] == "u/2"


def test_minutes_decisions_of_this_meeting_are_the_meetings_own():
    """Bolton attaches each meeting's own minutes to its own agenda at "Minutes (decisions) of this meeting"
    ("minsfeb25" on 12 February 2025's), beside the last meeting's at "Minutes of the last meeting". Read as an
    earlier meeting's, each was offered to the meeting before (16 December 2026)."""
    from councils.sources.documents import own_document

    feb = _meeting("12/02/2025", [("Council Summons", ["Council Summons"]),
                                  ("Minutes (decisions) of this meeting", ["minsfeb25"]),
                                  ("Budget Report 2025-2027", ["Budget Report"])], gss="E08000001")
    assert own_document(feb)["title"] == "minsfeb25"
    assert choose(date(2025, 1, 15), [feb]) is None         # never January's
