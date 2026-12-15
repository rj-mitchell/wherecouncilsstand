"""A meeting's decision record published as a document, read where it has no minutes (docs/DECISIONS.md, 42; the
owner, 15 December 2026). The titles are councils' own, as their pages gave them (December 2026). No network."""

import json
from datetime import date, timedelta

from lxml import etree
from test_ocr import BARNSLEY, DAY, item, meeting, settings  # noqa: F401 - the fixture

from councils import ingest
from councils.api import titles
from councils.config import load_settings
from councils.registry import councils, get
from councils.sources import cmis, docsite, documents
from councils.sources import meeting as meeting_rows

SHEET = "The Executive agreed that the report be approved and the recommendations adopted. " * 10


def record(title: str, committee: str = "Executive", kind: str = "cabinet", item: str = "") -> bool:
    return documents.is_decision_record(title, committee, kind, item)


# Which documents are decision records

def test_decision_records_by_their_titles():
    for title, committee, kind in [
            ("Decision Sheet - 25th June 2018", "Executive", "cabinet"),                  # Luton
            ("Public Decision Sheet - 9 October 2023", "Executive", "cabinet"),
            ("13. Public Decision Sheet - 3 November 2025", "Executive", "cabinet"),
            ("Executive Public Decision Sheet - 13 January 2025", "Executive", "cabinet"),
            ("Public Executive Decision Sheets - 2 June 2025", "Executive", "cabinet"),
            ("Public Cabinet Decision Notice - 03-12-2025", "Cabinet", "cabinet"),        # Norwich
            ("Notice of decisions taken at the Cabinet meeting on 8 October 2025", "Cabinet", "cabinet"),
            ("Summary of Decisions 27 November 2025", "Cabinet", "cabinet"),             # Warwick
            ("Council - Summary of Decisions - 16 July 2025", "Council", "council"),
            ("260629 Summary of Decisions", "Cabinet", "cabinet"),                        # Norfolk
            ("Executive Decision Record", "Cabinet", "cabinet"),                          # Hertfordshire
            ("Decision Notice – Cabinet 7th December 2026", "Cabinet", "cabinet"),        # North East Lincolnshire
            ("22.01.11 Record Of Cabinet Exec Decisions From 11 Jan 2022", "Cabinet", "cabinet")]:  # Sunderland
        assert record(title, committee, kind), title


def test_never_a_private_record_a_plan_a_call_in_a_report_or_another_bodys():
    for title in ["Private Decision Sheet - 11 September 2023",                       # Luton, beside the public one
                  "Revised Appendix G 1-19 to the Executive Decision Sheet of 11.2.19",
                  "Notice of decisions to be taken at cabinet - 12 November 2025",      # Norwich's notice beforehand
                  "Decision Notice for IT Infrastructure Refresh Call in 18.12.2025",
                  "Schedule of Key Decisions",                                          # Ashford's forward plan
                  "13-01-Update On Special Urgency Decisions",                          # Sunderland
                  "Record of Previous Decision Meeting - 5 March 2024",                 # Portsmouth
                  "Leader's Report December 2023 - Cabinet Member Decisions",           # Lichfield
                  "Chief Executive Decision Notice - Allocation of Seats and Appointments to Committees",
                  "Record of Decisions of Bedfordshire Fire & Rescue Authority held on 15th July 2021",
                  "Bedfordshire and Rescue Fire Report - Record of Decisions of Meeting on 10 December 2020",
                  "Non Key Decision Planned Procurement Activities Oct - Dec 22- 06092022",
                  "Agenda Document Pack - Executive - 09/02/2022", "Decision Making Process During The Covid-19"]:
        assert not record(title), title
        assert not record(title, "Council", "council"), title
    # a council's record is not the cabinet's, nor the cabinet's the council's
    assert not record("Council - Summary of Decisions - 16 July 2025", "Cabinet", "cabinet")
    assert not record("Summary of Cabinet Decisions", "Full Council", "council")
    # at an item that says it is something else: Birmingham's record of one called-in decision, Tameside's council's
    # standards hearings, Peterborough's council's questions on the cabinet's and the combined authority's decisions
    assert not record("Executive Decision Record - Travel Assistance", "Cabinet", "cabinet",
                      "Decision Called In: Travel Assistance Policy for 0-25 Year Olds")
    assert not record("1 - Decision Notice - Councillor Ann Other (final)", "Council", "council",
                      "STANDARDS SUB-COMMITTEE HEARING")
    assert not record("Record of Combined Authority decisions made since the last meeting", "Council", "council",
                      "Record of Combined Authority decisions made since the last meeting")
    assert not record("Executive Decisions made since the last meeting", "Council", "council",
                      "Record of Executive decisions made since the last meeting")


def chosen(titles_: list[str], day: date, committee: str = "Executive") -> list[tuple[str, bool]]:
    docs = [{"title": t, "url": f"u{n}"} for n, t in enumerate(titles_)]
    return [(d["title"], dated) for d, dated in documents.decision_documents(
        docs, day, committee, "cabinet", dates=lambda d: cmis.title_dates(d["title"], day))]


def test_the_record_must_be_dated_the_meetings_day_or_shown_to_be_by_its_heading():
    day = date(2023, 9, 11)
    # the public sheet, never the private one beside it
    assert chosen(["Decision Sheet - 11 September 2023", "Private Decision Sheet - 11 September 2023"], day) == [
        ("Decision Sheet - 11 September 2023", True)]
    # another day's (Luton's Executive of 9 February 2022 has "Decision Sheet - 9 February 2021"): never
    assert chosen(["Decision Sheet - 9 February 2021"], date(2022, 2, 9)) == []
    # the month misspelt, so no date is read: taken as undated, for its heading to show it is the meeting's
    assert chosen(["11. Public Decision Sheet - 8 Septembr 2025"], date(2025, 9, 8)) == [
        ("11. Public Decision Sheet - 8 Septembr 2025", False)]
    # an undated one beside one dated with another day: which is the meeting's is not guessed
    assert chosen(["Executive Decision Record", "Decision Sheet - 4 June 2018"], date(2018, 6, 25)) == []
    assert chosen(["Executive Decision Record", "Summary of decisions"], date(2018, 6, 25)) == []
    # two of the day are both taken; a day without a year is the latest on or before the meeting (Norwich)
    assert chosen(["Notice of decisions taken at cabinet 10 September"], date(2025, 9, 10), "Cabinet") == [
        ("Notice of decisions taken at cabinet 10 September", True)]
    assert len(chosen(["Decision Sheet - 4th June 2018", "Public Decision Sheet - 4 June 2018"],
                      date(2018, 6, 4))) == 2
    # Norfolk's, year first
    assert chosen(["260629 Summary of Decisions"], date(2026, 6, 29), "Cabinet") == [
        ("260629 Summary of Decisions", True)]
    # a heading: Luton's "10. Public Decision Sheet - 20 July 2026" holds the sheet of 22 June
    assert documents.decision_heading("Executive 9th October 2023 Present: Councillors ...", date(2023, 10, 9), False)
    assert not documents.decision_heading("Item No: 2.1 Executive 22 June 2026 Present: ...", date(2026, 7, 20), True)
    assert documents.decision_heading("DECISIONS SHEET Exemptions from the call-in process", date(2026, 7, 20), True)
    assert not documents.decision_heading("DECISIONS SHEET Exemptions from the call-in process", date(2026, 7, 20),
                                          False)


def test_a_scanned_record_is_not_read(monkeypatch):
    monkeypatch.setattr(documents, "pdf_text", lambda data: "")
    assert documents.decision_text(b"%PDF scanned") == ""
    monkeypatch.setattr(documents, "pdf_text", lambda data: SHEET)
    assert documents.decision_text(b"%PDF").startswith("The Executive agreed")


# CMIS: Luton's Executive

class Site:
    council = "E06000032"

    def __init__(self, texts: dict[str, str]):
        self.texts, self.asked = texts, []

    def allowed(self, url):
        return True

    def document(self, url):
        self.asked.append(url)
        return self.texts[url].encode()


def cmis_meeting(own: list[dict], **more) -> dict:
    return {"meeting_id": "E06000032:6387", "gss": "E06000032", "committee_id": 1106,
            "committee_title": "Executive", "kind": "cabinet", "date": date(2023, 10, 9), "year": 2023, "status": "",
            "items_with_minutes": 0, "items_with_decisions": 0, "attendees": 8, "earlier_minutes": "",
            "minutes_document": "", "minutes_gap": "", "_documents": own, "_own_documents": own, **more}


def test_a_cmis_meeting_with_no_minutes_is_read_from_its_decision_sheet(monkeypatch):
    monkeypatch.setattr(cmis, "pdf_text", lambda data: data.decode())
    site = Site({"public": "Executive 9th October 2023 Present: Councillors ... Decision Sheet " + SHEET,
                 "private": "Executive 9th October 2023 Private Decision Sheet " + SHEET})
    m = cmis_meeting([{"title": "Agenda Document Pack - Executive - 09/10/2023", "url": "pack"},
                      {"title": "Public Decision Sheet - 9 October 2023", "url": "public"},
                      {"title": "Private Decision Sheet - 9 October 2023", "url": "private"}])
    res = type("R", (), {"documents_read": 0, "documents_refused": False})()
    extra = cmis._read_minutes(load_settings(), site, [m], [], [], res)
    assert site.asked == ["public"] and res.documents_read == 1
    assert [(i["title"], i["minutes_source"]) for i in extra] == [(documents.DECISION_ITEM, documents.DECISION)]
    assert extra[0]["url"] == "public" and "Decision Sheet" in extra[0]["minutes_text"]
    # still a meeting without minutes, and why it has none is kept
    assert (m["items_with_minutes"], m["items_with_decisions"]) == (0, 1)
    assert m["minutes_gap"] == "no_document" and m["minutes_document"] == ""


def test_a_cmis_meeting_with_minutes_is_never_read_from_its_decisions(monkeypatch):
    monkeypatch.setattr(cmis, "pdf_text", lambda data: data.decode())
    monkeypatch.setattr(cmis.documents, "minutes_text", lambda s, data, f: (data.decode(), "document"))
    site = Site({"minutes": "MINUTES of the Executive held on 9 October 2023. " + SHEET,
                 "public": "Executive 9th October 2023 Decision Sheet " + SHEET})
    m = cmis_meeting([{"title": "Minutes - 9 October 2023", "url": "minutes"},
                      {"title": "Public Decision Sheet - 9 October 2023", "url": "public"}])
    res = type("R", (), {"documents_read": 0, "documents_refused": False})()
    extra = cmis._read_minutes(load_settings(), site, [m], [], [], res)
    assert site.asked == ["minutes"] and m["items_with_decisions"] == 0
    assert {i["minutes_source"] for i in extra} == {"document"}


def test_a_decision_sheet_headed_with_another_meetings_day_is_not_read(monkeypatch):
    """Luton's Executive of 20 July 2026 has "10. Public Decision Sheet - 20 July 2026", which is the sheet of 22
    June 2026."""
    monkeypatch.setattr(cmis, "pdf_text", lambda data: data.decode())
    site = Site({"sheet": "Item No: 2.1 Executive 22 June 2026 Present: Councillors ... " + SHEET})
    m = cmis_meeting([{"title": "10. Public Decision Sheet - 20 July 2026", "url": "sheet"}],
                     date=date(2026, 7, 20), meeting_id="E06000032:6851")
    res = type("R", (), {"documents_read": 0, "documents_refused": False})()
    assert cmis._read_minutes(load_settings(), site, [m], [], [], res) == []
    assert m["items_with_decisions"] == 0 and m["minutes_gap"] == "no_document"


def test_a_decision_sheet_at_an_agenda_item_is_an_earlier_meetings():
    """At Luton, the next Executive's agenda lists the last one's sheet for approval ("1. Decision Sheet - 14th
    October 2019" on the page of 11 November 2019): only the page's own documents are read as its record."""
    page = {"items": [{"title": "Minutes", "documents": [{"title": "1. Decision Sheet - 14th October 2019",
                                                         "url": "a"}]}],
            "documents": [{"title": "Decision Sheet - 11th November 2019", "url": "b"}]}
    m = cmis_meeting(page["documents"], date=date(2019, 11, 11))
    found = documents.decision_documents(m["_own_documents"], m["date"], "Executive", "cabinet")
    assert [d["url"] for d, _ in found] == ["b"]
    assert documents.decision_documents(page["items"][0]["documents"], date(2019, 11, 11), "Executive",
                                        "cabinet") == []


# Modern.gov: Hertfordshire's "Executive Decision Record" at an item of its own

HERTS = "E10000015"


def herts_meeting(items: str) -> etree._Element:
    return etree.fromstring(f"""<getmeeting><meeting><meetingid>6511</meetingid><meetingdate>15/07/2026</meetingdate>
        <meetingstatus>Scheduled</meetingstatus><agendaitems>{items}</agendaitems><attendees/></meeting>
        </getmeeting>""".encode()).find("meeting")


def agenda_item(iid: int, title: str, docs: list[tuple[str, int]], decision: str = "") -> str:
    linked = "".join(f"<linkeddoc><title>{t}</title><url>https://democracy.hertfordshire.gov.uk/mgConvert2PDF.aspx"
                     f"?ID={n}</url></linkeddoc>" for t, n in docs)
    return (f"<agendaitem><agendaitemid>{iid}</agendaitemid><agendaitemtitle>{title}</agendaitemtitle>"
            f"<decisionnonemptyhtmlbody>{decision}</decisionnonemptyhtmlbody>"
            f"<linkeddocuments>{linked}</linkeddocuments></agendaitem>")


def herts_rows(items: str) -> tuple[dict, list[dict]]:
    ctx = meeting_rows.Context(HERTS, get(HERTS).name, get(HERTS).modgov_url, 1, "Cabinet", "cabinet")
    m, its, _ = meeting_rows.rows(herts_meeting(items), ctx)
    return m, its


class ModgovSite:
    def __init__(self, texts: dict[int, str]):
        self.texts, self.asked = texts, []

    def has_document(self, url):
        return False

    def document(self, url):
        n = int(url.rsplit("=", 1)[1])
        self.asked.append(n)
        return self.texts[n].encode()


def test_a_modern_gov_meeting_is_read_from_the_decision_record_on_its_agenda(settings, monkeypatch):  # noqa: F811
    monkeypatch.setattr(documents, "pdf_text", lambda data: data.decode())
    m, its = herts_rows(agenda_item(1, "Agenda - Part I", [("260715 01 Agenda", 1)])
                        + agenda_item(2, "Minutes - Part I", [("Cabinet minutes 17 June 2026", 2)])
                        + agenda_item(3, "Executive Decision Record", [("260715 Executive Decision Record", 3)]))
    assert [d["title"] for d in m["_decision_documents"]] == ["260715 01 Agenda", "260715 Executive Decision Record"]
    site = ModgovSite({3: "CABINET 15 July 2026 EXECUTIVE DECISION RECORD " + SHEET})
    res = ingest.Result(HERTS)
    out = ingest._minutes_from_documents(settings, site, [m], its, res)
    assert site.asked == [3] and res.documents_read == 1
    assert (m["items_with_minutes"], m["items_with_decisions"]) == (0, 1) and "_decision_documents" not in m
    read = [i for i in out if i["minutes_source"] == documents.DECISION]
    assert [i["title"] for i in read] == [documents.DECISION_ITEM] and read[0]["url"].endswith("ID=3")


def test_the_web_services_decisions_and_minutes_come_before_a_decision_document(settings, monkeypatch):  # noqa: F811
    monkeypatch.setattr(documents, "pdf_text", lambda data: data.decode())
    m, its = herts_rows(agenda_item(3, "Executive Decision Record", [("260715 Executive Decision Record", 3)],
                                    decision="&lt;p&gt;RESOLVED that the plan be approved.&lt;/p&gt;"))
    site = ModgovSite({3: "CABINET 15 July 2026 " + SHEET})
    ingest._minutes_from_documents(settings, site, [m], its, ingest.Result(HERTS))
    assert site.asked == [] and its[0]["minutes_text"].startswith("RESOLVED")
    # minutes found as a document, at the next meeting: read, and the record is not
    later = meeting(2, DAY + timedelta(days=28), earlier_minutes=json.dumps(
        [{"title": "Minutes 6 March 2019", "url": "https://example.org/doc?ID=7"}]))
    first = meeting(1, DAY, _decision_documents=[{"title": "Decision Notice - 6 March 2019",
                                                  "url": "https://example.org/doc?ID=8", "item": "Decisions"}])
    site = ModgovSite({7: "MINUTES of the meeting held on 6 March 2019. " + SHEET, 8: "6 March 2019 " + SHEET})
    out = ingest._minutes_from_documents(settings, site, [first, later], [item(1, 10, DAY, "Budget")],
                                         ingest.Result(BARNSLEY))
    assert site.asked == [7] and first["items_with_minutes"] == 1 and first["items_with_decisions"] == 0
    assert {i["minutes_source"] for i in out if i["minutes_text"]} == {"document"}


def test_a_decision_document_at_an_item_approving_records_is_never_the_meetings():
    """Portsmouth's Cabinet of 24 July 2019 carries "Cabinet record of decisions 25 June 2019" at its item "Record of
    a Previous Decision Meeting - 25 June 2019"; its Cabinet of 15 May 2024 "Record of Previous Decision Meeting - 5
    March 2024" at an item so titled. Neither is ever the meeting's own record, whatever its title's date."""
    m, _ = herts_rows(agenda_item(1, "Record of a Previous Decision Meeting - 25 June 2019",
                                  [("Cabinet record of decisions 15 July 2026", 4)]))
    assert documents.decision_documents(m["_decision_documents"], m["date"], "Cabinet", "cabinet") == []
    m, _ = herts_rows(agenda_item(1, "Record of Previous Decision Meeting - 5 March 2024",
                                  [("Record of Previous Decision Meeting - 5 March 2024", 5)]))
    assert m["_decision_documents"] == [] and json.loads(m["earlier_minutes"])[0]["url"].endswith("ID=5")


# Councils' own websites: North East Lincolnshire

def test_a_meeting_on_a_councils_own_site_is_read_from_its_decision_notice(monkeypatch):
    from councils.sources.docsite import Committee, Document, Meeting

    texts = {"https://x/notice.pdf": "DECISION NOTICE CABINET 7 December 2026 " + SHEET,
             "https://x/minutes.pdf": "MINUTES of the Cabinet held on 7 December 2026 " + SHEET}

    class Client:
        settings, lists, store = None, None, None

        def document(self, url):
            return texts[url].encode()

    monkeypatch.setattr(docsite.documents, "minutes_text", lambda s, data, f: (data.decode(), "document"))
    monkeypatch.setattr(docsite.cmis, "pdf_text", lambda data: data.decode())
    monkeypatch.setattr(docsite, "members_attending", lambda *a: [])
    committee = Committee("E06000012", 2, "Cabinet", "filtered", ("https://x/list",), "")
    notice = Document("Decision Notice – Cabinet 7th December 2026",
                      "https://x/notice.pdf")
    res = type("R", (), {"documents_read": 0, "failed": []})()
    m, items, _ = docsite._meeting(Client(), councils()["E06000012"], committee, "cabinet",
                                   Meeting(date(2026, 12, 7), "https://x/m/68",
                                           [Document("Agenda", "https://x/agenda.pdf"), notice]), [], res)
    assert (m["items_with_minutes"], m["items_with_decisions"], m["items"]) == (0, 1, 1)
    assert m["minutes_gap"] == "no_document" and not m["minutes_published"] and m["minutes_document"] == ""
    assert [(i["title"], i["minutes_source"], i["url"]) for i in items] == [
        (documents.DECISION_ITEM, documents.DECISION, "https://x/notice.pdf")]
    # once its minutes are on the page, they are read and the notice is not
    m, items, _ = docsite._meeting(Client(), councils()["E06000012"], committee, "cabinet",
                                   Meeting(date(2026, 12, 7), "https://x/m/68",
                                           [notice, Document("Cabinet Minutes 7th December 2026",
                                                             "https://x/minutes.pdf")]), [], res)
    assert m["items_with_decisions"] == 0 and [i["minutes_source"] for i in items] == ["document"]


# What is shown

def test_a_record_held_as_one_item_is_named_by_its_meeting():
    assert titles.item_name({"item": documents.DECISION_ITEM, "kind": "cabinet"}) == "Cabinet meeting"
    assert titles.item_name({"item": "Minutes", "kind": "council"}) == "Full council meeting"
