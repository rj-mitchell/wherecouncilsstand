"""Council and vote pages as the server sends them: their own title, description, canonical link, structured data and
readable text for readers without scripts and search engines (api/plaintext.py), and the sitemap."""

import json
import re
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from notices import notice as built_notice
from test_pipeline import BARNSLEY, GUILDFORD, settings  # noqa: F401 - the fixture
from wts_core.dates import long_date

from councils import store
from councils.api.app import create_app
from councils.api.plaintext import page_with_meta, with_text
from councils.state import open_state

SHELL = """<!doctype html>
<html lang="en-GB">
  <head>
    <meta charset="utf-8" />
    <meta property="og:image" content="https://wherecouncilsstand.com/family/card.png">
    <title>{title}</title>
    <meta name="description" content="A generic description." />
  </head>
  <body>
    <main id="main">
      <div id="app"></div>
      <noscript><p>This page needs JavaScript. The minutes themselves are on each council's own website.</p></noscript>
    </main>
  </body>
</html>"""
VOTE = f"{BARNSLEY}:1:10:0"


@pytest.fixture
def site(settings, tmp_path):  # noqa: F811
    dist = tmp_path / "dist"
    dist.mkdir()
    for name, title in (("index", "Where Councils Stand"), ("councils", "Councils"), ("council", "Council"),
                        ("vote", "Named vote")):
        (dist / f"{name}.html").write_text(SHELL.format(title=title))
    for name in ("about", "methodology", "use-it", "small-print", "data", "status", "named", "404"):
        (dist / f"{name}.html").write_text(f"<!doctype html><title>{name}</title>")
    settings.raw.setdefault("paths", {})["web_dist"] = str(dist)
    store.parquet.write(settings.parquet_dir, "votes", BARNSLEY, [
        {"vote_id": VOTE, "item_id": f"{BARNSLEY}:1:10", "meeting_id": f"{BARNSLEY}:1", "gss": BARNSLEY,
         "date": date(2025, 2, 26), "year": 2025, "question": "motion", "outcome": "lost", "member_id": m,
         "name": n, "vote": side, "excerpt": "Upon being put to the vote the motion was <lost>."}
        for m, n, side in (("1", "Kitching", "for"), ("2", "Houghton", "against"), ("3", "Franklin", "against"))])
    return TestClient(create_app(settings, state=open_state(settings)))


def ld(html: str) -> dict:
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html).group(1))


def test_a_council_page_carries_its_own_details_and_readable_text(site):
    r = site.get(f"/councils/{BARNSLEY.lower()}")
    html = r.text
    assert r.status_code == 200
    # in everyday words, and a description that leads with who is in control and the latest named vote (the research
    # plan of 8 December 2026, C1)
    assert "<title>Barnsley Metropolitan Borough Council: councillors’ votes and decisions | Where Councils " \
           "Stand</title>" in html
    assert html.count("<title>") == 1 and "A generic description" not in html
    assert f'<link rel="canonical" href="https://wherecouncilsstand.com/councils/{BARNSLEY}" />' in html
    assert re.search(r'<meta name="description" content="Barnsley Metropolitan Borough Council: Labour in overall '
                     r'control\. Latest named vote[,:] 26 February 2025', html)
    assert 'property="og:image"' in html and 'property="og:title"' in html and "noindex" not in html
    data = ld(html)
    assert data["about"]["@type"] == "GovernmentOrganization" and data["about"]["identifier"]["value"] == BARNSLEY
    # the readable text is in the app's root, where the app draws the page, and the "needs JavaScript" note is gone
    app = html[html.index('<div id="app">'):html.index("</main>")]
    assert "<h1>Barnsley Metropolitan Borough Council</h1>" in app and "Members by party" in app
    assert "Labour: 2" in app and "Liberal Democrats: 1" in app and "Latest meetings" in app
    assert f'<a href="/votes/{VOTE}">Notice of Motion - Weekly Bin Collections</a>' in app
    assert "For 1, Against 2, Abstained 0" in app
    assert "needs JavaScript" not in html
    # the first section is the latest meeting and the latest named votes (C2), before the members by party
    first = app.index('<h2 id="recent">Recent decisions and named votes</h2>')
    assert first < app.index("Members by party") and first < app.index(f'<a href="/votes/{VOTE}">')
    assert '<p>Latest meeting: <a href="u">Full Council</a>, 26 February 2025.' in app


def test_the_postcode_box_asks_the_lookup_and_goes_to_the_council(site, monkeypatch):
    """The research plan of 8 December 2026, C3: a plain form on the councils page, posted to this site, which asks
    the charity's postcode lookup (api/find.py) and goes to the council; the postcode is never in an address."""
    from councils.api import find

    html = site.get("/councils").text
    box = html[html.index('<form class="find wts-panel" id="find"'):]
    assert 'method="post" action="/api/find"' in box and 'name="postcode"' in box
    assert "Find your council by postcode" in box and "is not kept" in box
    asked: list[str] = []

    def lookup(code: str) -> list[str]:
        asked.append(code)
        return {"S70 2TA": [BARNSLEY], "GU1 4UB": [GUILDFORD, "E10000030"], "ZZ1 1ZZ": []}[code]

    monkeypatch.setattr(find, "ask", lookup)

    def post(postcode: str):
        return site.post("/api/find", content=f"postcode={postcode}",
                         headers={"Content-Type": "application/x-www-form-urlencoded"}, follow_redirects=False)

    r = post("s70+2ta")
    assert r.status_code == 303 and r.headers["location"] == f"/councils/{BARNSLEY}" and asked == ["S70 2TA"]
    # a two-tier area: both councils, listed on the councils page (one may not be covered yet)
    assert post("GU14UB").headers["location"] == f"/councils?found={GUILDFORD},E10000030#find"
    assert post("ZZ1+1ZZ").headers["location"] == "/councils?postcode=notfound#find"
    assert post("not+a+postcode").headers["location"] == "/councils?postcode=invalid#find" and len(asked) == 3

    def down(code: str) -> list[str]:
        raise OSError("unreachable")

    monkeypatch.setattr(find, "ask", down)
    assert post("S70+2TA").headers["location"] == "/councils?postcode=unavailable#find"
    # what is said on the way back, without the postcode
    said = site.get("/councils?postcode=notfound").text
    assert 'role="alert">No council was found for that postcode.' in said and 'aria-invalid="true"' in said
    both = site.get(f"/councils?found={BARNSLEY},{GUILDFORD}").text
    assert (f'That postcode is in the area of two councils: <a href="/councils/{BARNSLEY}">Barnsley Metropolitan '
            f'Borough Council</a> (metropolitan borough council) and <a href="/councils/{GUILDFORD}">') in both


def test_the_lookups_answer_is_read_for_its_councils():
    from councils.api import find

    assert find.postcode(" sw1a1aa ") == "SW1A 1AA" and find.postcode("M1 1AE") == "M1 1AE"
    assert find.postcode("SW1A") is None and find.postcode("<script>") is None
    page = ('<li><a href="https://wherecouncilsstand.com/councils/E07000209">Guildford Borough Council</a></li>'
            '<li><a href="https://wherecouncilsstand.com/councils/E10000030">Surrey County Council</a></li>'
            '<a href="https://wherecouncilsstand.com/councils/E07000209">again</a>'
            '<a href="https://wherelandlordsstand.com/areas/guildford/">landlords</a>')
    assert find.councils(page) == ["E07000209", "E10000030"]


def test_a_vote_page_names_each_councillor_and_their_party(site):
    html = site.get(f"/votes/{VOTE}").text
    # its own title (api/titles.py; test_titles.py): the item, the result and count, the council and the date
    assert "<title>Notice of Motion - Weekly Bin…: lost 1–2 – Barnsley, 26 Feb 2025 | Where Councils " \
           "Stand</title>" in html
    assert f'href="https://wherecouncilsstand.com/votes/{VOTE}"' in html
    assert "Hannah Kitching (Liberal Democrats)" in html and "<h2>Against (2)</h2>" in html
    assert "the motion was &lt;lost&gt;." in html and "<lost>" not in html    # every value escaped
    # about the council, citing the minutes; the meeting is not marked as an Event (Search Console, 24 November 2026)
    assert ld(html)["about"]["@type"] == "GovernmentOrganization" and "Event" not in str(ld(html))


def test_unknown_councils_and_votes_are_404_and_not_indexed(site):
    r = site.get("/councils/E99999999")
    assert r.status_code == 404 and "Council not found" in r.text and 'content="noindex"' in r.text
    r = site.get(f"/votes/{GUILDFORD}:9:9:0")
    assert r.status_code == 404 and "Named vote not found" in r.text


def test_the_list_of_councils_and_the_home_page_can_be_read_without_scripts(site):
    html = site.get("/councils").text
    assert f'<a href="/councils/{BARNSLEY}">Barnsley Metropolitan Borough Council</a>' in html
    assert "Not covered yet" in html and 'rel="canonical" href="https://wherecouncilsstand.com/councils"' in html
    home = site.get("/").text
    assert '<h1 class="wts-display">Council decisions, from the minutes</h1>' in home
    assert '"@type": "WebSite"' not in home      # the kit's publisher.html gives the site's one #website node
    assert 'rel="canonical" href="https://wherecouncilsstand.com/"' in home


def test_the_home_page_without_scripts_says_how_to_read_the_site_around_the_checking_panel(site, tmp_path):
    """The home page has two places for the app, with the checking panel between them (web/index.html; decision 43),
    and the server writes into both for readers without scripts and search engines: the heading and the introduction
    in the app's words and, where the question box would be, what such a reader can do; then, after the panel, what
    the record holds and the questions to try. The line on AI briefings is the panel's, so the server doesn't say it
    again."""
    (tmp_path / "dist" / "index.html").write_text(SHELL.format(title="Where Councils Stand").replace(
        '<div id="app"></div>', '<div id="app"></div>\n<section id="proof">The panel.</section>\n'
                                '<div id="app-rest"></div>'))
    home = site.get("/").text
    top = home[home.index('<div id="app">'):home.index('<section id="proof">')]
    rest = home[home.index('<div id="app-rest">'):home.index("</main>")]
    assert '<h1 class="wts-display">Council decisions, from the minutes</h1>' in top
    assert "and England’s strategic authorities and Wales’s corporate joint committees at their boards" in top
    assert "Asking a question needs JavaScript. The rest of the site works without it" in top
    assert '<a href="/councils">list of councils</a>' in top and '<a href="/topics">topic briefings</a>' in top
    assert "every citation is checked" not in home and "Questions to try" not in top
    assert rest.startswith('<div id="app-rest"><p>The record holds ') and "named votes from" in rest
    assert '<a href="/councils">Which councils are covered</a>' in rest
    assert rest.index("Which councils are covered") < rest.index("<h2>Questions to try</h2>")
    assert "<li>What have councils decided about weekly bin collections since 2023?</li>" in rest
    assert "needs JavaScript. The minutes themselves" not in home


def every_sitemap(client) -> str:
    """The sitemap index and every sitemap it lists, as one text."""
    index = client.get("/sitemap.xml").text
    return index + "".join(client.get(loc.split("wherecouncilsstand.com", 1)[-1]).text
                           for loc in re.findall(r"<loc>(.*?/sitemaps/.*?)</loc>", index))


def sitemap_entries(site) -> dict[str, list[tuple[str, str]]]:
    """Each sitemap the index lists, by its address: its pages' addresses and dates."""
    base = "https://wherecouncilsstand.com"
    out = {}
    for loc in re.findall(r"<loc>(.*?)</loc>", site.get("/sitemap.xml").text):
        r = site.get(loc.removeprefix(base))
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
        out[loc] = re.findall(r"<url><loc>(.*?)</loc>(?:<lastmod>(.*?)</lastmod>)?</url>", r.text)
    return out


def test_sitemap_lists_every_council_and_vote(site):
    r = site.get("/sitemap.xml")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
    assert r.text.startswith('<?xml version="1.0" encoding="UTF-8"?><sitemapindex ')
    base = "https://wherecouncilsstand.com"
    maps = sitemap_entries(site)
    assert list(maps) == [f"{base}/sitemaps/pages.xml", f"{base}/sitemaps/councils.xml",
                          f"{base}/sitemaps/topics.xml", f"{base}/sitemaps/votes-2025.xml"]
    # the topics' list, undated while no topic has a briefing (tests/test_topics.py has them written)
    assert maps[f"{base}/sitemaps/topics.xml"] == [(f"{base}/topics", "")]
    pages = [u for u, _ in maps[f"{base}/sitemaps/pages.xml"]]
    assert pages[:2] == [f"{base}/", f"{base}/councils"]
    assert {f"{base}/about", f"{base}/use-it", f"{base}/small-print", f"{base}/data", f"{base}/status",
            f"{base}/named"} <= set(pages)
    assert f"{base}/404" not in pages and all(not when for _, when in maps[f"{base}/sitemaps/pages.xml"])
    councils = dict(maps[f"{base}/sitemaps/councils.xml"])
    # a council's date is that of its latest meeting read; one not covered has none
    assert councils[f"{base}/councils/{BARNSLEY}"] == "2025-02-26" and len(councils) > 300
    assert councils[f"{base}/councils/E06000001"] == ""
    assert maps[f"{base}/sitemaps/votes-2025.xml"] == [(f"{base}/votes/{VOTE}", "2025-02-26")]
    # the index gives each sitemap's newest date, and none for the pages of text
    assert "<sitemap><loc>https://wherecouncilsstand.com/sitemaps/pages.xml</loc></sitemap>" in r.text
    assert "<loc>https://wherecouncilsstand.com/sitemaps/votes-2025.xml</loc><lastmod>2025-02-26</lastmod>" in r.text
    assert site.get("/sitemaps/votes-1999.xml").status_code == 404
    # robots.txt names the index alone
    robots = (Path(__file__).parents[1] / "web" / "public" / "robots.txt").read_text()
    assert re.findall(r"(?m)^Sitemap: (.*)$", robots) == [f"{base}/sitemap.xml"]


def robots_allows(robots: str, path: str) -> bool:
    """Whether robots.txt lets `User-agent: *` fetch ``path`` (its path and query), as Google reads it (RFC 9309) and
    as the charity's crawler check does: the longest matching rule wins, and Allow wins a tie."""
    best, allow = -1, True
    for kind, rule in re.findall(r"(?mi)^(allow|disallow):[ \t]*(\S*)", robots):
        pattern = re.escape(rule).replace(r"\*", ".*").replace(r"\$", "$") if rule else None
        if pattern and re.match(pattern, path) and (len(rule) > best or (len(rule) == best and kind.lower() == "allow")):
            best, allow = len(rule), kind.lower() == "allow"
    return allow


def test_robots_opens_what_the_pages_draw_from_and_nothing_that_costs_or_writes(site):
    """Google's renderer obeys robots.txt for the fetches a page makes, so a page that draws its record from a closed
    address shows search engines an error. The charity's crawler check found the list of councils, a council's page
    and a vote's page doing so on 21 November 2026 (decision 30)."""
    robots = (Path(__file__).parents[1] / "web" / "public" / "robots.txt").read_text()
    assert re.findall(r"(?m)^User-agent: (.*)$", robots) == ["*"]
    # the free, read-only addresses the pages draw from (web/src/api.ts, status.ts), as the pages ask for them
    drawn = ["/api/meta", "/api/councils", f"/api/councils/{BARNSLEY}", "/api/votes/E07000212%3A1155%3A6607%3A0",
             f"/api/votes/{VOTE}", "/api/status", "/api/statements?page=%2Fvotes%2FE08000038%3A1%3A10%3A0",
             f"/api/statements?council={BARNSLEY}"]
    assert [p for p in drawn if not robots_allows(robots, p)] == []
    # what costs money, writes, holds a reader's own work or is for the owner stays closed, as does anything new
    closed = ["/api/ask", "/api/search", "/api/briefings/abc123", "/api/report", "/api/statements", "/api/check",
              "/api/openapi.json", "/api/health", "/api/corrections", "/api/anything-added-later"]
    assert [p for p in closed if robots_allows(robots, p)] == []
    # every address that takes a POST is closed at the address it is posted to
    posted = {r.path for r in site.app.routes if "POST" in getattr(r, "methods", set())}
    assert posted >= {"/api/ask", "/api/report", "/api/statements"}
    assert [p for p in sorted(posted) if robots_allows(robots, p)] == []
    # the pages themselves are open, and /api/ is closed after the addresses it allows
    assert all(robots_allows(robots, p) for p in ["/", "/councils", f"/councils/{BARNSLEY}", f"/votes/{VOTE}"])
    rules = re.findall(r"(?m)^((?:Allow|Disallow): .*)$", robots)
    assert rules[-1] == "Disallow: /api/" and all(r.startswith("Allow: ") for r in rules[:-1])


def test_no_sitemap_holds_more_than_the_protocol_allows(site, monkeypatch):
    from councils.api import app as app_module

    monkeypatch.setattr(app_module, "SITEMAP_MAX", 1)
    data = site.app.state.councils.data
    monkeypatch.setattr(type(data), "vote_dates", lambda self: [(f"{BARNSLEY}:1:10:{n}", "2025-02-26")
                                                                for n in range(3)])
    names = [u.rsplit("/", 1)[1] for u in sitemap_entries(site)]
    assert names[3:] == ["votes-2025-1.xml", "votes-2025-2.xml", "votes-2025-3.xml"]


def test_a_page_is_sent_as_it_is_if_the_record_cannot_be_read(site, monkeypatch):
    from councils.api import data

    monkeypatch.setattr(data.Data, "council", lambda self, gss: 1 / 0)
    r = site.get(f"/councils/{BARNSLEY}")
    assert r.status_code == 200 and "<title>Council</title>" in r.text and '<div id="app"></div>' in r.text


def test_shell_helpers_escape_and_replace():
    page = page_with_meta(SHELL.format(title="Old"), title='A "quoted" <title>', description="D & E",
                          url="https://x/y", data={"name": "</script><b>"})
    assert "<title>A &quot;quoted&quot; &lt;title&gt;</title>" in page and "Old" not in page
    assert 'content="D &amp; E"' in page and "</script><b>" not in page and "<\\/script>" in page
    assert with_text(page, None) == page and "needs JavaScript" not in with_text(page, "<p>x</p>")


def test_the_pages_dates_are_written_as_the_sites_own_function_wrote_them_every_day_of_every_month():
    """The readable pages write a date with the package's ``wts_core.dates.long_date`` (wts-core 0.3.0), where
    api/plaintext.py had a function of its own. The site's own is copied here as it was, and the two give the same
    text, byte for byte, for every day from the earliest a council's record can reach (25 February 2014) to the end
    of 2030, given as a date, as a day's text and as a time's text (a statement's `shown_on`, a correction's day, a
    vote's or a meeting's date); and nothing for nothing. The pages recorded from the site before the package
    (tests/golden/pages.json, tests/test_parity.py) are unchanged. The one difference is where the server's
    language is not English: the site's own then wrote the month in that language, and the package's never does.
    The server's image sets no language, so it wrote English there too."""
    from datetime import timedelta

    from councils.api.plaintext import long_date

    def the_sites_own(iso):                                 # api/plaintext.py before wts-core 0.3.0
        if not iso:
            return ""
        d = iso if isinstance(iso, date) else date.fromisoformat(str(iso)[:10])
        return f"{d.day} {d.strftime('%B %Y')}"

    day, months = date(2014, 2, 25), set()
    while day <= date(2030, 12, 31):
        for given in (day, day.isoformat(), f"{day.isoformat()}T10:41:07+00:00"):
            assert long_date(given) == the_sites_own(given), given
        months.add((day.year, day.month))
        day += timedelta(days=1)
    assert len(months) == 203 and {m for _, m in months} == set(range(1, 13))
    for nothing in (None, ""):
        assert long_date(nothing) == the_sites_own(nothing) == ""
    assert long_date("2026-11-16") == "16 November 2026" and long_date(date(2024, 2, 29)) == "29 February 2024"


SOUTH_YORKSHIRE = "E47000002"


def test_an_authority_page_and_its_councils_pages_link_both_ways(site, settings):  # noqa: F811
    """South Yorkshire's board with Barnsley's leader on it (made-up rows): the authority's page names its kind,
    mayor, constituent councils and members by role; Barnsley's page says it is part of the authority."""
    from test_pipeline import item, meeting

    d = date(2025, 3, 19)
    m = {**meeting(SOUTH_YORKSHIRE, 5, d), "kind": "board", "committee_title": "Mayoral Combined Authority Board"}
    store.parquet.write(settings.parquet_dir, "meetings", SOUTH_YORKSHIRE, [m])
    store.parquet.write(settings.parquet_dir, "items", SOUTH_YORKSHIRE, [item(
        SOUTH_YORKSHIRE, 5, 50, d, "Budget", "RESOLVED that the mayor's budget be approved.")])
    base = {"meeting_id": f"{SOUTH_YORKSHIRE}:5", "gss": SOUTH_YORKSHIRE, "date": d, "year": 2025, "member_type": "U",
            "attendance": "Present, as expected", "ward": ""}
    store.parquet.write(settings.parquet_dir, "attendance", SOUTH_YORKSHIRE, [
        {**base, "member_id": "1", "name": "Mayor Oliver Coppard", "role": "Chair", "party_label": "LAB",
         "party": "LAB", "member_role": "mayor", "party_source": "as elected", "representing": "SYMCA"},
        {**base, "member_id": "2", "name": "Councillor Sir Steve Houghton", "role": "Committee Member",
         "party_label": "LAB", "party": "LAB", "member_role": "constituent", "party_source": "home council",
         "home_gss": BARNSLEY, "representing": "Barnsley Council"},
        {**base, "member_id": "", "name": "[name removed]", "role": "Committee Member", "party_label": "",
         "party": "", "member_role": "appointed", "representing": "Business Advisory Board"}])
    store.parquet.write(settings.parquet_dir, "votes", SOUTH_YORKSHIRE, [])

    page = site.get(f"/api/councils/{SOUTH_YORKSHIRE}").json()
    assert page["loaded"] and page["kind_name"] == "Mayoral combined authority"
    assert page["control"]["name"] == "Mayor: Labour" and page["control"]["mayor"] == "Oliver Coppard"
    assert [c["name"] for c in page["constituents"]][0] == "Barnsley Metropolitan Borough Council"
    members = page["members"]["members"]
    assert [x["role"] for x in members] == ["mayor", "constituent", "appointed"]
    assert members[1]["name"] == "Sir Steve Houghton" and members[1]["home"]["gss"] == BARNSLEY
    assert members[2]["name"] is None
    html = site.get(f"/councils/{SOUTH_YORKSHIRE}").text
    app = html[html.index('<div id="app">'):html.index("</main>")]
    assert "Mayoral combined authority" in app and "<dt>Mayor</dt><dd>Oliver Coppard (Labour)" in app
    assert f'<a href="/councils/{BARNSLEY}">Barnsley Metropolitan Borough Council</a>' in app
    assert "Name not shown (not a councillor)" in app and "Business Advisory" not in app
    assert ld(html)["about"]["additionalType"] == "Mayoral combined authority"
    barnsley = site.get(f"/councils/{BARNSLEY}").text
    assert f'Part of: <a href="/councils/{SOUTH_YORKSHIRE}">South Yorkshire Mayoral Combined Authority</a>' in barnsley
    assert ld(barnsley)["about"]["memberOf"][0]["name"] == "South Yorkshire Mayoral Combined Authority"
    listing = site.get("/councils").text
    assert "<h2>Strategic authorities</h2>" in listing and "Greater London Authority" in listing
    totals = site.get("/api/status").json()
    assert totals["authorities"] == 20 and totals["authorities_loaded"] == 1
    assert f"/councils/{SOUTH_YORKSHIRE}" in every_sitemap(site)


WEB = Path(__file__).resolve().parents[1] / "web"
TIMES = "We reply within 5 working days, and decide within 20 working days."


def test_if_youre_named_is_linked_from_about_and_corrections_and_built():
    """The page for people named on the site (decision 22), linked as the charity's glossary says: from the
    Corrections and About pages, and beside what names someone, not from the footer."""
    link = '<a href="/named">If you\u2019re named on this site</a>'
    for page in ("about.html", "corrections.html"):
        assert link in (WEB / page).read_text(), page
    assert '"/named"' not in (WEB / "partials" / "footer.html").read_text()
    assert '"corrections", "named"' in (WEB / "vite.config.ts").read_text()


def test_if_youre_named_uses_the_familys_words():
    page = (WEB / "named.html").read_text()
    assert "<h1>If you\u2019re named</h1>" in page and "<title>If you\u2019re named | Where Councils Stand</title>" in page
    for route in ("Errors", "Unfair descriptions", "Statements in your own words"):
        assert f"<h3>{route}</h3>" in page
    # decision 45: a private person's request is asked for as ?kind=remove, and the word "takedown" is not shown
    for kind in ("error", "unfair", "statement", "remove"):
        assert f"/corrections?kind={kind}" in page
    assert "takedown" not in page.lower()
    assert "Statement from [your name], [date]" in page and TIMES in page
    assert "In their own words. Not checked or endorsed by Where Councils Stand." in page
    assert not re.search(r"right to reply|rebuttal", page, re.I)


def test_the_corrections_page_gives_the_response_times_and_links_to_if_youre_named():
    page = (WEB / "corrections.html").read_text()
    assert TIMES in page and '<a href="/named">If you\u2019re named on this site</a>' in page


FIRST = ("Anything that may be unlawful or harmful is dealt with sooner, and requests to remove a private "
         "person\u2019s details come first.")


def test_the_pages_use_the_family_glossarys_words():
    """Decision 45 (1 December 2026): the words every Where They Stand site shares are the family glossary's (the
    charity's family/GLOSSARY.md, as revised that day)."""
    read = lambda name: (WEB / name).read_text(encoding="utf-8")  # noqa: E731
    header = read("partials/header.html")
    # the footer is the family kit's footer.html (kit 2.5.0) with the site's licence sentence in its place
    footer = read("partials/footer.html") + read("public/family/footer.html").replace(
        "<!-- wts:notices -->", read("partials/notices.html").strip())
    assert '<a class="wts-skip" href="#main">Skip to main content</a>' in header
    # the phase banner (the owner, 5 December 2026, decisions 56 and 57): the kit's tag beside the name, which a
    # screen reader hears as the whole banner, and the report form's introduction starts with its sentence
    assert "<!--#include family/phase-->" in header
    assert ('<span class="wts-visually-hidden">. This site is still being improved. Report a problem</span>'
            in read("public/family/phase.html"))   # no full stop after the link
    form = read("corrections.html")
    form = form[form.index('<section id="report"'):]
    assert re.search(r'<h2 id="report-head">Report a problem</h2>\s*<p>This site is still being improved\. ', form)
    assert "Independent. Not affiliated with any council, the Local Government Association, Civica or Northgate." in footer
    assert re.search(r"The code is under <a [^>]+>AGPL-3.0</a> and the briefings and data under <a [^>]+>CC BY 4.0</a>\.",
                     footer)
    # each page reached from the footer is named by its link's words (the glossary's "Page names", kit 2.8.0)
    for name, file in (("About", "about"), ("Methodology", "methodology"), ("Use it", "use-it"),
                       ("Corrections", "corrections"), ("Privacy", "privacy"), ("The small print", "small-print"),
                       ("Status", "status")):
        page = read(f"{file}.html")
        assert f"<title>{name} | Where Councils Stand</title>" in page and f"<h1>{name}</h1>" in page, name
        assert f'<link rel="canonical" href="https://wherecouncilsstand.com/{file}" />' in page, name
    corrections, named = read("corrections.html"), read("named.html")
    assert f"{TIMES} {FIRST}" in corrections and FIRST in named
    assert '<div id="report-form"></div>' in corrections and '<h2 id="log">Corrections log</h2>' in corrections
    small = read("small-print.html")
    assert TIMES in small[small.index('<h2 id="accessibility">'):]
    about = read("about.html")
    # About in the site's own words (decision 57): who makes it, the charity's status, and no shared headings
    assert ('<a href="https://wheretheystand.uk/about#rob-mitchell">Rob Mitchell</a> makes Where Councils Stand, and '
            "runs it for now, as a Where They Stand project. Where They Stand is applying to register as a charity in "
            "England and Wales; once it is registered, the charity will run the site.") in about
    assert about.index("<h1>About</h1>\n        <p class=\"wts-lede\">") >= 0
    assert not re.search(r"<h2[^>]*>(Running the site|In the family|More about the site|Who runs it)</h2>", about)
    for anchor in ("fair", "impartiality", "running", "independence", "contact", "pages"):   # old links still land
        assert f'id="{anchor}"' in about, anchor
    assert '<a href="/named">If you’re named on this site</a>' in about and 'href="https://wheretheystand.uk/"' in about
    # the hub's About sections for the charity and for how the sites are paid for (kit 2.8.2)
    assert '<a href="https://wheretheystand.uk/about#charity">the charity</a>' in about
    assert '<a href="https://wheretheystand.uk/about#money">how the sites are paid for</a>' in about
    assert ("Where Councils Stand is independent. It is not affiliated with or endorsed by any council, the Local "
            "Government Association, Civica or Northgate.") in about
    # The notice as the build makes it: since kit 2.9.0 (decision 61) "Data controller", "Your rights" and "Complaints"
    # are the family kit's blocks, which the page includes, so the page's own file no longer holds their words.
    privacy = built_notice("privacy.html")
    assert '<p class="wts-lede">This site uses no cookies, advertising or tracking, and needs no account.</p>' in privacy
    # (dated 6 December 2026 since decision 60: what was written in a closed report goes after six years; 8 December
    # 2026 since decision 70: the postcode box)
    assert "Last updated 8 December 2026." in privacy and "<h2>Data controller</h2>" in privacy
    assert "<h2>Your rights</h2>" in privacy and 'href="https://ico.org.uk/make-a-complaint/"' in privacy
    lost = read("404.html")
    assert '<p class="wts-lede">Apologies for absence were received from this page.</p>' in lost
    assert "We can’t find a page at this address" not in lost
    assert 'If a link on this site brought you here, <a href="/corrections#report">please tell us</a>.' in lost
    for name in ("about", "small-print", "corrections", "methodology", "named", "use-it", "privacy",
                 "privacy-measurement", "status", "404", "index"):
        assert not re.search(r"takedown|an AI model|a draft\b|new service", read(f"{name}.html")), name


def test_the_pages_follow_the_owners_decisions_of_2_december(site):
    """Decision 47: the owner's decisions of 2 December 2026, rows of the family glossary ("Home page title",
    "The press page", "Impartiality", "Liability, in the Terms", "The legal basis, on the privacy page"; the charity's
    family/GLOSSARY.md), in the built pages and in what the server sends."""
    read = lambda name: (WEB / name).read_text(encoding="utf-8")  # noqa: E731
    home_title = "Where Councils Stand: what councils have discussed and decided"
    assert f"<title>{home_title}</title>" in read("index.html")
    home = site.get("/").text
    assert f"<title>{home_title}</title>" in home and f'<meta property="og:title" content="{home_title}" />' in home
    # the press page is "Use it" since kit 2.8.0 (decision 57)
    use = read("use-it.html")
    assert "<title>Use it | Where Councils Stand</title>" in use and "<h1>Use it</h1>" in use
    assert '<a href="/use-it">Use it</a>' in read("about.html") and "Press and" not in use
    about = read("about.html")
    assert '<span id="fair"></span>\n        <h2 id="impartiality">Impartiality</h2>' in about   # old links still land
    assert "Fair to every party" not in about and 'href="/about#impartiality">Impartiality</a>' in read("partials/why.html")
    assert ("To the extent the law allows, Where They Stand is not liable for any loss arising from use of, or reliance "
            "on, the site or its briefings.") in read("small-print.html")
    # (the notices as the build makes them, with the kit's blocks in place: decision 61. "Your rights" is one of them,
    # and so is the measurement section, which holds one of the two sentences counted below.)
    for name in ("privacy.html", "privacy-measurement.html"):
        notice = built_notice(name)
        assert "<h2>Legal basis</h2>" in notice and "on the basis of legitimate interests" in notice, name
        assert notice.index("<h2>Legal basis</h2>") < notice.index("<h2>Your rights</h2>"), name
        assert "Last updated 8 December 2026" in notice, name     # as above: decision 60 changed both
    assert "its legal basis is your consent" not in built_notice("privacy.html")      # it measures nothing today
    assert built_notice("privacy-measurement.html").count("legal basis is your consent") == 2



def test_the_site_says_plainly_that_people_can_use_and_quote_it():
    """Decision 56 (the owner, 5 December 2026: "make it obvious that people can use and quote this, that's the point
    of the site"): the footer's licence sentence opens with the permission, the Use it page (the Press page until
    decision 57) says it straight after its heading, and where the site talks about reuse it leads with what people
    may do."""
    read = lambda name: (WEB / name).read_text(encoding="utf-8")  # noqa: E731
    notices = read("partials/notices.html").strip()
    assert notices.startswith("Quote it, share it, use it: just say where it came from. The code is under <a ")
    footer = read("public/family/footer.html").replace("<!-- wts:notices -->", notices)    # as the build puts it
    assert footer.index("Quote it, share it, use it: just say where it came from.") < footer.index("The code is under")
    press = read("use-it.html")
    use = ("Use it. Quote it, cite it, screenshot it and share it, in print, on air or online, commercial or not. "
           "That’s what it’s for. Just say where it came from: credit Where Councils Stand and link to the page.")
    assert f'<h1>Use it</h1>\n        <p class="wts-lede">{use}</p>' in press
    assert '<meta name="description" content="Use, quote and share Where Councils Stand, with credit:' in press
    assert "<p>Quote and cite anything on the site." in press
    terms = read("small-print.html")
    assert ('<p class="wts-lede">The short version: quote it, share it and use it freely, check the sources, and say '
            "where it came from.") in terms
    assert "<p>You may quote, copy, share and adapt the site’s own text" in terms
    assert "may be reused" not in terms + read("about.html")


def test_the_privacy_notices_after_the_owners_privacy_audit():
    """Decision 48: the privacy notices after the owner's privacy audit of 2 December 2026, the same in today's
    notice and the draft for when measurement is on: rights (restriction, and objection in its own paragraph),
    complaints to us first and then the Information Commission, transfers outside the UK and their safeguards, the
    hosting and email, the off-site backups, where the minutes come from, removing a missed name, and the legal
    basis for publishing.

    Since kit 2.9.0 (decision 61) the rights, the complaints, the transfers, who the controller is and the paragraph
    about Cloudflare are the family kit's blocks, worded once for every site and included by the page, so this reads
    each notice as the build makes it. Two things it pinned changed with that, by the owner's choices of 6 December
    2026: the paragraph about Cloudflare is the kit's (its security cookie is no longer "of its own"), and "Data
    controller" ends with one contact line, where decision 48 had none."""
    for name in ("privacy.html", "privacy-measurement.html"):
        notice = built_notice(name)
        headings = re.findall(r"<h2[^>]*>(.*?)</h2>", notice)
        assert headings[-4:] == ["Outside the UK", "Legal basis", "Your rights", "Complaints"], name
        assert headings[:2] == ["Data controller", "Visitors"], name
        for words in (
            "or ask us to restrict how it is used.",
            "<p>You also have the right to object to our using information about you on the basis of legitimate "
            "interests (see “Legal basis”). Tell us, and we will stop unless our reasons for carrying on outweigh "
            "your interests, rights and freedoms.</p>",
            "We acknowledge every complaint within 30 days, keep you told of progress and tell you the outcome.",
            '<a href="https://ico.org.uk/make-a-complaint/">Information Commission (the ICO)</a>',
            "Cloudflare and Anthropic are based in the United States",
            '<a href="https://www.cloudflare.com/cloudflare-customer-dpa/">data processing addendum</a>',
            '<a href="https://www.anthropic.com/legal/data-processing-addendum">data processing addendum</a>',
            '<a href="https://www.anthropic.com/legal/privacy">Anthropic’s privacy policy</a>',
            "Under Anthropic’s commercial terms, they aren’t used to train its models.",
            "kept by Backblaze in the EU (Amsterdam)", "kept off site by Backblaze, in Amsterdam, for up to two months",
            "rented from Hostkey, in a London data centre", "Requests aren’t logged.",
            "capped in size and overwritten as new entries come in",
            "passes through Cloudflare’s email routing to the charity’s email account at Google (Gmail)",
            "it may set a short-lived security cookie for that purpose only",
            "Modern.gov, CMIS and CoINS", "Open Council Data",
            "and from search when the search index is next rebuilt; backups that hold it are deleted within two months",
            "on the basis of legitimate interests: the public interest in seeing what councils and councillors do",
            "(UK GDPR Article 9(2)(e))", "(Data Protection Act 2018, Schedule 2, paragraph 26)",
        ):
            assert words in notice, (name, words)
        # each said once; nothing of what it replaces
        assert notice.count("ico.org.uk") == 1 and notice.count("Information Commission") == 1, name
        for old in ("Information Commissioner", "processed in the public interest", "in the public interest of",
                    "Data Privacy Framework, and Anthropic", "hosting provider", "security cookie of its own"):
            assert old not in notice, (name, old)
        # one contact line, the kit's, at the end of "Data controller", and no contact paragraph of the site's own
        assert notice.count("Contact:") == 1, name
        assert notice.index("<h2>Data controller</h2>") < notice.index("Contact:") < notice.index("<h2>Visitors</h2>")
        assert "Anthropic is certified" not in notice and "Anthropic is also certified" not in notice
    draft = built_notice("privacy-measurement.html")
    assert ("You can withdraw your consent to measurement at any time, as above; this does not affect measurement "
            "made before you withdrew it.") in draft
    assert "withdraw your consent" not in built_notice("privacy.html")

def test_the_privacy_notice_says_what_is_kept_in_the_sentences_the_owner_accepted():
    """The sentences of the shared package's decisions (wts-core docs/adr/0012 and 0008, accepted by the owner on
    13 November 2026), word for word, for what this site has turned on; and what the notice says is deleted is
    what the code deletes (tests/test_observe.py, tests/test_statements.py)."""
    from wts_core.observe import OWNER_ACCEPTED

    from councils.replies import RULES
    from councils.state import BACKUPS, BACKUPS_KEPT_DAYS

    notice = (WEB / "privacy.html").read_text()
    # the record of each briefing (ADR 0012)
    assert ("For each briefing the site also notes how long each step took, what it cost and what the automatic "
            "checks found, so that slow or poorly checked briefings can be found and fixed. These notes hold "
            "nothing that identifies you; they are kept for 13 months, and the question of a briefing that could "
            "not be written is removed from them after 90 days.") in notice
    assert (OWNER_ACCEPTED.months, OWNER_ACCEPTED.failed_question_days) == (13, 90)
    # the confirming address of a statement, and backups (ADR 0008, questions 3 and 4)
    kept = ("kept while the statement is waiting or shown, and deleted three months after it is withdrawn, "
            "declined or removed")
    assert kept in notice and kept.replace("the statement", "your statement") in (WEB / "named.html").read_text()
    assert RULES.email_kept_months == 3
    assert ("Backups of the site\u2019s database are kept for up to two months, so a deleted address can remain in a "
            "backup until then.") in notice
    assert BACKUPS.keep_offsite == BACKUPS_KEPT_DAYS == 60 and BACKUPS.keep <= 60       # one a night: two months
    # nothing the site has not turned on: it keeps no note of failed questions apart from the record, counts no
    # reader's reports or statements, and has no "useful or not" buttons
    for not_here in ("not useful", "failed questions", "per day for reports"):
        assert not_here not in notice
    assert "Requests aren\u2019t logged." in notice      # still true: the log of briefings holds nothing from a request


def test_a_saved_briefings_title_is_the_sites_never_the_readers_question(site):
    """A reader's question can say anything; as the page's title it would stand as the site's own headline in a
    browser tab, a search result and a link's preview (as on the sister sites, found by the audit of November 2026).
    The title is made by the site from the date; the question is shown in the page, as asked by a reader."""
    archive = site.app.state.councils.parts.archive
    question = "Why is Councillor Kitching a crook?"
    archive.save(question, {}, [{"type": "final", "answer": None}], id="abc1234")
    saved = archive.get("abc1234")
    r = site.get("/b/abc1234")
    assert r.status_code == 200 and "crook" not in r.text.lower()
    head = r.text.split("</head>")[0]
    title = f"Briefing from council minutes, {long_date(saved.created_at[:10])} | Where Councils Stand"
    assert f"<title>{title}</title>" in head and f'<meta property="og:title" content="{title}" />' in head
    assert '<link rel="canonical" href="https://wherecouncilsstand.com/b/abc1234" />' in head
    missing = site.get("/b/nothere")
    assert missing.status_code == 404 and '<meta name="robots" content="noindex" />' in missing.text


def test_template_shells_are_not_pages_of_their_own(site):
    """/vote, /index.html, /council.html and /404 were sent with 200 and no canonical link: the templates the app
    fills in, which search engines could list as pages. They are not found now; the real addresses still work."""
    for path in ("/vote", "/vote.html", "/index", "/index.html", "/council", "/council.html", "/councils.html", "/404",
                 "/404.html"):
        r = site.get(path, follow_redirects=False)
        assert r.status_code == 404, path
    assert site.get(f"/votes/{VOTE}").status_code == site.get(f"/councils/{BARNSLEY}").status_code == 200
    assert site.get("/").status_code == site.get("/councils").status_code == site.get("/about").status_code == 200
    r = site.get("/about.html?x=1", follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (301, "/about?x=1")


def test_an_address_with_a_slash_on_the_end_is_moved_for_good(site):
    for path, to in ((f"/councils/{BARNSLEY}/", f"/councils/{BARNSLEY}"), ("/about/?a=b", "/about?a=b"),
                     (f"/votes/{VOTE}/", f"/votes/{VOTE}")):
        r = site.get(path, follow_redirects=False)
        assert (r.status_code, r.headers["location"]) == (301, to)
    assert site.post("/api/report/", json={}, follow_redirects=False).status_code == 307    # a form, sent on as it was
    assert site.get("/").status_code == 200


def test_the_pages_that_moved_are_sent_to_their_new_addresses_for_good(site):
    """Kit 2.8.0 (decision 57): Press is "Use it", and the terms and the accessibility statement are sections of "The
    small print". Every old form of each address goes there in one step, its query kept; a fragment in the reader's
    link is kept by the browser, as the new address for Press names none."""
    for path, to in (("/press", "/use-it"), ("/press.html", "/use-it"), ("/press/", "/use-it"),
                     ("/press?utm_source=x", "/use-it?utm_source=x"),
                     ("/terms", "/small-print"), ("/terms.html", "/small-print"),
                     ("/terms/", "/small-print"), ("/terms?a=b", "/small-print?a=b"),
                     ("/accessibility", "/small-print#accessibility"),
                     ("/accessibility.html", "/small-print#accessibility"),
                     ("/accessibility/", "/small-print#accessibility")):
        r = site.get(path, follow_redirects=False)
        assert (r.status_code, r.headers["location"]) == (301, to), path
        assert site.head(path, follow_redirects=False).status_code == 301, path
    assert site.get("/use-it").status_code == 200 and site.get("/small-print").status_code == 200
    # a form posted to an old address is not turned into a GET
    assert site.post("/press", follow_redirects=False).status_code != 301


def test_the_data_page_says_what_the_addresses_give_and_developers_is_sent_there(site):
    """The owner, 6 December 2026 (the audit's question 8; decision 62): a short "Data and API" page at /data, linked
    from About and Use it but not the footer, in the sitemap; Where MPs Stand's address for it, /developers, sent
    here for good."""
    read = lambda name: (WEB / name).read_text(encoding="utf-8")  # noqa: E731
    page = read("data.html")
    assert "<title>Data and API | Where Councils Stand</title>" in page and "<h1>Data and API</h1>" in page
    assert '<link rel="canonical" href="https://wherecouncilsstand.com/data" />' in page
    for address in ("/api/meta", "/api/councils", "/api/councils/{code}", "/api/votes/{id}", "/api/status"):
        assert f"<code>{address}</code>" in page, address
    assert "curl https://wherecouncilsstand.com/api/councils" in page and '"gss": "E08000038"' in page
    assert 'href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>' in page
    assert "Open Government Licence" in page and '<h2 id="gentle">Please be gentle</h2>' in page
    assert "openapi" not in page and "'" not in re.sub(r"<[^>]+>|<code>.*?</code>", "", page, flags=re.S)
    assert '<a href="/data">Data and API</a>' in read("about.html")
    assert '<a href="/data">Data and API</a>' in read("use-it.html")
    assert 'href="/data"' not in read("partials/footer.html") + read("public/family/footer.html")
    assert '"data"' in read("vite.config.ts")
    for path, to in (("/developers", "/data"), ("/developers/", "/data"), ("/developers.html", "/data"),
                     ("/developers?x=1", "/data?x=1")):
        r = site.get(path, follow_redirects=False)
        assert (r.status_code, r.headers["location"]) == (301, to), path
    assert site.get("/data").status_code == 200


def test_every_page_says_hello_in_its_source_and_humans_txt_says_who_made_it():
    """The owner, 5 December 2026 (decision 57): a comment for anyone reading a page's source, in the site's own head
    (not the kit's), and /humans.txt."""
    head = (WEB / "partials" / "head.html").read_text(encoding="utf-8")
    assert ("<!-- Hello. You’re reading the source of Where Councils Stand. All of it is at "
            "https://github.com/rj-mitchell/wherecouncilsstand (AGPL-3.0). Made by Rob Mitchell: "
            "https://wheretheystand.uk/about#rob-mitchell. Found a bug, or want to help? admin@wheretheystand.uk -->"
            ) in head
    assert head.index("<!-- Hello.") < head.index("<!--#include family/head-->")
    for page in sorted(WEB.glob("*.html")):
        assert "<!--#include head-->" in page.read_text(encoding="utf-8"), page.name
    humans = (WEB / "public" / "humans.txt").read_text(encoding="utf-8")
    for line in ("/* TEAM */", "Maker: Rob Mitchell", "LinkedIn: https://www.linkedin.com/in/rj-mitchell",
                 "Contact: admin@wheretheystand.uk", "/* SITE */", "Part of Where They Stand: https://wheretheystand.uk",
                 "Typefaces: Source Serif 4 and Source Sans 3", "Records: ",
                 "Source code: https://github.com/rj-mitchell/wherecouncilsstand"):
        assert line in humans, line


def test_a_saved_briefing_is_never_listed_by_search_engines(site):
    archive = site.app.state.councils.parts.archive
    archive.save("What about bins?", {}, [{"type": "final", "answer": None}], id="bins123")
    r = site.get("/b/bins123")
    assert r.status_code == 200 and '<meta name="robots" content="noindex" />' in r.text


def test_the_site_names_its_publisher_as_the_family_does(site):
    """Kit 2.5.0: every page's head includes the kit's publisher.html, the charity as the site's publisher, and since
    kit 2.8.0 its founder as the site's creator. The home page adds no node of its own for the site: one #website
    node, the kit's (the charity's plan of 7 December 2026, Batch 4)."""
    head = (WEB / "partials" / "head.html").read_text(encoding="utf-8")
    assert "<!--#include family/head-->\n<!--#include family/publisher-->" in head
    kit = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',
                               (WEB / "public" / "family" / "publisher.html").read_text(encoding="utf-8")).group(1))
    org, person, website = kit["@graph"]
    maker = "https://wheretheystand.uk/about#rob-mitchell"
    assert org == {"@type": "Organization", "@id": "https://wheretheystand.uk/#org", "name": "Where They Stand",
                   "url": "https://wheretheystand.uk/", "founder": {"@id": maker}}
    assert person["@type"] == "Person" and person["@id"] == maker and person["name"] == "Rob Mitchell"
    assert website["@id"] == "https://wherecouncilsstand.com/#website" and website["publisher"] == {"@id": org["@id"]}
    assert website["creator"] == {"@id": maker}
    home = site.get("/").text
    assert home.count("/#website") == 0         # the kit's node is in the built page's head (partials/head.html)
    assert '"@type": "WebSite"' not in home and '"@type":"WebSite"' not in home
    # nor its own copies of the kit's link-preview tags (the site's name, locale and card size)
    assert not re.search(r"og:site_name|og:locale|twitter:card", site.get("/").text)


def test_the_audits_small_fixes_of_7_december(site):
    """The charity's plan of 7 December 2026, Batch 4 (decision 65): ids for links to a council page's sections and
    votes, the same in the app; captions on /councils' tables; /data, the methodology and the small print."""
    read = lambda name: (WEB / name).read_text(encoding="utf-8")  # noqa: E731
    app = site.get(f"/councils/{BARNSLEY}").text
    for section in ("members", "named-votes", "meetings"):
        assert f'<h2 id="{section}">' in app, section
        assert f'<h2 id="{section}">' in read("src/council.tsx"), section
    for section in ("control", "budget-votes", "votes-by-year"):
        assert f'<h2 id="{section}">' in read("src/council.tsx"), section
    assert f'<li id="vote-{BARNSLEY}-1-10-0">' in app
    assert 'id={voteAnchor(v.vote_id)}' in read("src/council.tsx")
    assert "return `vote-${id.replace(/[^A-Za-z0-9-]/g, \"-\")}`;" in read("src/components/VoteLinks.tsx")
    # each id once
    ids = re.findall(r' id="([^"]+)"', app)
    assert len(ids) == len(set(ids))
    # the four tables of /councils say what they hold, and the uncovered one's headers say they head columns
    councils = read("src/councils.tsx")
    assert councils.count('<caption className="wts-vh">') == 4
    assert "<th>" not in councils[councils.index("Not covered yet"):]
    # /data, the methodology, the small print
    assert "<code>party_from_lists</code>" in read("data.html") and "<code>gaps</code>" in read("data.html")
    assert "no more than five in eight of the votes for and against" in read("methodology.html")
    assert "section 30 of the Copyright, Designs and Patents Act 1988" in read("small-print.html")
