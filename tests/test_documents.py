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
