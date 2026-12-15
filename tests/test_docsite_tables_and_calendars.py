"""The reader for councils' own websites (sources/docsite.py) on three more ways of listing meetings: a date after the
meeting's time (Clackmannanshire), a table of meetings with two-figure years and documents opened in a PDF viewer
(East Ayrshire), and a calendar feed whose meetings' minutes are published on another body's pages (Orkney). The pages
and minutes here are written for the tests, in those sites' forms; the names are made up."""

from datetime import date

from councils.reference import lists
from councils.registry import councils
from councils.sources import docsite
from councils.sources.docsite import Committee


def test_a_date_after_the_meetings_time_and_a_date_with_a_two_figure_year():
    assert docsite.leading_date("9.30 am | Thursday 1st February 2024 | Kilncraigs") == date(2024, 2, 1)
    assert docsite.leading_date("11.15am, Thursday 27th November 2025") == date(2025, 11, 27)
    assert docsite.leading_date("29 Oct 26") == date(2026, 10, 29)
    assert docsite.leading_date("16 Dec 99") == date(1999, 12, 16)          # last century's
    # two figures after a month are a year only where the date is the whole of the text
    assert docsite.leading_date("29 Oct 26 people attended") is None
    assert docsite.leading_date("Item 9.30 am report") is None


CLACKS = """<html><body><main><h1>Meeting archive - Clackmannanshire Council</h1><ul>
<li><a href="/council/meetings/?meeting=1203"><strong>Clackmannanshire Council</strong></a>
  <p class="ds_hint-text">9.30 am | Thursday 1st February 2024 | <span>Kilncraigs</span></p>
  <p><a href="/council/meetings/agenda/1203/">View agenda</a></p>
  <p><a class="pdf" href="/document/meeting/1/1204/7850.pdf">Download minute</a></p></li>
<li><a href="/council/meetings/?meeting=1204"><strong>Clackmannanshire Council</strong></a>
  <p class="ds_hint-text">9.30 am | Thursday 21st March 2024 | <span>Kilncraigs</span></p>
  <p><a href="/council/meetings/agenda/1204/">View agenda</a></p></li>
</ul></main></body></html>"""


def test_meetings_dated_after_their_time_each_with_its_minute():
    page = "https://www.clacks.gov.uk/council/meetings/archive/clackmannanshirecouncil/"
    ms = docsite.parse_sections(CLACKS, page)
    assert [m.date for m in ms] == [date(2024, 2, 1), date(2024, 3, 21)]
    assert [d.url for d in docsite.choose_minutes(ms[0], ms[1:])] == ["https://www.clacks.gov.uk/document/meeting/1/1204/7850.pdf"]
    assert ms[1].documents == [] and docsite.choose_minutes(ms[1], []) == []      # not yet published


VIEWER = "https://docs.east-ayrshire.gov.uk/r?f=http://docs.east-ayrshire.gov.uk/CRPADMMIN/2012%20AGENDAS/COUNCIL"
EAST_AYRSHIRE = f"""<html><body><main><h1>Council</h1><table>
<tr><th>Date</th><th>Agenda</th><th>Minutes</th><th>Video</th><th>Papers</th></tr>
<tr><td><span class="Committee Date">29 Oct 26</span></td>
  <td><ul><li><a href="{VIEWER}/29%20October%202026/Council%20Agenda%20-%2029%20October%202026.pdf">Agenda</a>
      <span class="fileSize">(350K)</span></li></ul></td>
  <td><ul><li><a href="{VIEWER}/17%20December%202026/East%20Ayrshire%20Council%20-%2029%20October%202026.pdf">Minutes</a>
      <span class="fileSize">(754K)</span></li></ul></td>
  <td><a href="https://www.youtube.com/watch?v=x">Video Recordings</a></td>
  <td><a href="/MVC/Committees/Documents/Related/56741">Papers</a></td></tr>
<tr><td><span class="Committee Date">25 Jun 26</span></td>
  <td><ul><li><a href="{VIEWER}/25%20June%202026/Council%20Agenda%20-%2025%20June%202026.pdf">Agenda</a></li></ul></td>
  <td><ul><li><a href="{VIEWER}/27%20August%202026/Previous%20Minutes.pdf">Minutes</a></li></ul></td>
  <td></td><td><a href="/MVC/Committees/Documents/Related/56318">Papers</a></td></tr>
</table></main></body></html>"""


def test_a_table_of_meetings_with_documents_opened_in_a_viewer():
    ms = sorted(docsite.parse_sections(EAST_AYRSHIRE, "https://www.east-ayrshire.gov.uk/MVC/Committees/Services/Index/364/8"),
                key=lambda m: m.date)
    assert [m.date for m in ms] == [date(2026, 6, 25), date(2026, 10, 29)]
    # the document itself, not the viewer, which is a page
    folder = "http://docs.east-ayrshire.gov.uk/CRPADMMIN/2012%20AGENDAS/COUNCIL"
    assert [d.url for d in docsite.choose_minutes(ms[1], [])] == \
        [f"{folder}/17%20December%202026/East%20Ayrshire%20Council%20-%2029%20October%202026.pdf"]
    # undated, but the only minutes in its row
    assert [d.url for d in docsite.choose_minutes(ms[0], ms[1:])] == [f"{folder}/27%20August%202026/Previous%20Minutes.pdf"]
    assert docsite.viewed("https://x/r?f=https%3A%2F%2Fy%2Fa%2Fminutes.pdf") == "https://y/a/minutes.pdf"
    assert docsite.viewed("https://x/page?f=https://y/a/page.html") == "https://x/page?f=https://y/a/page.html"


def test_members_participating_are_the_members_present():
    gss = "S12000008"
    held = lists.Lists({2026: {lists.council_key(councils()[gss].name): [
        lists.Listed(n, "IND", "Independent / Other") for n in ("Ann North", "Bill South", "Jane West", "Carl Hall")]}})
    text = ("EAST AYRSHIRE COUNCIL\n\nMINUTES OF MEETING HELD ON THURSDAY 29 OCTOBER 2026 AT 1000 HOURS\n\n"
            "MEMBERS  PARTICIPATING:  Provost Ann North and Councillors Bill South and\nJane West.\n\n"
            "OFFICERS PARTICIPATING: Pat Clerk, Chief Executive; Sam Hall, Democratic Services Officer.\n\n"
            "APOLOGIES: Councillor Carl Hall.\n\nPROVOST'S OPENING REMARKS\n1.\n")
    got = {n: att for n, _, att in docsite.members_attending([text], gss, date(2026, 10, 29), held)}
    assert got == {"Councillor Ann North": "Present", "Councillor Bill South": "Present",
                   "Councillor Jane West": "Present", "Councillor Carl Hall": "Apologies"}


def _feed(*events: tuple[str, str, str]) -> str:
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "BEGIN:VTIMEZONE", "TZID:Europe/London", "BEGIN:STANDARD",
           "DTSTART:20171029T020000", "END:STANDARD", "END:VTIMEZONE"]
    for start, title, url in events:
        # a long line is folded onto the next, which starts with a space
        out += ["BEGIN:VEVENT", f"SUMMARY:{title}", f"DTSTART;TZID=Europe/London:{start}T103000",
                f"URL:{url[:40]}", f" {url[40:]}", "END:VEVENT"]
    return "\r\n".join(out + ["END:VCALENDAR"]) + "\r\n"


ORKNEY = "https://www.orkney.gov.uk"
UPLOADS = f"{ORKNEY}/uploads/documents/Council-Meetings"
COUNCIL_FEED = f"{ORKNEY}/actions/_orkney/calendar/ical-feed?calendars=36864"
COMMITTEE_FEED = f"{ORKNEY}/actions/_orkney/calendar/ical-feed?calendars=58973"


def _meeting_page(*docs: str) -> str:
    links = "".join(f'<li><a href="{UPLOADS}/{d}.pdf">{d.replace("-", " ").title()} (PDF, 48.0 kB)</a></li>' for d in docs)
    return f"<html><body><main><h1>Meeting</h1><h2>Related resources</h2><ul>{links}</ul></main></body></html>"


PAGES = {
    COUNCIL_FEED: _feed(("20260506", "General Meeting of the Council", f"{ORKNEY}/meeting/general-meeting-6-may-2026"),
                        ("20260630", "General Meeting of the Council", f"{ORKNEY}/meeting/general-meeting-30-june-2026")),
    COMMITTEE_FEED: _feed(("20260421", "Policy and Resources Committee", f"{ORKNEY}/meeting/policy-and-resources-21-april-2026"),
                          ("20260616", "Policy and Resources Committee", f"{ORKNEY}/meeting/policy-and-resources-16-june-2026")),
    f"{ORKNEY}/meeting/general-meeting-6-may-2026": _meeting_page(
        "agenda-general-meeting-6-may-2026", "item-02-draft-minute-general-meeting-10-march-2026",
        "item-08-draft-minute-planning-committee-21-april-2026",
        "item-09-draft-minute-policy-and-resources-21-april-2026"),
    f"{ORKNEY}/meeting/general-meeting-30-june-2026": _meeting_page(
        "agenda-general-meeting-30-june-2026", "item-03-draft-minute-general-meeting-of-the-council-6-may-2026",
        "item-08-draft-minute-policy-and-resources-committee-16-june-2026"),
    f"{ORKNEY}/meeting/policy-and-resources-21-april-2026": _meeting_page(
        "agenda-policy-and-resources-21-april-2026", "item-20-draft-minute-pension-fund-sub-20-march-2026"),
    f"{ORKNEY}/meeting/policy-and-resources-16-june-2026": _meeting_page("agenda-policy-and-resources-16-june-2026"),
}


class _Site:
    refetch_days = 120

    def page(self, url: str, max_age_days: float | None = None) -> str:
        return PAGES[url]


def test_a_calendar_feed_lists_the_meetings_and_minutes_are_found_on_another_bodys_pages():
    assert docsite.parse_calendar(PAGES[COUNCIL_FEED]) == [
        (date(2026, 5, 6), f"{ORKNEY}/meeting/general-meeting-6-may-2026"),
        (date(2026, 6, 30), f"{ORKNEY}/meeting/general-meeting-30-june-2026")]
    start, end = date(2026, 1, 1), date(2026, 12, 15)

    def minutes(c: Committee) -> dict[date, list[str]]:
        listed = docsite.list_meetings(_Site(), c, start, end)
        return {m.date: [d.url.rsplit("/", 1)[-1] for d in docsite.choose_minutes(m, listed[n + 1:])]
                for n, m in enumerate(listed) if not m.elsewhere}

    council = Committee("S12000023", 1, "General Meeting of the Council", "calendar", (COUNCIL_FEED,))
    # its own minutes are on the next meeting's page
    assert minutes(council) == {date(2026, 5, 6): ["item-03-draft-minute-general-meeting-of-the-council-6-may-2026.pdf"],
                                date(2026, 6, 30): []}
    committee = Committee("S12000023", 2, "Policy and Resources Committee", "calendar", (COMMITTEE_FEED,),
                          f"{COUNCIL_FEED} minute-(?:special-)?policy-and-resources")
    # the committee's minutes are only on the council's pages, beside other committees' of the same day
    assert minutes(committee) == {
        date(2026, 4, 21): ["item-09-draft-minute-policy-and-resources-21-april-2026.pdf"],
        date(2026, 6, 16): ["item-08-draft-minute-policy-and-resources-committee-16-june-2026.pdf"]}
    listed = docsite.list_meetings(_Site(), committee, start, end)
    assert [(m.date, m.elsewhere) for m in listed] == [
        (date(2026, 4, 21), False), (date(2026, 5, 6), True), (date(2026, 6, 16), False), (date(2026, 6, 30), True)]
