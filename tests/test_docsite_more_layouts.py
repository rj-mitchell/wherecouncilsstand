"""More of the forms councils' own websites take (sources/docsite.py, decision 41), on small hand-written pages: East
Riding's list of every committee's papers, Vale of Glamorgan's dates in addresses, North East Lincolnshire's events
calendar, and Mole Valley's shared SharePoint folders. The names are made up."""

import json
from datetime import date
from pathlib import Path
from urllib.parse import quote

import pytest

from councils.reference import lists
from councils.registry import councils
from councils.sources import docsite
from councils.sources.docsite import Document, Meeting


def test_dates_joined_by_underscores_and_two_figures_year_first():
    assert docsite.text_date("the_cabinet_minutes_18_november_2025") == date(2025, 11, 18)
    assert docsite.text_date("full_council_minutes_-_12_november_2025") == date(2025, 11, 12)
    # "25-09-29-Minutes.pdf" is 29 September 2025 (Vale of Glamorgan), read both ways as six figures are
    assert date(2025, 9, 29) in docsite.document_dates("View Minute", "https://x/Council/2025/25-09-29/25-09-29-Minutes.pdf")
    # a file whose name has no date takes its folder's
    assert docsite.document_dates("View Minute", "https://x/Cabinet/2026/26-01-08/Minutes.pdf") >= {date(2026, 1, 8)}
    assert docsite.document_dates("View Minute", "https://x/Annual%20Meeting/2026/Minutes.pdf") == set()
    assert docsite.document_dates("Minutes", "https://x/2025/12/Minutes-3-December-2025.pdf") == {date(2025, 12, 3)}


def test_a_file_named_for_another_meeting_is_not_taken_whatever_its_link_says():
    """Vale of Glamorgan's cabinet linked "23rd July 2026" to the council's minutes of 13 July."""
    own = Document("View Minute", "https://x/Cabinet/2026/26-07-23/Minutes.pdf")
    wrong = Document("23rd July 2026", "https://x/Council/2026/26-07-13/26-07-13-Minutes.pdf")
    later = Meeting(date(2026, 9, 24), "https://x/m/2", [wrong])
    assert docsite.choose_minutes(Meeting(date(2026, 7, 23), "https://x/m/1", [own]), [later]) == [own]
    assert docsite.choose_minutes(Meeting(date(2026, 7, 23), "https://x/m/1", []), [later]) == []


def test_a_list_of_every_committees_papers_is_narrowed_by_the_committees_pattern():
    """East Riding lists every committee's agendas and minutes on one page, each linking to a page of its own whose
    "Download" button's script fetches the document named in an attribute."""
    url = "https://x.gov.uk/council/committees/minutes-and-agendas/"
    entry = "/url-directory/committees-resource/?entry="
    page = "<main><ul>" + "".join(f'<li><a href="{entry}{e}">{e}</a></li>' for e in (
        "the_cabinet_agenda_18_november_2025", "the_cabinet_minutes_18_november_2025",
        "cabinet_minutes_-_17_november_2026", "full_council_minutes_-_12_november_2025",
        "council_agm_minutes_-_14_may_2026", "full_council_order_of_business_-_12_november_2025",
        "audit_committee_minutes_-_1_october_2025")) + "</ul></main>"
    cabinet = docsite.parse_listing(page, url, "The Cabinet", match=r"entry=(?:the_)?cabinet_minutes")[0]
    assert cabinet == [(date(2025, 11, 18), f"https://x.gov.uk{entry}the_cabinet_minutes_18_november_2025"),
                       (date(2026, 11, 17), f"https://x.gov.uk{entry}cabinet_minutes_-_17_november_2026")]
    council = docsite.parse_listing(page, url, "Full Council", match=r"entry=(?:full_council|council_agm)\w*minutes")[0]
    assert [d for d, _ in council] == [date(2025, 11, 12), date(2026, 5, 14)]
    # without a pattern, the committee's name is looked for in the link, as before: agendas and all
    assert len(docsite.parse_listing(page, url, "The Cabinet")[0]) == 2
    resource = ('<main><h1>The Cabinet Minutes 18 November 2025</h1><a href="/url-directory/committee-minutes-or-agenda/'
                '?entry=the_cabinet_minutes_18_november_2025" data-asset-directory-download="/files/eryc/the_cabinet_'
                'minutes_18_november_2025/the_cabinet_minutes_18_november_2025.pdf">Download</a>'
                '<a href="/url/committees-minutes-and-agendas/">Back to search</a></main>')
    docs = docsite.parse_meeting_page(resource, f"https://x.gov.uk{entry}the_cabinet_minutes_18_november_2025")
    assert docs == [Document("Download", "https://x.gov.uk/files/eryc/the_cabinet_minutes_18_november_2025/"
                                         "the_cabinet_minutes_18_november_2025.pdf")]
    assert docsite.choose_minutes(Meeting(date(2025, 11, 18), "r", docs), []) == docs


def test_a_link_without_a_date_takes_its_list_items_or_its_addresses():
    # Vale of Glamorgan: "View Agenda and Minutes" in a table row, the date in the address, year first
    base = "https://x.gov.uk/en/council/minutes,_agendas_and_reports/agendas/council/"
    page = ("<main><table><tr><td>29 September</td><td>[<a href='2025/25-09-29.aspx'>View Agenda and Minutes</a>]"
            "<p>[<a href='/Documents/Council/2025/25-09-29/Decision-Notice.pdf'>View Decision Notice</a>]</p></td></tr>"
            "<tr><td>12 January (Special)</td><td><a href='2026/26-01-12-6.45pm.aspx'>View Agenda and Minutes</a>"
            "</td></tr></table><a href='/en/council/Public-Participation.aspx'>Public participation</a></main>")
    got, _ = docsite.parse_listing(page, base + "council.aspx", "Council", filtered=True)
    assert got == [(date(2025, 9, 29), base + "2025/25-09-29.aspx"), (date(2026, 1, 12), base + "2026/26-01-12-6.45pm.aspx")]
    assert docsite.parse_listing(page, base + "council.aspx", "Council")[0] == []        # only a list for one committee


EVENTS = """<html><body><header><a href="/meetings/council-99/">Site menu</a></header><main>
<header class="tribe-events-header"><a href="/meetings/category/council/list/">List</a></header>
<ul>
<li class="tribe-events-calendar-list__event-row">
  <div class="tribe-events-calendar-list__event-date-tag"><time datetime="2026-07-30">Thu 30</time></div>
  <article class="tribe-events-calendar-list__event"><header class="tribe-events-calendar-list__event-header">
    <h4><a href="https://x.gov.uk/meetings/council-22/" title="Council">Council</a></h4>
    <time class="tribe-events-calendar-list__event-datetime" datetime="2026-07-30">July 30 @ 6:30 pm</time>
  </header></article></li>
<li class="tribe-events-calendar-list__event-row">
  <article class="tribe-events-calendar-list__event"><header>
    <h4><a href="https://x.gov.uk/meetings/mayor-making/">Mayor-Making</a></h4>
    <time datetime="2026-05-12">May 12 @ 6:30 pm</time></header></article></li>
</ul>
<nav><a href="https://x.gov.uk/meetings/category/council/page/2/?eventDisplay=past">Previous Events</a>
<a href="https://x.gov.uk/meetings/category/council/page/2/">Upcoming</a>
<a href="https://x.gov.uk/meetings/category/cabinet/page/2/?eventDisplay=past">Cabinet</a></nav>
</main></body></html>"""


def test_the_events_calendars_lists_and_attachments():
    """North East Lincolnshire (WordPress, The Events Calendar): each meeting's link names it alone, in a header
    inside an article with its date as a <time>; the pager is WordPress's "/page/2/"; a meeting's papers are
    attachment pages below its own page, each leading to its file."""
    url = "https://x.gov.uk/meetings/category/council/?eventDisplay=past"
    got, more = docsite.parse_listing(EVENTS, url, "Council", filtered=True)
    assert got == [(date(2026, 7, 30), "https://x.gov.uk/meetings/council-22/"),
                   (date(2026, 5, 12), "https://x.gov.uk/meetings/mayor-making/")]
    assert more == ["https://x.gov.uk/meetings/category/council/page/2/?eventDisplay=past"]
    page2 = "https://x.gov.uk/meetings/category/council/page/2/?eventDisplay=past"
    assert docsite.parse_listing(EVENTS, page2, "Council", filtered=True)[1] == [page2]
    meeting = ('<main><a href="https://x.gov.uk/meetings/">All events</a>'
               '<a href="https://x.gov.uk/meetings/council-24/1c-agenda-40/">Agenda</a>'
               '<a href="https://x.gov.uk/meetings/council-24/3-minutes-council-24th-september-2026/">3. Minutes – '
               'Council 24th September 2026</a><a href="webcal://x.gov.uk/meetings/council-24/?ical=1">iCalendar</a>'
               '<a href="https://x.gov.uk/meetings/council-24/?ical=1">iCalendar</a>'
               '<a href="https://x.gov.uk/meetings/category/council/">Council</a></main>')
    docs = docsite.parse_meeting_page(meeting, "https://x.gov.uk/meetings/council-24/")
    assert [d.url for d in docs] == ["https://x.gov.uk/meetings/council-24/1c-agenda-40/",
                                     "https://x.gov.uk/meetings/council-24/3-minutes-council-24th-september-2026/"]
    # the minutes of 24 September are on the next meeting's page
    assert docsite.choose_minutes(Meeting(date(2026, 9, 24), "p"), [Meeting(date(2026, 12, 17), "q", docs)]) == [docs[1]]


def test_the_meetings_date_printed_beside_present_does_not_end_the_list():
    """East Riding's minutes from September 2026: "Present:", then the date, then the councillors."""
    names = ["Ann North", "Bill South", "Carl Hall", "Jane West"]
    held = lists.Lists({2026: {lists.council_key(councils()["E06000011"].name):
                               [lists.Listed(n, "IND", "Independent / Other") for n in names]}})
    text = ("Minutes of East Riding of Yorkshire Council\n\nDate:\n\nPresent:\n\n23 September 2026\n\n"
            "Councillors North (Chairman), South and Hall\n\nApologies for absence were submitted on behalf of "
            "Councillors West\n\nLocation:\n\nCounty Hall, Beverley\n\n71/26 Declarations of Interests\n")
    got = {n: att for n, _, att in docsite.members_attending([text], "E06000011", date(2026, 9, 23), held)}
    assert sorted(n for n, att in got.items() if att == "Present") == [
        "Councillor Ann North", "Councillor Bill South", "Councillor Carl Hall"]


# Mole Valley: a SharePoint folder shared by a link

SITE = "https://x.sharepoint.com"
LIBRARY = "/sites/Docs/Shared Documents/Committees/Council"


def _folder(path: str, rows: list[tuple[str, bool]]) -> str:
    data = {"listUrlDir": "/sites/Docs/Shared%20Documents", "rootFolder": path,
            "ListData": {"Row": [{"FileLeafRef": name, "FileRef": f"{path}/{name}", "FSObjType": "1" if folder else "0"}
                                 for name, folder in rows], "FirstRow": 1, "RowLimit": 30}}
    return f"<html><script>var x = 1; g_listData = {json.dumps(data)};\nif (g_listData) {{}}</script></html>"


def _page(path: str) -> str:
    return f"{SITE}/sites/Docs/Shared%20Documents/Forms/AllItems.aspx?id={quote(path, safe='')}"


class Shared:
    """A SharePoint site serving the folders it is given, and noting what it is asked for and how fresh."""

    authority = "E07000210"

    def __init__(self, pages: dict[str, str]):
        self.pages, self.asked = pages, []

    def page(self, url: str, max_age_days: float | None = None) -> str:
        self.asked.append((url, max_age_days))
        return self.pages[url]

    def _path(self, kind: str, url: str, suffix: str) -> Path:
        return Path("/nonexistent") / kind / suffix


def test_a_shared_sharepoint_folder_is_read_three_folders_deep():
    link = f"{SITE}/:f:/s/Docs/abc?e=1"
    pages = {
        link: _folder(LIBRARY, [("2023 - 2024", True), ("2025 - 2026", True), ("Terms of reference.pdf", False)]),
        _page(f"{LIBRARY}/2025 - 2026"): _folder(f"{LIBRARY}/2025 - 2026", [("4) 2 December", True),
                                                                           ("6) 17 February", True)]),
        _page(f"{LIBRARY}/2025 - 2026/4) 2 December"): _folder(f"{LIBRARY}/2025 - 2026/4) 2 December", [
            ("0. Agenda - 2 December.pdf", False), ("Minutes - 2nd December.pdf", False)]),
        _page(f"{LIBRARY}/2025 - 2026/6) 17 February"): _folder(f"{LIBRARY}/2025 - 2026/6) 17 February", [
            ("Minutes - 17 February 2026.pdf", False)]),
    }
    site = Shared(pages)
    docs = docsite.sharepoint_documents(site, link, date(2025, 9, 1))
    assert (link, 0) in site.asked                    # the link is asked for every time: it lets SharePoint serve
    assert not any("2023" in url for url, _ in site.asked)          # a council year before the start isn't opened
    meetings = docsite.dated_minutes(docs, link)
    assert [(m.date, [d.url.rsplit("/", 1)[-1] for d in m.documents]) for m in meetings] == [
        (date(2025, 12, 2), ["Minutes%20-%202nd%20December.pdf"]),          # its year from "2025 - 2026"
        (date(2026, 2, 17), ["Minutes%20-%2017%20February%202026.pdf"])]
    assert docs[0].url == f"{SITE}/sites/Docs/Shared%20Documents/Committees/Council/Terms%20of%20reference.pdf"
    # a page that lists nothing (SharePoint asking the visitor to sign in) is an error, never an empty folder
    pages[_page(f"{LIBRARY}/2025 - 2026")] = "<html><title>Sign in to your account</title></html>"
    with pytest.raises(docsite.SiteError):
        docsite.sharepoint_documents(Shared(pages), link, date(2025, 9, 1))


def test_five_more_councils_are_set_up():
    """Chelmsford, East Riding, Vale of Glamorgan, Mole Valley and North East Lincolnshire (15 December 2026)."""
    from councils import committees

    for gss, layouts in (("E07000070", {"filtered"}), ("E06000011", {"listing"}), ("W06000014", {"filtered"}),
                         ("E07000210", {"sharepoint"}), ("E06000012", {"filtered"})):
        c = councils()[gss]
        assert (c.system, c.modgov_status, c.is_authority) == ("docsite", "ok", False), gss
        own = docsite.sites()[gss]
        assert [committees.kind(x.title, gss) for x in own] == ["council", "cabinet"], gss
        assert {x.layout for x in own} == layouts, gss


def test_a_localgov_drupal_list_whose_links_are_named_after_their_dates_only():
    """East Lothian's and Comhairle nan Eilean Siar's committee pages (17 December 2026): a list of the committee's
    meetings whose links may name only the date, or nothing at all, on an address named after the date, among links
    to other committees' meetings; and a pager."""
    url = "https://www.example.gov.uk/council-and-democracy/committees/cabinet"
    page = ("<html><body><main>"
            '<ul><li><a href="/council-and-democracy/committees/cabinet/8-september-2026">8 September 2026</a></li>'
            '<li><a href="/council-and-democracy/committees/cabinet/12-may-2026"><span>Meeting</span></a></li>'
            '<li><a href="/council-and-democracy/committees/planning-committee/2-june-2026">2 June 2026</a></li>'
            '<li><a href="/council-and-democracy/committees/cabinet/agenda-papers">Papers</a></li></ul>'
            '<nav><a href="/council-and-democracy/committees/cabinet?page=1">Next</a></nav>'
            "</main></body></html>")
    meetings, more = docsite.parse_listing(page, url, "Cabinet", filtered=True, match=r"/committees/cabinet/\d")
    assert meetings == [(date(2026, 9, 8), f"{url}/8-september-2026"), (date(2026, 5, 12), f"{url}/12-may-2026")]
    assert more == [f"{url}?page=1"]


def test_a_meeting_address_ending_in_its_date_year_first_and_a_link_with_two_addresses_run_together():
    """East Staffordshire's meeting pages are named ".../council/2026-12-07"; one of Comhairle nan Eilean Siar's
    minutes is linked by two addresses run together (17 December 2026)."""
    url = "https://www.example.gov.uk/council-democracy/committees/2026-2027/council"
    page = ('<html><body><main><a href="/council-democracy/committees/council/2026-12-07">Meeting</a>'
            '<a href="/council-democracy/committees/council/2026-13-07">Meeting</a></main></body></html>')
    meetings, _ = docsite.parse_listing(page, url, "Council", filtered=True, match=r"/committees/council/\d")
    assert meetings == [(date(2026, 12, 7), "https://www.example.gov.uk/council-democracy/committees/council/2026-12-07")]
    doubled = ('<html><body><main><a href="https://www.example.gov.uk/files/A-1A-Minute-24-September-2025.pdf'
               'https://cms.example.gov.uk/files/A-1A-Minute-24-September-2025.pdf">Minute</a>'
               '<a href="https://www.example.gov.uk/go?to=https://other.example.org/x.pdf">Elsewhere</a></main></body></html>')
    assert [d.url for d in docsite.parse_meeting_page(doubled, "https://www.example.gov.uk/meeting")][0] == \
        "https://www.example.gov.uk/files/A-1A-Minute-24-September-2025.pdf"


def test_jadus_meeting_search_dates_each_link_from_its_own_row_and_follows_its_pages():
    """Inverclyde's meeting search (17 December 2026): ten meetings a page, each a row of <div>s with the date in a
    <time> (its datetime has a second date run on after it) and a link named only for the committee; a pager whose
    links are written "href = ..."."""
    url = "https://www.example.gov.uk/meetings/search?c=4"
    row = ('<div class="row"><div class="columns"><span><time itemprop="startDate" datetime="{}2019-09-03">'
           '<span>Oct</span><span>02</span></time></span></div><div class="columns"><p class="h4">'
           '<a href="/meetings/meeting/{}"><span class="linkColour">Example Council</span></a></p></div>'
           '<p class="row"><span>Location: </span><span>Council Chambers</span></p></div>')
    page = ("<html><body><main>" + row.format("2025-10-02", 3784) + row.format("2025-06-26", 3770)
            + '<div><a href="/meetings/meeting/9">Example Council</a><a href="/meetings/meeting/8">Example Council</a>'
              '<time datetime="2025-01-01"></time><time datetime="2025-02-01"></time></div>'
            + '<nav><ul class="pagination"><li><a href = "/meetings/search?c=4&amp;page=2" aria-label="Next">Next</a>'
              "</li></ul></nav></main></body></html>")
    meetings, more = docsite.parse_listing(page, url, "Example Council", filtered=True, match=r"/meetings/meeting/\d")
    assert meetings == [(date(2025, 10, 2), "https://www.example.gov.uk/meetings/meeting/3784"),
                        (date(2025, 6, 26), "https://www.example.gov.uk/meetings/meeting/3770")]
    assert more == ["https://www.example.gov.uk/meetings/search?c=4&page=2"]


def test_rows_inside_one_list_item_take_their_own_dates():
    """The same search with every row inside one <li> or <article>: each link still takes its own row's date, not
    the first row's (Inverclyde, where a page's ten meetings had been read as one)."""
    url = "https://www.example.gov.uk/meetings/search?c=4"
    row = ('<div class="row"><div class="columns"><span><time itemprop="startDate" datetime="{}2019-09-03">'
           '</time></span></div><div class="columns"><p class="h4">'
           '<a href="/meetings/meeting/{}"><span class="linkColour">Example Council</span></a></p></div></div>')
    for wrap in ("ul><li", "article"):
        page = (f"<html><body><main><{wrap}>" + row.format("2025-10-02", 3784) + row.format("2025-06-26", 3770)
                + f"</{wrap.split('><')[-1]}></main></body></html>")
        meetings, _ = docsite.parse_listing(page, url, "Example Council", filtered=True,
                                            match=r"/meetings/meeting/\d")
        assert meetings == [(date(2025, 10, 2), "https://www.example.gov.uk/meetings/meeting/3784"),
                            (date(2025, 6, 26), "https://www.example.gov.uk/meetings/meeting/3770")]


def test_jadus_minutes_named_with_spaced_dates_and_minute_books():
    """Inverclyde's meeting pages: the meeting's own minutes, added after it, named "07 Minute IC 28 10 2026" or
    "03 - IC  Min 02 10 2025"; and a "Minute Book" of other committees' minutes put to the meeting, which is never
    its own."""
    base = "https://www.example.gov.uk/meetings/documents/{}/{}.pdf"

    def meeting(d, names):
        return docsite.Meeting(d, "x", [docsite.Document(n, base.format(i, n)) for i, n in enumerate(names)])

    got = docsite.choose_minutes(meeting(date(2025, 10, 2), [
        "00 Ag -  IC - (02 10 2025)", "02 PUBLIC Minute Book for 02 10 2025", "03 - IC  Min 02 10 2025"]), [])
    assert [d.label for d in got] == ["03 - IC  Min 02 10 2025"]
    got = docsite.choose_minutes(meeting(date(2026, 10, 28), ["00 Ag -  IC", "07 Minute IC 28 10 2026"]), [])
    assert [d.label for d in got] == ["07 Minute IC 28 10 2026"]
    assert docsite.choose_minutes(meeting(date(2026, 12, 3), ["00 Ag -  IC", "Complete PUBLIC Minute Book"]), []) == []
