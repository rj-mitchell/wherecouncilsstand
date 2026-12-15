"""scripts/survey_sites.py: the survey of councils with no readable meetings system (docs/OPERATIONS.md, "Surveying
councils with no meetings system"). Made-up pages and a stand-in for the network: nothing is fetched."""

import csv
import importlib.util
import io
import sys
from datetime import date
from functools import partial
from pathlib import Path

import httpx
import pytest
from test_outreach import addresses

from councils.config import load_settings
from councils.registry import councils

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 11, 29)
SITE = "https://www.example.gov.uk"
COUNCIL = {"gss": "E07000032", "name": "Amber Valley Borough Council", "website": SITE}


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("survey_sites", ROOT / "scripts" / "survey_sites.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["survey_sites"] = mod       # its dataclasses look their module up by name
    spec.loader.exec_module(mod)
    yield mod
    del sys.modules["survey_sites"]


@pytest.fixture(autouse=True)
def no_network(script, monkeypatch):
    """No robots.txt is fetched, and nothing waits on an earlier test's requests."""
    monkeypatch.setattr(script.robots, "check", lambda url, ua: "allowed")
    monkeypatch.setattr(script.robots, "crawl_delay", lambda url, ua: 0.0)
    script.Site._last.clear()


def page(body: str, head: str = "") -> str:
    return f"<html><head><title>Example</title>{head}</head><body>{body}</body></html>"


def links(*pairs: tuple[str, str]) -> str:
    return "".join(f'<li><a href="{href}">{text}</a></li>' for href, text in pairs)


HOME = page('<nav><ul>' + links(("/council-tax", "Council Tax"), ("/bins", "Bins and recycling"),
                                ("/your-council", "Your council"),
                                ("/council-and-democracy", "Council and democracy"),
                                ("/planning/planning-committee", "Planning committee"),
                                ("/parish-councils/meetings", "Parish council meetings"),
                                ("/files/minutes.pdf", "Minutes"),
                                ("https://example.cmis.uk.com/example/Committees.aspx", "Committee meetings")) +
            '</ul></nav><main><p>Welcome.</p></main>',
            '<meta name="Generator" content="Drupal 10 (https://www.drupal.org)">'
            '<link rel="stylesheet" href="/themes/contrib/localgov_base/css/base.css">')
DEMOCRACY = page("<nav><ul>" + links(("/your-council", "Your council")) + "</ul></nav><main><ul>" +
                 links(("/councillors", "Your councillors"), ("/council-and-democracy/meetings", "Meetings, agendas and minutes"),
                       ("/council-and-democracy/elections", "Elections and voting")) + "</ul></main>")
COMMITTEES = page("<main><ul>" + links(("/meetings/planning", "Planning Committee"), ("/meetings/full-council", "Full Council"),
                                       ("/meetings/cabinet", "Cabinet")) + "</ul></main>")
SECTIONS = page("<main><h2>12 March 2026</h2><ul>" +
                links(("/files/council-agenda-12-march-2026.pdf", "Agenda (PDF, 240KB)"),
                      ("/files/council-minutes-12-march-2026.pdf", "Minutes (PDF, 310KB)")) +
                "</ul><h2>15 January 2026</h2><ul>" +
                links(("/files/council-agenda-15-january-2026.pdf", "Agenda"),
                      ("/files/council-minutes-15-january-2026.docx", "Minutes"),
                      ("/files/council-minutes-15-january-2026-appendix.pdf", "Minutes appendix A")) +
                "</ul><h2>20 November 2025</h2><ul>" + links(("/files/20-11-2025-minutes.pdf", "Draft minutes")) +
                "</ul></main>")
LISTING = page("<main><ul>" + links(("/meetings/council/2026-11-19", "Council: 19 November 2026"),
                                    ("/meetings/council/2026-09-17", "Council: 17 September 2026"),
                                    ("/meetings/council/2026-07-16", "Council: 16 July 2026"),
                                    ("/meetings/council/2026-05-21", "Annual Council: 21 May 2026")) + "</ul></main>")
MEETING = page("<main><h1>Council: 17 September 2026</h1><ul>" +
               links(("/downloads/file/812/council-agenda-pack", "Agenda pack"),
                     ("/downloads/file/845/council-minutes-17-september-2026", "Minutes")) + "</ul></main>")


@pytest.mark.parametrize("html, name, generator", [
    (HOME, "LocalGov Drupal", "Drupal 10 (https://www.drupal.org)"),
    (page("", '<meta name="generator" content="Drupal 9 (https://www.drupal.org)">'), "Drupal", "Drupal 9 (https://www.drupal.org)"),
    (page("", '<meta name="generator" content="WordPress 6.6">'), "WordPress", "WordPress 6.6"),
    (page('<img src="/wp-content/uploads/crest.png">'), "WordPress", ""),
    (page("", '<meta name="generator" content="Contensis CMS Version 16">'), "Contensis", "Contensis CMS Version 16"),
    (page('<script src="/umbraco/assets/site.js"></script>'), "Umbraco", ""),
    (page(links(("/site/scripts/meetings_index.php", "Meetings"))), "Jadu", ""),
    (page(links(("/directory/1/meetings/category/2", "Meetings"))), "Jadu", ""),
    (page(links(("/info/20004/council_and_democracy", "Council and democracy"))), "Jadu", ""),
    (page("<p>Welcome.</p>", '<meta name="generator" content="Example CMS">'), "", "Example CMS"),
    (page("<p>Welcome.</p>"), "", ""),
])
def test_the_sites_software_is_told_from_its_generator_and_its_own_addresses(script, html, name, generator):
    assert script.software(html) == (name, generator)


def test_a_link_to_a_meetings_system_is_found_by_its_address(script):
    html = page(links(("https://example.cmis.uk.com/example/Committees.aspx", "Committees"),
                      ("https://example.cmis.uk.com/example/Meetings.aspx", "Meetings"),
                      ("//democracy.example.gov.uk/ieListMeetings.aspx?CId=1", "Council"),
                      ("https://example.public-minutes.com/", "Minutes"),
                      ("/councillorsandcommittees/allCommittees.asp", "All committees"),
                      ("/site/scripts/meetings_index.php", "Meetings"),
                      ("/your-council", "Your council")) + '<iframe src="https://example.moderngov.co.uk/mgCalendarMonthView.aspx">')
    assert script.meetings_systems(html, SITE + "/") == [
        ("CMIS", "https://example.cmis.uk.com/example/Committees.aspx"),
        ("Modern.gov", "https://democracy.example.gov.uk/ieListMeetings.aspx?CId=1"),
        ("Public Minutes", "https://example.public-minutes.com/"),
        ("CoINS", SITE + "/councillorsandcommittees/allCommittees.asp"),
        ("Jadu meetings", SITE + "/site/scripts/meetings_index.php")]
    assert script.meetings_systems(page(links(("/your-council", "Your council"))), SITE) == []
    assert script.system_of(SITE + "/mgWebService.asmx/GetCommittees") == "Modern.gov"
    assert script.system_of("https://portal.example.info/cmis5/Meetings.aspx") == "CMIS"


def test_the_link_most_likely_to_lead_to_the_meetings_comes_first(script):
    found = script.candidates(HOME, SITE + "/", "example.gov.uk")
    # the council's own pages, best first: never council tax, a parish's meetings, the planning committee, a
    # document, or a meetings system (which is written down, not followed)
    assert [(text, url.removeprefix(SITE)) for _, url, text in found] == [
        ("Council and democracy", "/council-and-democracy"), ("Your council", "/your-council")]
    # further in, the page's own content is read, not the navigation
    assert [text for _, _, text in script.candidates(DEMOCRACY, SITE + "/council-and-democracy", "example.gov.uk",
                                                     deeper=True)] == ["Meetings, agendas and minutes"]
    # on a page of committees, full council and the cabinet (in the page's order), never planning
    assert [text for _, _, text in script.candidates(COMMITTEES, SITE + "/meetings", "example.gov.uk",
                                                     deeper=True)] == ["Full Council", "Cabinet"]
    # a part of the council's domain is its own site; another domain is not
    assert script.own("https://committees.example.gov.uk/x", "example.gov.uk")
    assert not script.own("https://example.gov.uk.elsewhere.org/x", "example.gov.uk")
    assert script.base_of("https://www.example.gov.uk/") == script.base_of("https://example.gov.uk") == "example.gov.uk"


def test_a_page_of_meetings_is_classed_by_its_layout(script):
    sections = script.assess(SECTIONS, SITE + "/meetings/full-council")
    assert (sections.layout, sections.sections, sections.minutes_links) == ("sections", 3, 3)
    # the document to try is a PDF titled as minutes: not the Word file, the agenda or the appendix
    assert sections.document == SITE + "/files/council-minutes-12-march-2026.pdf"
    listing = script.assess(LISTING, SITE + "/meetings/council")
    assert (listing.layout, len(listing.meetings), listing.minutes_links, listing.document) == ("listing", 4, 0, "")
    # the meeting read from a listing is the newest whose minutes should be out by now
    assert script.earlier_meeting(listing, TODAY) == SITE + "/meetings/council/2026-09-17"
    meeting = script.assess(MEETING, SITE + "/meetings/council/2026-09-17")
    assert (meeting.layout, meeting.minutes_links) == ("other", 1)
    assert meeting.document == SITE + "/downloads/file/845/council-minutes-17-september-2026"
    other = script.assess(DEMOCRACY, SITE + "/council-and-democracy")
    assert (other.layout, other.minutes_links, other.document) == ("other", 0, "")


def test_a_refusal_is_a_status_or_a_bot_checks_page(script):
    assert script.refusal(403, "text/html", "<html>Forbidden</html>") == "HTTP 403"
    assert script.refusal(429, "", "") == "HTTP 429" and script.refusal(401, "", "") == "HTTP 401"
    assert script.refusal(200, "text/html", "<html><title>Just a moment...</title></html>") == "a bot check"
    assert script.refusal(200, "text/html", "<script src='/_Incapsula_Resource?x=1'></script>") == "a bot check"
    assert script.refusal(200, "text/html", page("<p>Please complete the CAPTCHA to continue.</p>")) == "a bot check"
    # a council's own page that loads a captcha for a form is not a refusal; nor is a missing page or a document
    form = page('<script src="https://www.google.com/recaptcha/api.js"></script>' + links(*[(f"/p{n}", "Page") for n in range(12)]))
    assert script.refusal(200, "text/html; charset=utf-8", form) == ""
    assert script.refusal(404, "text/html", "<html>Not found</html>") == ""
    assert script.refusal(200, "application/pdf", "") == ""


def site_of(pages: dict[str, object], asked: list[str]):
    """A stand-in for the network: the pages by path; anything else is not found."""
    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        found = pages.get(request.url.path)
        if isinstance(found, httpx.Response):
            return found
        if isinstance(found, bytes):
            return httpx.Response(200, content=found, headers={"content-type": "application/pdf"})
        if found is None:
            return httpx.Response(404, text="<html>Not found</html>", headers={"content-type": "text/html"})
        return httpx.Response(200, text=found, headers={"content-type": "text/html; charset=utf-8"})

    return handler


@pytest.fixture
def surveyed(script, monkeypatch):
    """Survey the made-up council on the pages given: (its row, the addresses asked for, in order)."""
    def go(pages: dict[str, object], text: str = "Minutes of the meeting of the Council. " * 20):
        asked: list[str] = []
        monkeypatch.setattr(script.httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(site_of(pages, asked))))
        monkeypatch.setattr(script.documents, "pdf_text", lambda data: text)
        site = script.Site(load_settings(**{"modgov.min_interval_seconds": 0}))
        assert site.user_agent == load_settings().modgov["user_agent"]      # the crawler names itself
        try:
            return script.survey(COUNCIL, site, TODAY), asked
        finally:
            site.close()

    return go


def test_a_council_is_surveyed_from_its_home_page_to_one_minutes_document(script, surveyed):
    row, asked = surveyed({"/": HOME, "/council-and-democracy": DEMOCRACY, "/council-and-democracy/meetings": COMMITTEES,
                           "/meetings/full-council": SECTIONS, "/files/council-minutes-12-march-2026.pdf": b"%PDF-1.7 ..."})
    assert [a.removeprefix(SITE) for a in asked] == ["", "/council-and-democracy", "/council-and-democracy/meetings",
                                                     "/meetings/full-council", "/files/council-minutes-12-march-2026.pdf"]
    assert row == {
        "gss": "E07000032", "name": "Amber Valley Borough Council", "website": SITE, "status": "ok",
        "software": "LocalGov Drupal", "generator": "Drupal 10 (https://www.drupal.org)",
        # the most useful finding: the home page links to a meetings system the registry doesn't know of
        "meetings_system": "CMIS", "meetings_system_url": "https://example.cmis.uk.com/example/Committees.aspx",
        "meetings_page": SITE + "/meetings/full-council", "layout": "sections", "minutes_links": 3,
        "minutes_document": SITE + "/files/council-minutes-12-march-2026.pdf", "minutes_text": "text",
        "requests": 5, "notes": "3 dated headings with documents", "surveyed": "2026-11-29"}
    assert set(row) == set(script.FIELDS)


def test_a_listing_is_followed_to_one_meeting_and_a_scan_is_told(script, surveyed):
    pages = {"/": page(links(("/meetings/council", "Council meetings"))), "/meetings/council": LISTING,
             "/meetings/council/2026-09-17": MEETING,
             "/downloads/file/845/council-minutes-17-september-2026": b"%PDF-1.4 scanned"}
    row, asked = surveyed(pages, text=" \n")
    assert len(asked) == 4 and asked[2] == SITE + "/meetings/council/2026-09-17"
    assert (row["status"], row["meetings_page"], row["layout"], row["minutes_links"]) == (
        "ok", SITE + "/meetings/council", "listing", 0)
    assert (row["minutes_text"], row["software"], row["meetings_system"]) == ("scanned", "Jadu", "")
    assert row["notes"] == ("links that look like minutes on the one meeting's page read "
                            f"({SITE}/meetings/council/2026-09-17): 1; 4 links to a page for each meeting")


def test_never_more_than_six_requests_to_a_council(script, surveyed):
    """A site that leads further and further in is left after the home page and four more pages, with one request
    kept for a minutes document that was never found."""
    def deeper(n: int) -> str:
        return page("<main>" + links((f"/meetings/{n + 1}", f"Committee meetings {n + 1}")) + "</main>")

    pages = {"/": page(links(("/meetings/1", "Committee meetings")))} | {f"/meetings/{n}": deeper(n) for n in range(1, 30)}
    row, asked = surveyed(pages)
    assert len(asked) == script.MAX_REQUESTS - 1 == 5 and row["requests"] == 5
    assert (row["status"], row["layout"], row["minutes_text"]) == ("ok", "other", "not fetched")
    assert row["meetings_page"] == SITE + "/meetings/1" and "no minutes document was found" in row["notes"]


def test_a_refusal_stops_the_council_at_once_and_no_address_is_written(script, surveyed):
    """A 403, or a bot check's page, is not asked again or worked around: the row says "refused" and keeps what the
    home page told. The refusal's page quotes the address it refused, which is written nowhere."""
    blocked = httpx.Response(403, text="<html><title>Access denied</title>Your IP 10.20.30.40 has been blocked</html>",
                             headers={"content-type": "text/html"})
    row, asked = surveyed({"/": HOME, "/council-and-democracy": blocked, "/your-council": DEMOCRACY})
    assert [a.removeprefix(SITE) for a in asked] == ["", "/council-and-democracy"]       # nothing after the refusal
    assert (row["status"], row["software"], row["meetings_system"]) == ("refused", "LocalGov Drupal", "CMIS")
    assert row["minutes_text"] == "not fetched" and "refused a request (HTTP 403" in row["notes"]

    # a bot check that answers 200, on the home page itself
    check = page("<p>Checking your browser before you continue. Request from 10.20.30.40.</p>").replace(
        "<title>Example", "<title>Just a moment...")
    row, asked = surveyed({"/": check})
    assert (row["status"], len(asked)) == ("refused", 1) and "a bot check" in row["notes"]

    # an address a page does get into a row (here, its generator) is taken out as the row is written
    row, _ = surveyed({"/": page("<p>Welcome.</p>", '<meta name="generator" content="Example CMS at 10.20.30.40">')})
    out = io.StringIO()
    script.write([row], out)
    (written,) = csv.DictReader(io.StringIO(out.getvalue()))
    assert written["generator"] == "Example CMS at [address removed]" and "10.20.30.40" not in out.getvalue()
    assert script.scrub("from 2001:db8::8a2e:370:7334, or 10.1.2.3") == "from [address removed], or [address removed]"
    assert script.scrub("https://www.example.gov.uk/meetings/2026\n") == "https://www.example.gov.uk/meetings/2026"
    # and the script itself carries none
    assert addresses((ROOT / "scripts" / "survey_sites.py").read_text()) == []


def test_a_site_that_cant_be_reached_or_has_no_address_is_said_so(script, monkeypatch):
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused by 10.20.30.40")

    monkeypatch.setattr(script.httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(down)))
    site = script.Site(load_settings(**{"modgov.min_interval_seconds": 0}))
    row = script.survey(COUNCIL, site, TODAY)
    assert (row["status"], row["requests"], row["notes"]) == ("unreachable", 1, "a request failed (ConnectError)")
    assert script.survey(COUNCIL | {"website": ""}, site, TODAY)["status"] == "no website"
    # robots.txt forbids the site (only where the settings' robots rules are obeyed): nothing is asked
    monkeypatch.setattr(script.robots, "check", lambda url, ua: "forbidden")
    row = script.survey(COUNCIL, script.Site(load_settings(**{"modgov.min_interval_seconds": 0})), TODAY)
    assert (row["status"], row["requests"], row["notes"]) == ("robots", 0, "robots.txt forbids the page")


def test_requests_to_one_site_are_spaced_and_crawl_delay_is_honoured(script, monkeypatch):
    waits: list[float] = []
    monkeypatch.setattr(script.time, "sleep", waits.append)
    monkeypatch.setattr(script.httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(
        site_of({"/": HOME, "/a": HOME}, []))))
    site = script.Site(load_settings())                       # a second between requests, as the settings say
    site.get(SITE + "/")
    site.get(SITE + "/a")
    assert len(waits) == 2 and all(0.9 < w <= 1.0 for w in waits)      # after robots.txt, and after the first page
    monkeypatch.setattr(script.robots, "crawl_delay", lambda url, ua: 5.0)
    site.get(SITE + "/")
    assert 4.9 < waits[-1] <= 5.0
    # another council's requests to the same site wait their turn too
    script.Site(load_settings()).get(SITE + "/a")
    assert len(waits) == 4 and 4.9 < waits[-1] <= 5.0
    # a redirect is a request too: it is followed after the same wait, and counted
    moved = httpx.Response(301, headers={"location": "/a"})
    monkeypatch.setattr(script.httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(
        site_of({"/old": moved, "/a": HOME}, []))))
    site = script.Site(load_settings())
    answer = site.get(SITE + "/old")
    assert (answer.url, answer.status, site.requests, site.fetches) == (SITE + "/a", 200, 2, 1)
    assert len(waits) == 6 and 4.9 < waits[-1] <= 5.0


def test_the_councils_surveyed_are_those_with_no_meetings_system_or_the_ones_named(script):
    rows = script.chosen()
    # every council the registry gives no meetings system (34 on 29 November 2026, 18 on 15 December 2026)
    assert len(rows) == sum(1 for c in councils().values() if c.modgov_status == "none" and not c.is_authority)
    assert len(rows) > 10 and {r["modgov_status"] for r in rows} == {"none"}
    assert all(r["website"].startswith("https://") for r in rows)
    assert [r["name"] for r in script.chosen(["e47000006", "E07000032"])] == [
        "Tees Valley Combined Authority", "Amber Valley Borough Council"]
    with pytest.raises(SystemExit, match="not in the registry: X1"):
        script.chosen(["X1"])


def test_the_survey_is_written_as_one_row_a_council_with_the_date_of_the_run(script, monkeypatch, tmp_path, capsys):
    pages = {"/": HOME, "/council-and-democracy": DEMOCRACY, "/council-and-democracy/meetings": COMMITTEES,
             "/meetings/full-council": SECTIONS, "/files/council-minutes-12-march-2026.pdf": b"%PDF-1.7 ..."}
    monkeypatch.setattr(script.httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(site_of(pages, []))))
    monkeypatch.setattr(script.documents, "pdf_text", lambda data: "Minutes of the meeting. " * 20)
    monkeypatch.setattr(script, "load_settings", lambda: load_settings(**{"modgov.min_interval_seconds": 0}))
    two = [COUNCIL | {"gss": "X2", "name": "Zebra Council"}, COUNCIL]
    monkeypatch.setattr(script, "chosen", lambda codes=(): two)
    out = tmp_path / "research" / "survey.csv"
    script.main(["--out", str(out), "--workers", "2"])
    written = list(csv.DictReader(out.open(encoding="utf-8")))
    assert list(written[0]) == script.FIELDS and "notes" in script.FIELDS
    assert [r["name"] for r in written] == ["Amber Valley Borough Council", "Zebra Council"]      # in order of name
    assert {r["surveyed"] for r in written} == {date.today().isoformat()}
    assert {(r["status"], r["layout"], r["minutes_text"]) for r in written} == {("ok", "sections", "text")}
    said = capsys.readouterr()
    assert said.out == "" and "Zebra Council: ok; LocalGov Drupal; CMIS; layout sections; minutes text" in said.err
    # to standard output, for a run in the container
    script.main(["--out", "-"])
    assert capsys.readouterr().out.splitlines()[0] == ",".join(script.FIELDS)
