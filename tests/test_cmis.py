"""The CMIS reader (sources/cmis.py), on pages saved from Norwich, Sunderland, Warwick and Nottinghamshire's sites
(November 2026), trimmed of their scripts and styles."""

import json
from datetime import date
from pathlib import Path

import pytest

from councils.config import load_settings
from councils.sources import cmis, robots

FIX = Path(__file__).parent / "fixtures" / "cmis"
NORWICH = "https://cmis.norwich.gov.uk/live"
SUNDERLAND = "https://committees.sunderland.gov.uk/committees/cmis5"


def page(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def test_committees_are_found_on_the_committees_page():
    found = {c.id: c.title for c in cmis.committee_links(page("norwich_committees.html"), f"{NORWICH}/Committees.aspx")}
    assert found[2] == "Council" and found[1] == "Cabinet" and len(found) == 19


def test_other_pages_of_committees_are_followed_but_not_years_before_the_start():
    pages = cmis.committee_pages(page("sunderland_home.html"), f"{SUNDERLAND}/", SUNDERLAND)
    assert f"{SUNDERLAND}/CommitteesandNotices/CommitteesfromMay2016.aspx" in pages
    assert cmis._before(f"{SUNDERLAND}/CommitteesandNotices/2015-16.aspx", date(2018, 5, 1))
    assert not cmis._before(f"{SUNDERLAND}/CommitteesandNotices/CommitteesfromMay2016.aspx", date(2018, 5, 1))


def test_a_committees_meetings_are_paged_by_postback():
    text = page("sunderland_committee_1966.html")
    url = f"{SUNDERLAND}/CommitteesandNotices/CommitteesfromMay2016/tabid/140/ctl/ViewCMIS_CommitteeDetails/mid/585/id/1966/Default.aspx"
    refs = cmis.meeting_links(text, url)
    assert (refs[0].id, refs[0].committee_id, refs[0].date) == (11503, 1966, date(2026, 3, 4))
    assert cmis.pager(text, "gridMeetings") == (9, 10)
    assert cmis.pager_target(text, "gridMeetings", 8).endswith("gridMeetings$ctl00$ctl03$ctl01$ctl09")
    form = cmis.form_fields(text)
    assert "__VIEWSTATE" in form and not any(k.endswith("btnSubmitMeetingsFilter") for k in form)


def test_a_meeting_page_with_an_agenda_and_its_own_minutes():
    p = cmis.meeting_page(page("norwich_meeting_1506.html"), f"{NORWICH}/x")
    assert (p["committee"], p["date"], p["status"], p["location"]) == ("Council", date(2026, 1, 27), "Occurred",
                                                                       "Council chamber")
    numbers = [it["number"] for it in p["items"]]
    assert numbers[:4] == ["1", "2", "3", "4"] and "11D" in numbers
    assert p["items"][3]["title"] == "Minutes" and p["items"][8]["is_decision"]
    assert p["items"][0]["agenda_text"] == "To receive apologies for absence"
    own = cmis.own_minutes(cmis.all_documents(p), p["date"])
    assert own["title"] == "Minutes of the Full Council meeting held on 27 January 2026"
    # the minutes approved at item 4 are the previous meeting's, offered to it
    assert [d["title"] for d in cmis.earlier_minutes(p, p["date"])] == ["Minutes"]
    status = {a["name"]: a["attendance"] for a in p["attendance"]}
    assert status["Councillor Caroline Ackroyd"] == "Present" and status["Councillor Toby Bolton"] == "Apologies"
    assert status["Councillor Ash Haynes"] == "Absent"
    assert cmis.pager(page("norwich_meeting_1506.html"), "gridAttended") == (1, 2)   # 32 attended, 25 a page
    assert p["declarations"] == [{"name": "Councillor Adam Giles", "person_id": "163", "item": "11B"}]


def test_meeting_rows_have_the_columns_of_the_modern_gov_path():
    ref = cmis.MeetingRef(1506, 2, date(2026, 1, 27), f"{NORWICH}/m1506")
    committee = cmis.CommitteeRef(2, "Council", f"{NORWICH}/c2")
    m, items, att = cmis.meeting_rows("E07000148", "Norwich City Council", committee, "council", ref,
                                      page("norwich_meeting_1506.html"))
    m.pop("_documents"), m.pop("_own_documents")
    assert set(m) == {"meeting_id", "gss", "council", "committee_id", "committee_title", "kind", "date", "year",
                      "status", "location", "webcast", "minutes_published", "items", "items_with_minutes",
                      "earlier_minutes", "minutes_document", "attendees", "url", "minutes_gap",
                      "items_with_decisions"}
    assert set(items[0]) == {"item_id", "meeting_id", "gss", "date", "year", "position", "number", "title",
                             "agenda_text", "minutes_text", "minutes_source", "vote_tables", "is_decision",
                             "is_restricted", "is_call_in", "declaration_count", "documents", "url"}
    att[0].pop("_person_url")
    assert set(att[0]) == {"meeting_id", "gss", "date", "year", "member_id", "member_type", "name", "role",
                           "attendance", "party_label", "ward"}
    assert m["meeting_id"] == "E07000148:1506" and items[0]["item_id"] == "E07000148:1506:0"
    assert att[0]["member_id"] == "34"                      # CMIS's own id for the councillor
    assert next(i for i in items if i["number"] == "11B")["declaration_count"] == 1
    assert json.loads(m["earlier_minutes"])[0]["title"] == "Minutes"


def test_a_meeting_page_with_no_agenda_and_paged_attendance():
    """Sunderland enters no agenda items: the minutes are a document at the next meeting."""
    text = page("sunderland_meeting_9690.html")
    p = cmis.meeting_page(text, f"{SUNDERLAND}/x")
    assert p["items"] == [] and p["date"] == date(2019, 3, 6)
    assert cmis.pager(text, "gridAttended") == (1, 3)
    later = cmis.meeting_page(page("sunderland_meeting_9691.html"), f"{SUNDERLAND}/x")
    docs = cmis.earlier_minutes(later, later["date"])
    meetings = [{"date": later["date"], "earlier_minutes": json.dumps(docs)}]
    assert cmis.documents.choose(date(2019, 3, 6), meetings)["title"].endswith("held on 6 March 2019")
    more = cmis._root(page("sunderland_meeting_11503_attended_2.html"))
    assert cmis.pager(more, "gridAttended") == (2, 3)
    assert len(cmis.grid_attendance(more, "gridAttended", SUNDERLAND)) == 25


def test_document_titles_written_as_one_word_are_spaced_so_their_date_is_read():
    """Sunderland, 2021-22: "02-MinutesOfLastMeetingHeldOn3March2021"."""
    title = cmis.spaced("02-MinutesOfLastMeetingHeldOn3March2021")
    assert title == "02-Minutes Of Last Meeting Held On 3 March 2021"
    assert cmis.documents.dates_in(title) == {date(2021, 3, 3)} and cmis._is_minutes(title)
    assert cmis.spaced("Motion 11B - Green Amendment") == "Motion 11B - Green Amendment"
    assert cmis.spaced("Minutes 3rd March 2021") == "Minutes 3rd March 2021"


def test_variants_without_councillor_titles_and_with_exempt_sections():
    w = cmis.meeting_page(page("warwick_meeting_5272.html"), "https://estates10.warwickdc.gov.uk/cmis/x")
    assert w["attendance"][0]["name"] == "Kyn Aizlewood" and w["items"] == []
    assert cmis.own_minutes(cmis.all_documents(w), w["date"])["title"] == "Minutes Additonal Council 15 July 2026"
    n = cmis.meeting_page(page("nottinghamshire_meeting_5865.html"), "https://www.nottinghamshire.gov.uk/dms/x")
    assert n["committee"] == "Full Council" and n["webcast"]
    assert n["items"][0]["title"] == "Minutes of the meeting held on 7 December 2023"


def test_party_on_the_date_from_the_councillors_page():
    history = cmis.party_history(page("sunderland_person_1629.html"))
    assert history == [("Labour", date(2012, 5, 3), date(2016, 5, 4)), ("Labour", date(2016, 5, 5), date(2021, 5, 5))]
    assert cmis.on_date(history, date(2019, 3, 6)) == "Labour"
    assert cmis.on_date(history, date(2022, 1, 1)) == ""          # not a councillor then: never guessed
    norwich = cmis.party_history(page("norwich_person_34.html"))
    assert cmis.on_date(norwich, date(2026, 1, 27)) == "Liberal Democrats"
    assert cmis.on_date(cmis.party_history(page("norwich_person_34.html"), "grdRadWardHistory"),
                        date(2026, 1, 27)) == "Eaton"


def test_a_minutes_pdf_with_offsets_cmis_got_wrong_is_read():
    data = (FIX / "sunderland_minutes_2019-03-06.pdf").read_bytes()
    assert len(cmis.documents.pdf_text(data).strip()) < 200      # pdfminer alone can't
    text = cmis.pdf_text(data)
    assert "WEDNESDAY 6 MARCH 2019" in text
    present = cmis.present_list(text)
    assert present[0] == ("L Scanlan", "Mayor") and ("D Dixon", "") in present and len(present) == 57


def test_present_list_written_as_a_paragraph():
    text = ("Present:\n\nMINUTES\n\nFull Council\n\nTuesday, 27 January 2026\n\nCouncillors Kendrick (Lord Mayor), "
            "Wright (Deputy Lord Mayor), \nAckroyd, Caine, Sands \n(M), Sands (S), Worley-Smith \nand Young\n\n"
            "Apologies:\n\nCouncillors Bolton")
    assert cmis.present_list(text) == [("Kendrick", "Lord Mayor"), ("Wright", "Deputy Lord Mayor"), ("Ackroyd", ""),
                                       ("Caine", ""), ("Sands (M)", ""), ("Sands (S)", ""), ("Worley-Smith", ""),
                                       ("Young", "")]


def test_present_list_under_a_heading_with_no_colon_and_roles_after_names():
    # North Lanarkshire's minutes documents (2018 to 2022, whose meetings' pages record no attendance): "PRESENT" on a
    # line of its own, and a role after a comma. Before, no list was read, so no member was recorded at these meetings
    # and none of their 179 declarations of interest was matched to a councillor.
    text = ("A Meeting of the POLICY AND RESOURCES COMMITTEE\n\nPRESENT\n\nCouncillor Logue, Convener; Councillor "
            "Kelly, Vice−Convener; Councillor H. McVey, Vice−Convener;\nCouncillors Bonnar, Burgess, Carragher, "
            "Di  Mascio and T. Johnston.\n\nCHAIR\n\nCouncillor Logue (Convener) presided.\n\nIN  ATTENDANCE\n\nThe "
            "Chief Executive; Democratic Services Manager.\n\nAPOLOGIES\n\nCouncillors Baird and Beveridge.\n\n"
            "DECLARATIONS OF INTEREST\n\nCouncillor H. McVey declared an interest in respect of paragraph 14.")
    assert cmis.present_list(text) == [("Logue", "Convener"), ("Kelly", "Vice-Convener"),
                                       ("H. McVey", "Vice-Convener"), ("Bonnar", ""), ("Burgess", ""),
                                       ("Carragher", ""), ("Di Mascio", ""), ("T. Johnston", "")]
    # two names before a role in the plural: the role is neither's alone, and is no name
    plural = "PRESENT\n\nCouncillor Logue, Convener; Councillors Kelly and H. McVey, Vice-Conveners; Councillor Bonnar.\n"
    assert cmis.present_list(plural) == [("Logue", "Convener"), ("Kelly", ""), ("H. McVey", ""), ("Bonnar", "")]
    meeting = {"meeting_id": "X:1", "gss": "X", "date": date(2018, 6, 7), "year": 2018, "items_with_minutes": 0,
               "attendees": 0}
    attendance: list[dict] = []
    cmis.apply_minutes(meeting, [], attendance, text, "https://x/doc")
    assert meeting["attendees"] == 8 and ("h-mcvey", "Councillor H. McVey") in [(a["member_id"], a["name"])
                                                                                for a in attendance]


def test_minutes_document_fills_the_items_or_one_minutes_item():
    meeting = {"meeting_id": "X:1", "gss": "X", "date": date(2019, 3, 6), "year": 2019, "items_with_minutes": 0,
               "attendees": 0}
    attendance: list[dict] = []
    extra = cmis.apply_minutes(meeting, [], attendance, "Present: Councillors Atkinson, Ball and Dixon, D\n\n"
                               "1. Minutes\n" + "The minutes were agreed. " * 20, "https://x/doc")
    assert [i["title"] for i in extra] == ["Minutes"] and meeting["items_with_minutes"] == 1
    assert meeting["minutes_document"] == "https://x/doc" and meeting["minutes_published"]
    # no attendance on the site: the "Present:" list, with ids made from the names
    assert [(a["member_id"], a["name"]) for a in attendance] == [
        ("atkinson", "Councillor Atkinson"), ("ball", "Councillor Ball"), ("d-dixon", "Councillor D Dixon")]


@pytest.fixture
def robots_txt(monkeypatch):
    def serve(text):
        class R:
            status_code, headers = 200, {"content-type": "text/plain"}

        R.text = text
        monkeypatch.setattr(robots.httpx, "get", lambda *a, **k: R())
        robots._parser.cache_clear()
    # these tests are of reading robots.txt with its rules obeyed ([robots] obey, off in config/settings.toml)
    monkeypatch.setattr(robots, "obeyed", lambda: True)
    yield serve
    robots._parser.cache_clear()


def test_a_site_whose_robots_txt_forbids_crawling_is_not_read(robots_txt, tmp_path, monkeypatch):
    """Civica's hosted sites (*.cmis.uk.com) forbid all crawling."""
    from councils.registry import Council

    robots_txt("User-agent: *\nDisallow: /\n")
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    council = Council("E07000196", "SST", "South Staffordshire Council", "england", "district", "E12000005",
                      "https://southstaffs.cmis.uk.com", "robots", "cmis")
    res, meetings, items, attendance = cmis.fetch(load_settings(), council, date(2018, 5, 1), date(2026, 11, 5))
    assert res.error == "robots.txt forbids crawling" and meetings == items == attendance == []


def test_robots_rules_are_matched_ignoring_case(robots_txt, tmp_path, monkeypatch):
    """Nottinghamshire's robots.txt forbids its documents, /DMS/Document.ashx; the (IIS) site serves every case."""
    robots_txt("User-agent: *\nDisallow: /umbraco/\nDisallow: /DMS/Document.ashx\n")
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    with cmis.Client(load_settings(), "E10000024", "https://www.nottinghamshire.gov.uk/dms") as c:
        assert c.allowed("https://www.nottinghamshire.gov.uk/dms/Meetings.aspx")
        assert not c.allowed("https://www.nottinghamshire.gov.uk/DMS/Document.ashx?a=1")
        assert not c.allowed("https://www.nottinghamshire.gov.uk/dms/document.ashx?a=1")


def test_a_rule_for_this_crawler_by_name_is_honoured(robots_txt, tmp_path, monkeypatch):
    """A council that lets us in with "User-agent: WhereCouncilsStand" (as our letters ask) must be read, though
    everyone else is still kept out; robotparser alone would match the rule against "Mozilla"."""
    robots_txt("User-agent: WhereCouncilsStand\nAllow: /\n\nUser-agent: *\nDisallow: /\n")
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    settings = load_settings()
    ua = settings.modgov["user_agent"]
    assert robots.robot_name(ua) == "WhereCouncilsStand"
    assert robots.allowed("https://essex.cmis.uk.com/essexcmis5/Meetings.aspx", ua)
    robots_txt("User-agent: *\nDisallow: /\n")
    assert not robots.allowed("https://essex.cmis.uk.com/essexcmis5/Meetings.aspx", ua)


def test_a_date_after_other_numbers_in_a_title_is_read():
    """Sunderland: "03-01 Minutes 15 May 2024" was read as "01 minutes 15", and the date missed (documents.py)."""
    assert cmis.documents.dates_in("03-01 Minutes 15 May 2024") == {date(2024, 5, 15)}
    assert cmis.documents.dates_in(cmis.spaced("03-01 Minutesof Last Meeting-19 th June 2024")) == {date(2024, 6, 19)}


def test_minutes_titled_without_a_year_are_matched_to_the_meeting_before():
    """Warwick: "Item 03 - Public Minutes of 7 December Cabinet meeting", at the meeting of 9 February 2023."""
    later = [{"date": date(2023, 2, 9), "docs": [
        {"title": "Item 03 - Public Minutes of 7 December Cabinet meeting", "url": "a"},
        {"title": "Item 03 - Appendices to Minute Number 64", "url": "b"}]}]
    assert cmis.choose(date(2022, 12, 7), later)["url"] == "a"
    assert cmis.choose(date(2022, 11, 2), later) is None
    assert not cmis._is_minutes("Item 03 - Appendices to Minute Number 64")
    own = [{"title": "Public Minutes of 9 February Cabinet meeting", "url": "c"}]
    assert cmis.own_minutes(own, date(2023, 2, 9))["url"] == "c"


def test_a_committees_pages_are_walked_back_to_the_start_date():
    first, page8 = page("sunderland_committee_1966.html"), page("sunderland_committee_1966_page8.html")
    posted = []

    class FakeClient:
        council = "E08000024"

        def cached(self, name, expect=None):
            return None

        def page(self, name, url, refresh=False, max_age_days=None, postback=None, expect=None):
            if postback is None:
                return first, True
            posted.append(postback[1])
            return page8, True

    committee = cmis.CommitteeRef(1966, "Council", f"{SUNDERLAND}/c1966")
    refs = cmis.list_meetings(FakeClient(), committee, date(2025, 6, 1), date(2026, 4, 1))
    assert posted == ["dnn$ctr585$ViewCommitteeDetails$gridMeetings$ctl00$ctl03$ctl01$ctl09"]   # page 8, once
    assert [r.id for r in refs] == [11499, 11500, 11501, 11502, 11503, 11699, 11504]


def test_a_committee_whose_meetings_cant_be_listed_stores_nothing(tmp_path, monkeypatch):
    """Sunderland loaded with its Cabinet but not its Council (November 2026): a listing that fails is tried again,
    and if it fails twice the council isn't stored half-loaded, so the next load tries again."""
    from councils.registry import Council

    class FakeClient:
        requests = 0

        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def allowed(self, url):
            return True

    council_ref = cmis.CommitteeRef(1, "Council", "https://x.example/c1")
    cabinet_ref = cmis.CommitteeRef(2, "Cabinet", "https://x.example/c2")
    calls = {"Council": 0}

    def listing(client, committee, start, end, refresh=False):
        if committee.title == "Council":
            calls["Council"] += 1
            if calls["Council"] <= fails:
                raise cmis.CmisError("asked for page 3, got 1")
        return []

    monkeypatch.setattr(cmis, "Client", FakeClient)
    monkeypatch.setattr(cmis, "find_committees", lambda *a, **k: [council_ref, cabinet_ref])
    monkeypatch.setattr(cmis, "list_meetings", listing)
    monkeypatch.setattr(cmis, "_parties", lambda *a, **k: None)
    monkeypatch.setattr(cmis.time, "sleep", lambda s: None)
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    council = Council("E08000024", "SND", "Sunderland City Council", "england", "metropolitan", "E12000001",
                      "https://x.example", "ok", "cmis")
    fails = 2
    res, meetings, items, attendance = cmis.fetch(load_settings(), council, date(2018, 5, 1), date(2026, 11, 5))
    assert res.error.startswith("committee Council:") and calls["Council"] == 2
    fails, calls["Council"] = 1, 0
    res, meetings, items, attendance = cmis.fetch(load_settings(), council, date(2018, 5, 1), date(2026, 11, 5))
    assert res.error == "" and calls["Council"] == 2


def _filter_page(shown_from: str) -> str:
    p = "dnn$ctr381$ViewCommitteeDetails"
    return (f'<html><body><form><input name="{p}$datePickerMeetingsFrom" type="text" value="{shown_from}"/>'
            f'<input name="{p}$datePickerMeetingsFrom$dateInput" type="text" value="19 May 2026"/>'
            f'<input name="{p}$datePickerMeetingsTo" type="text" value="2027-02-05"/>'
            f'<input type="submit" name="{p}$btnSubmitMeetingsFilter" value="Submit"/></form></body></html>')


def test_a_committee_page_listing_one_year_has_its_date_filter_set_from_the_start():
    """Luton's committee pages list only the current council year until their own "meetings from" filter is set."""
    p = "dnn$ctr381$ViewCommitteeDetails"
    fields = cmis.date_filter(_filter_page("2026-05-19"), date(2018, 5, 1))
    assert fields[f"{p}$datePickerMeetingsFrom"] == "2018-05-01"
    assert fields[f"{p}$datePickerMeetingsFrom$dateInput"] == "01 May 2018"
    assert fields[f"{p}$btnSubmitMeetingsFilter"] == "Submit"
    assert not any("datePickerMeetingsTo" in k for k in fields)       # the page's own "to" date is kept
    assert cmis.listed_from(_filter_page("2026-05-19")) == date(2026, 5, 19)
    # a page already listing from the start, or with no filter, is left as it is
    assert cmis.date_filter(_filter_page("2018-01-01"), date(2018, 5, 1)) is None
    assert cmis.date_filter("<html><body><form></form></body></html>", date(2018, 5, 1)) is None


def test_robots_txt_is_not_obeyed_when_the_setting_is_off(monkeypatch):
    """Decision 21 (6 November 2026): with [robots] obey off, as it is in
    config/settings.toml, every page is allowed and robots.txt isn't even fetched for its rules."""
    def no_fetch(*a, **k):
        raise AssertionError("robots.txt fetched")

    monkeypatch.setattr(robots, "obeyed", lambda: False)
    monkeypatch.setattr(robots, "_parser", no_fetch)
    ua = "Mozilla/5.0 (compatible; WhereCouncilsStand/0.1; +https://example.org)"
    assert robots.check("https://democracy.kirklees.gov.uk/mgWebService.asmx/GetCommittees", ua) == "allowed"
    assert robots.allowed("https://essex.cmis.uk.com/essexcmis5/Meetings.aspx", ua)


def test_the_setting_is_off_by_default():
    from councils.config import load_settings as fresh

    assert fresh().section("robots").get("obey") is False


def test_a_site_that_calls_its_committees_boards_is_followed():
    """Renfrewshire lists its committees under "Council and Boards", not Committees.aspx (November 2026)."""
    from councils import committees

    base = "https://renfrewshire.cmis.uk.com/renfrewshire"
    home = ('<html><body><a href="http://renfrewshire.cmis.uk.com/renfrewshire/CouncilandBoards.aspx">Council and '
            'Boards</a><a href="http://renfrewshire.cmis.uk.com/renfrewshire/CouncilandBoards/TerminatedBoards.aspx">'
            'Terminated</a><a href="http://renfrewshire.cmis.uk.com/renfrewshire/Documents/AppealsBoard.aspx">Appeals'
            '</a><a href="http://renfrewshire.cmis.uk.com/renfrewshire/Meetings.aspx">Meetings</a></body></html>')
    pages = cmis.committee_pages(home, f"{base}/", base)
    assert [p.rsplit("/", 1)[-1] for p in pages] == ["CouncilandBoards.aspx", "TerminatedBoards.aspx"]
    assert committees.kind("Leadership Board", "S12000038") == "policy"
    assert committees.kind("Council", "S12000038") == "council"


def _client_answering(tmp_path, monkeypatch, answers: list[str]) -> cmis.Client:
    """A Client whose site answers each request with the next of ``answers`` (robots.txt allowing everything)."""
    import httpx

    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(cmis.Client, "allowed", lambda self, url: True)
    monkeypatch.setattr(cmis.Client, "_delay", lambda self, url: 0.0)
    client = cmis.Client(load_settings(), "E08000024", SUNDERLAND)
    queue = list(answers)
    client.http = httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, text=queue.pop(0), headers={"content-type": "text/html"})))
    return client


def test_a_home_page_given_for_a_committees_page_is_not_kept(tmp_path, monkeypatch):
    """Sunderland's site sometimes answers a page of a committee's meetings with its home page (November and December
    2026): it answers a page turned from one fetched in another session so. That page was stored, so the retry read it
    again, and the council loaded with no meetings. It is now refused and not stored, and the walk starts again."""
    committee = cmis.CommitteeRef(1966, "Council", f"{SUNDERLAND}/c1966")
    home, first, page8 = page("sunderland_home.html"), page("sunderland_committee_1966.html"), \
        page("sunderland_committee_1966_page8.html")
    monkeypatch.setattr(cmis.time, "sleep", lambda s: None)
    # page 8 answered with the home page, and again when the walk starts over from the committee's page
    client = _client_answering(tmp_path, monkeypatch, [first, home, first, home])
    with pytest.raises(cmis.CmisError, match="answered with another page"):
        cmis.list_meetings(client, committee, date(2025, 6, 1), date(2026, 4, 1))
    stored = sorted(p.name for p in (tmp_path / "raw" / "cmis" / "E08000024").rglob("*.gz"))
    assert stored == ["first.html.gz"]                      # the home page given for page 8 is not kept
    # the next attempt (a new session) posts back from the cached first page, which the site doesn't accept, so it
    # fetches the committee's page again and turns to page 8 from that
    client.http = _client_answering(tmp_path, monkeypatch, [home, first, page8]).http
    refs = cmis.list_meetings(client, committee, date(2025, 6, 1), date(2026, 4, 1))
    assert [r.id for r in refs] == [11499, 11500, 11501, 11502, 11503, 11699, 11504]


def test_a_wrong_page_already_in_the_cache_is_fetched_again(tmp_path, monkeypatch):
    """A home page stored before the check (as Sunderland's committee pages were) is not used: it is fetched again."""
    client = _client_answering(tmp_path, monkeypatch, [page("sunderland_meeting_9690.html")])
    client._store(client._path("meeting/9690.html.gz"), page("sunderland_home.html"))
    text, fresh = client.page("meeting/9690", f"{SUNDERLAND}/m9690", expect=cmis.MEETING_PAGE)
    assert fresh and cmis.MEETING_PAGE in text
    assert client.cached("meeting/9690", expect=cmis.MEETING_PAGE) == text


def test_a_grid_page_missing_from_the_cache_is_reached_from_the_meeting_page_fetched_again(tmp_path, monkeypatch):
    """A meeting's second page of attendance, posted back from a meeting page cached in an earlier session, is
    answered with the home page: the meeting's page is fetched again and the grid turned from that."""
    meeting, attended2, home = page("norwich_meeting_1506.html"), page("sunderland_meeting_11503_attended_2.html"), \
        page("sunderland_home.html")
    assert cmis.pager(meeting, "gridAttended") == (1, 2)
    client = _client_answering(tmp_path, monkeypatch, [home, meeting, attended2])
    client._store(client._path("meeting/1506.html.gz"), meeting)
    ref = cmis.MeetingRef(1506, 2, date(2019, 3, 6), f"{NORWICH}/m1506")
    text, extra, fresh = cmis.fetch_meeting(client, ref)
    assert fresh and text == meeting and extra == [("gridAttended", attended2)]
    assert client.cached("meeting/1506_gridAttended_2", expect=cmis.MEETING_PAGE) == attended2


def test_minutes_titled_year_first_and_never_a_minute_volume():
    """North Ayrshire and Norfolk title minutes year first in six figures ("260520 Council Minute", "260302 Cabinet
    minutes."); North Ayrshire's council page also lists the "Minute Volume" it notes, the other committees' minutes,
    under the same date (December 2026)."""
    own = [{"title": "260325 Council Minute", "url": "earlier"}, {"title": "260520 Minute Volume", "url": "volume"},
           {"title": "260520 Council Minute", "url": "own"}]
    assert cmis.own_minutes(own, date(2026, 5, 20))["url"] == "own"
    assert not cmis._is_minutes("260520 Minute Volume")
    assert cmis.own_minutes([{"title": "260302 Cabinet minutes.", "url": "c"}], date(2026, 3, 2))["url"] == "c"
    # at the next meeting: "2. 260217 - Cabinet Minute", on the agenda of 17 March 2026
    later = [{"date": date(2026, 3, 17), "docs": [{"title": "2. 260217 - Cabinet Minute", "url": "a"}]}]
    assert cmis.choose(date(2026, 2, 17), later)["url"] == "a"
    assert cmis.choose(date(2017, 2, 26), later) is None


def _meeting_html(day: str, sections: list[tuple[str, list[tuple[str, str, list[str]]]]], loose: list[str]) -> str:
    """A CMIS meeting page as Luton's, West Dunbartonshire's and North Lanarkshire's are laid out (December 2026):
    sections of items, each item's number, title and documents, and the meeting's own documents below them."""
    def link(title: str) -> str:
        return f'<a title="Click to view: {title}" href="/cmis/Document.ashx?id={abs(hash(title))}">{title}</a>'
    out = []
    for name, items in sections:
        out.append(f'<div class="Section"><div class="Name">{name}</div><div class="Items">')
        for number, title, docs in items:
            title_html = link(docs[0]) if docs else title
            out.append(f'<div class="Item"><div class="Title"><span class="Number">{number}</span>{title_html}</div>'
                       + "".join(f'<div class="Appendicies">{link(d)}</div>' for d in docs[1:]) + "</div>")
        out.append("</div></div>")
    return ('<html><body><div id="dnn_ctr1_ViewMeetingPublic_pnlSummary" class="SummaryPanel">'
            '<div class="holder"><span id="x_lblLabel">Date/Time:</span><div class="Value">' + day + "</div></div>"
            '</div><div class="Sections">' + "".join(out) + "</div>"
            '<ul class="DocumentList">' + "".join(f"<li>{link(t)}</li>" for t in loose) + "</ul></body></html>")


def test_minutes_listed_under_a_minutes_item_by_their_meetings_date():
    """Luton lists each set of minutes to approve as an item of its own under "Minutes", with no number of its own,
    titled by the meeting's date alone ("1. 23 May 2023", "2.18th July 2023", "2. 12 August 2026 Extraordinary
    Meeting"), with the minutes' appendices attached."""
    text = _meeting_html("26/09/2023 18:00", [("Public Items", [
        ("1.", "Minutes", []),
        ("", "", ["1.10th July 2023", "1.1 - Appendix 1 to Minutes of 10th July 2023"]),
        ("", "", ["2.18th July 2023"]),
        ("", "", ["2. Extraordinary Meeting on 19 July 2023"]),
        ("2.", "Mayor's Announcements", []),
        ("", "", ["1. Update on Council Motions 19 January 2021"]),
    ]), ("Decision Sheet", [("", "", ["1. 5 June 2023"])])], ["Agenda Document Pack - Full Council - 26/09/2023"])
    p = cmis.meeting_page(text, "https://x/cmis/m")
    titles = [d["title"] for d in cmis.earlier_minutes(p, p["date"])]
    assert titles == ["1.10th July 2023", "2.18th July 2023", "2. Extraordinary Meeting on 19 July 2023"]
    later = [{"date": p["date"], "docs": cmis.earlier_minutes(p, p["date"])}]
    assert cmis.choose(date(2023, 7, 18), later)["title"] == "2.18th July 2023"
    # a date alone under any other item, or a decision sheet, is not taken for minutes
    assert cmis.choose(date(2023, 6, 5), later) is None and cmis.choose(date(2021, 1, 19), later) is None
    # Luton's pages of 2021 number the minutes listed and not the "Minutes" item
    text = _meeting_html("17/02/2021 18:00", [("Public Items", [("", "Minutes", []), ("1.", "", ["1. 19 January 2021"]),
                                                                ("2.", "Budget 2021-22 Report", [])])], [])
    p = cmis.meeting_page(text, "https://x/cmis/m")
    assert [d["title"] for d in cmis.earlier_minutes(p, p["date"])] == ["1. 19 January 2021"]


def test_a_meetings_own_minutes_titled_without_a_date():
    """West Dunbartonshire titles a meeting's own minutes "Approved Minutes of Meeting", North Lanarkshire "Minute",
    on the meeting's own page with no date; they were taken as the minutes of the meeting before. A document titled
    so at an agenda item is still the last meeting's (Norwich's "Minutes")."""
    text = _meeting_html("30/08/2023 16:00", [], ["Agenda 30 08 23", "Approved Minutes of Meeting",
                                                  "Draft Minutes of Meeting", "Item 5(b) - COUNCIL 28 06 23 M",
                                                  "Item 05 - Minutes of Previous Meeting"])
    p = cmis.meeting_page(text, "https://x/cmis/m")
    assert cmis.own_undated(p["documents"])["title"] == "Approved Minutes of Meeting"
    assert [d["title"] for d in cmis.earlier_minutes(p, p["date"])] == ["Item 05 - Minutes of Previous Meeting"]
    assert cmis.own_undated([{"title": "Minute", "url": "m"}])["url"] == "m"
    for title in ("Item 05 - Minutes of Previous Meeting", "Volume of Minutes", "Minutes of Previous Meeting",
                  "Minutes of Meetings of Committees, Sub-Committees and Panels - Cycle 3"):
        assert cmis.own_undated([{"title": title, "url": "x"}]) is None
    assert not cmis._is_minutes("Minutes of Meetings of Committees, Sub-Committees and Panels - Cycle 3")
    norwich = cmis.meeting_page(page("norwich_meeting_1506.html"), f"{NORWICH}/x")
    assert [d["title"] for d in cmis.earlier_minutes(norwich, norwich["date"])] == ["Minutes"]
    # North Lanarkshire's year first, with spaces: "2026 02 26 Special Council Minute"
    assert cmis.own_minutes([{"title": "2026 02 26 Special Council Minute", "url": "s"}], date(2026, 2, 26))
    # and West Dunbartonshire's to 2019, day first, the year in two figures or four
    for title in ("Council 27 06 18 - Approved Minutes of Meeting", "Approved Minutes of Meeting - Council 27 06 2018"):
        assert cmis.own_minutes([{"title": title, "url": "s"}], date(2018, 6, 27))
        assert not cmis.own_minutes([{"title": title, "url": "s"}], date(2018, 8, 29))
    assert cmis.title_dates("Item 04b - Minutes of Requisitioned Council Meeting 18 12 19", date(2020, 1, 29)) == {
        date(2019, 12, 18)}
    assert cmis.title_dates("Item 05 - Minutes of Previous Meeting", date(2020, 1, 29)) == set()


def test_a_meetings_own_open_minutes():
    """South Derbyshire titles a meeting's own minutes "Open Minutes", "Open minutes" or "Minutes - Open", on the
    meeting's own page. They were left among the page's earlier minutes, so each meeting was given the next
    meeting's minutes, and none once the heading was checked (16 December 2026)."""
    text = _meeting_html("11/09/2025 18:00", [], ["Agenda Contents", "Agenda Document Pack - Council - 11/09/2025",
                                                  "Open Minutes"])
    p = cmis.meeting_page(text, "https://x/cmis/m")
    assert cmis.own_undated(p["documents"])["title"] == "Open Minutes"
    assert cmis.earlier_minutes(p, p["date"]) == []
    for title in ("Open minutes", "Minutes - Open", "Public Minutes", "Draft Open Minutes"):
        assert cmis.own_undated([{"title": title, "url": "m"}])["url"] == "m"
    # another kind of minutes, or a volume of other meetings' minutes, is not the meeting's own
    for title in ("Exempt Minutes", "Public Minute Volume - 12 November 2019", "Open Minutes of Previous Meeting",
                  "Minutes - Exempt"):
        assert cmis.own_undated([{"title": title, "url": "x"}]) is None


def test_minutes_with_no_date_in_their_title_are_checked_against_their_heading(monkeypatch):
    """A document titled with no date is taken only if its heading gives no other meeting's date; one taken as the
    meeting's own by its title alone only if its heading gives the meeting's. West Dunbartonshire's page of 26 August
    2026 has "Approved Minutes of Meeting" that are the minutes of 17 June."""
    headings = {"own": "WEST DUNBARTONSHIRE COUNCIL At a Meeting held on Wednesday, 17 June 2026 at 4.00 p.m.",
                "undated": "COUNCIL MINUTES. Present: Councillors Ann Other and A N Other.",
                "next": "At a Meeting held on Wednesday, 26 August 2026 at 4.00 p.m."}

    class Client:
        council = "X"

        def allowed(self, url):
            return True

        def document(self, url):
            return (headings[url] + " The minutes were agreed. " * 20).encode()

    monkeypatch.setattr(cmis.documents, "minutes_text", lambda s, data, f: (data.decode(), "document"))

    def read(own: list[dict], next_docs: list[dict]) -> dict:
        m = {"meeting_id": "X:1", "gss": "X", "committee_id": 1, "date": date(2026, 8, 26), "year": 2026,
             "items_with_minutes": 0, "attendees": 0, "earlier_minutes": "", "_documents": own, "_own_documents": own}
        later = {"meeting_id": "X:2", "committee_id": 1, "date": date(2026, 10, 28), "items_with_minutes": 1,
                 "earlier_minutes": json.dumps(next_docs)}
        cmis._read_minutes(load_settings(), Client(), [m, later], [], [], type("R", (), {"documents_read": 0})())
        return m

    m = read([{"title": "Approved Minutes of Meeting", "url": "own"}], [])
    assert m["minutes_gap"] == "no_document" and not m.get("minutes_document")
    m = read([{"title": "Minute", "url": "undated"}], [])      # a heading with no date: not shown to be its own
    assert m["minutes_gap"] == "no_document"
    m = read([], [{"title": "Minutes", "url": "own"}])          # the next meeting's one undated set, of 17 June
    assert m["minutes_gap"] == "no_document"
    m = read([], [{"title": "Minutes", "url": "undated"}])      # with no date in its heading: taken, as before
    assert m["minutes_document"] == "undated"
    m = read([{"title": "Approved Minutes of Meeting", "url": "next"}], [])
    assert m["minutes_document"] == "next"
    m = read([{"title": "Open Minutes", "url": "next"}], [])     # South Derbyshire's
    assert m["minutes_document"] == "next"
    m = read([{"title": "Open Minutes", "url": "own"}], [])      # headed with another meeting's day
    assert m["minutes_gap"] == "no_document"


def test_links_to_the_sites_own_pages_as_http_stay_on_https():
    """Hull's site is served over https but links its own pages as http://, whose side answers 503 or not at all
    (17 December 2026): the reader stalled on them. Links to other sites are left as given."""
    base = "https://cmis.example.gov.uk/cmis"
    home = ('<html><body><a href="http://cmis.example.gov.uk/cmis/CouncilanditsCommittees.aspx">Committees</a>'
            '<a href="http://other.example.gov.uk/cmis/Committees.aspx">Elsewhere</a>'
            '<a href="http://cmis.example.gov.uk/cmis/CouncilanditsCommittees/Council/tabid/1/ctl/'
            'ViewCMIS_CommitteeDetails/mid/2/id/3/Default.aspx">Full Council</a></body></html>')
    assert cmis.committee_pages(home, f"{base}/", base) == [f"{base}/CouncilanditsCommittees.aspx"]
    assert [c.url for c in cmis.committee_links(home, f"{base}/")] == [
        f"{base}/CouncilanditsCommittees/Council/tabid/1/ctl/ViewCMIS_CommitteeDetails/mid/2/id/3/Default.aspx"]
    assert cmis._link("http://cmis.example.gov.uk/cmis/", "Home.aspx") == "http://cmis.example.gov.uk/cmis/Home.aspx"


def test_a_committees_own_page_linking_its_meetings_by_a_picture_names_it_from_the_breadcrumb():
    """Hull's Cabinet page links the committee's meetings only by a "Meetings" button, a picture with no words
    (17 December 2026). The page's own name, the last step of its breadcrumb, names the link. Where a page has more
    than one such link, none is named, as the page can't say which is which."""
    base = "https://cmis.example.gov.uk/cmis"
    crumbs = ('<a class="Breadcrumb" href="/cmis/Committees.aspx"><span>Council and its Committees</span></a>'
              '<a class="Breadcrumb" href="/cmis/Committees/Cabinet.aspx"><span>Cabinet</span></a>')
    button = ('<a href="/cmis/Committees/Cabinet/tabid/105/ctl/ViewCMIS_CommitteeDetails/mid/1019/id/{}/Default.aspx">'
              '<img alt="" src="/cmis/portals/0/Buttons/Meetings.JPG"></a>')
    one = f"<html><body>{crumbs}<p>{button.format(3)}</p></body></html>"
    assert [(c.id, c.title) for c in cmis.committee_links(one, f"{base}/Committees/Cabinet.aspx")] == [(3, "Cabinet")]
    two = f"<html><body>{crumbs}<p>{button.format(3)}{button.format(4)}</p></body></html>"
    assert cmis.committee_links(two, f"{base}/Committees/Cabinet.aspx") == []
