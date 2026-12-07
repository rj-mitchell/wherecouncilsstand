"""The Where They Stand family kit in web/public/family (README, "The Where They Stand family").

The kit is copied in by the charity's family/kit/sync.mjs and committed; the copies must not be edited. Its VERSION
file records a hash of every file it wrote, so this checks the copy against its own record without needing the
charity's repository. Whether the copy is the latest kit is checked by `sync.mjs --check` before merging.
"""

import hashlib
import re
from pathlib import Path

from fastapi.testclient import TestClient
from test_api import client  # noqa: F401 - the fixture
from test_pipeline import settings  # noqa: F401 - the fixture

from councils.api.app import create_app

FAMILY = Path(__file__).resolve().parents[1] / "web" / "public" / "family"


def test_the_kit_copy_matches_its_own_record():
    version = (FAMILY / "VERSION").read_text(encoding="utf-8")
    assert "site councils" in version and "base /family/" in version
    expected = re.search(r"^sha256 ([0-9a-f]{64})$", version, re.M).group(1)
    files = sorted(p.relative_to(FAMILY).as_posix() for p in FAMILY.rglob("*") if p.is_file() and p.name != "VERSION")
    h = hashlib.sha256()
    for path in files:
        h.update(path.encode())
        h.update(b"\0")
        h.update((FAMILY / path).read_bytes())
        h.update(b"\0")
    assert h.hexdigest() == expected, "web/public/family was edited, or a file is missing: sync the kit again"
    # and CI's kit job checks the copy is the version it names: the two are raised together
    synced = re.search(r"^kit (\S+)$", version, re.M).group(1)
    ci = (FAMILY.parents[2] / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert re.search(rf'workflows/kit\.yml@\S+\n    with:\n      version: "{re.escape(synced)}"\n      site: councils\n'
                     r"      path: web/public/family\n", ci), "raise the kit's version in ci.yml with the sync"


def test_the_kit_asks_for_nothing_from_another_site():
    """The front door's content security policy allows this site's own files only (default-src 'self')."""
    head = (FAMILY / "head.html").read_text(encoding="utf-8")
    for tag in re.findall(r"<link [^>]*>", head):
        assert re.search(r'href="/family/', tag), tag
    css = (FAMILY / "family.css").read_text(encoding="utf-8") + (FAMILY / "fonts.css").read_text(encoding="utf-8")
    # no address of another site to fetch (the print rules' a[href^="http"], since kit 2.11.0, only selects links)
    assert not re.search(r"url\(\s*[\"']?https?:|@import\s+[\"']?(?:url\()?\s*[\"']?https?:",
                         re.sub(r"/\*.*?\*/", "", css, flags=re.S))
    # and nothing that runs: the one script, publisher.html's since kit 2.5.0, is data for search engines; the kit's
    # print.js (kit 2.11.0) is a file of its own, loaded from this site (web/partials/head.html)
    scripts = re.findall(r"<script[^>]*>", "".join(p.read_text(encoding="utf-8") for p in FAMILY.glob("*.html")))
    assert scripts == ['<script type="application/ld+json">'], scripts


def test_the_kit_and_favicon_are_served(client, tmp_path):  # noqa: F811
    _, _, site, cfg = client
    dist = tmp_path / "dist"
    (dist / "family" / "fonts").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Where Councils Stand</title>")
    for name in ("favicon.ico", "family.css", "fonts/OFL.txt"):
        (dist / "family" / name).write_bytes((FAMILY / name).read_bytes())
    cfg.raw.setdefault("paths", {})["web_dist"] = str(dist)
    t = TestClient(create_app(cfg, state=site.db))
    icon = t.get("/favicon.ico")
    assert icon.status_code == 200 and icon.content == (FAMILY / "favicon.ico").read_bytes()
    assert t.get("/family/family.css").headers["content-type"].startswith("text/css")
    assert t.get("/family/fonts/OFL.txt").status_code == 200
    assert t.get("/family/nothing.css").status_code == 404


def test_the_kits_files_are_kept_as_long_as_they_safely_can_be(client, tmp_path):  # noqa: F811
    """PageSpeed Insights found the kit's style sheets and fonts sent with no time to keep them (December 2026)."""
    _, _, site, cfg = client
    dist = tmp_path / "dist"
    (dist / "family" / "fonts").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Where Councils Stand</title>")
    for name in ("VERSION", "family.css", "favicon.ico", "fonts/source-serif-4-normal-latin.woff2"):
        (dist / "family" / name).write_bytes((FAMILY / name).read_bytes())
    kit_hash = re.search(r"sha256 ([0-9a-f]{12})", (FAMILY / "VERSION").read_text(encoding="utf-8"))[1]
    cfg.raw.setdefault("paths", {})["web_dist"] = str(dist)
    t = TestClient(create_app(cfg, state=site.db))
    assert t.get(f"/family/family.css?v={kit_hash}").headers["cache-control"] == "public, max-age=31536000, immutable"
    assert t.get("/family/family.css").headers["cache-control"] == "no-cache"  # no hash: checked each time
    assert t.get("/family/family.css?v=000000000000").headers["cache-control"] == "no-cache"  # an old hash
    font = t.get("/family/fonts/source-serif-4-normal-latin.woff2")
    assert font.status_code == 200 and font.headers["cache-control"] == "public, max-age=604800"
    assert "cache-control" not in t.get("/family/favicon.ico").headers
    # and the pages ask for the style sheets with the hash the server keeps for a year
    built = (Path(__file__).resolve().parents[1] / "web" / "vite.config.ts").read_text(encoding="utf-8")
    assert "VERSION" in built and "?v=${kitHash}" in built


def test_council_pages_link_to_where_landlords_stand(client):  # noqa: F811
    """data_static/landlords_links.csv (scripts/landlords_links.py): the council as a landlord, and its area."""
    c, _, _, _ = client
    page = c.get("/api/councils/E08000038").json()  # Barnsley owns homes, and has an area page
    assert page["landlords"]["council"]["url"] == \
        "https://wherelandlordsstand.com/landlords/barnsley-metropolitan-borough-council/"
    assert page["landlords"]["area"]["url"] == "https://wherelandlordsstand.com/areas/barnsley/"
    assert page["landlords"]["area"]["landlords"] > 0
    assert c.get("/api/councils/W06000015").json()["landlords"] is None  # Where Landlords Stand covers England


def test_the_landlords_lookup_covers_only_councils_in_scope():
    import csv

    root = FAMILY.parents[2] / "data_static"
    with open(root / "councils.csv", encoding="utf-8") as fh:
        ours = {r["gss"] for r in csv.DictReader(fh)}
    with open(root / "landlords_links.csv", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert rows and all(r["gss"] in ours for r in rows)
    assert all(re.fullmatch(r"[a-z0-9-]+", r["area_slug"] + r["council_landlord_slug"] or "x") for r in rows)


def test_the_masthead_reads_name_then_endorsement():
    """As on the sister sites (docs/DESIGN.md, "The family binding"): the name, then the endorsement, which sits
    outside the home link, so the link is the name alone."""
    header = (FAMILY.parents[1] / "partials" / "header.html").read_text(encoding="utf-8")
    brand = re.search(r'<div class="masthead-brand wts-masthead__brand">(.*?)\n    </div>', header, re.S).group(1)
    name, endorse = (brand.index(s) for s in ('class="wordmark"', "family/endorsement"))
    assert name < endorse
    home = re.search(r'<a href="/" class="home-link wts-masthead__name">(.*?)</a>', brand, re.S).group(1)
    assert "endorsement" not in home and "Where Councils Stand" in home


def test_the_header_is_the_familys_with_the_four_links_the_owner_approved():
    """Decision 44 (1 December 2026): the header is the kit's (wts-masthead, wts-nav; kit 2.4.0), its menu is Ask,
    Topics, Councils, About, and Methodology, which left the menu, is in the footer. Since kit 2.8.0 (decision 57)
    the phase is the kit's tag after the site's name, not a strip under the header, and the footer's links are the
    family's in the family's order, then the maker's credit (the charity's family/GLOSSARY.md, "Header links",
    "Phase banner", "Footer links" and "The maker's credit")."""
    partials = FAMILY.parents[1] / "partials"
    header = (partials / "header.html").read_text(encoding="utf-8")
    assert '<header class="masthead wts-masthead">' in header and 'class="wts-wrap wts-masthead__inner"' in header
    assert "wts-phase\"" not in header and "phase-banner" not in header
    brand = re.search(r'<div class="masthead-brand wts-masthead__brand">(.*?)\n    </div>', header, re.S).group(1)
    assert brand.index('class="wordmark"') < brand.index("<!--#include family/phase-->") < brand.index(
        "<!--#include family/endorsement-->")
    assert (FAMILY / "phase.html").read_text(encoding="utf-8").strip().endswith(
        '<a class="wts-phase-tag" href="/corrections#report"><span class="wts-phase-tag__word">Beta</span><span '
        'class="wts-visually-hidden">. This site is still being improved. Report a problem</span></a>')
    nav = re.search(r'<nav class="site-nav wts-nav" aria-label="Main">(.*?)</nav>', header, re.S).group(1)
    assert re.findall(r'<a href="([^"]+)">([^<]+)</a>', nav) == [
        ("/", "Ask"), ("/topics", "Topics"), ("/councils", "Councils"), ("/about", "About")]
    # the footer's links are the kit's footer.html (kit 2.5.0; decision 46), included under the shelf
    footer = (partials / "footer.html").read_text(encoding="utf-8")
    assert re.search(r"<!--#include family/shelf-->\s*<!--#include family/footer-->", footer)
    links = re.search(r'<nav aria-label="About this site">(.*?)</nav>',
                      (FAMILY / "footer.html").read_text(encoding="utf-8"), re.S).group(1)
    assert re.findall(r'<a href="([^"]+)">([^<]+)</a>', links) == [
        ("/about", "About"), ("/methodology", "Methodology"), ("/use-it", "Use it"), ("/corrections", "Corrections"),
        ("/privacy", "Privacy"), ("/small-print", "The small print"), ("/status", "Status"),
        ("https://github.com/rj-mitchell/wherecouncilsstand", "Source code")]
    assert ('<p class="wts-foot__maker">Made by <a href="https://wheretheystand.uk/about#rob-mitchell">Rob Mitchell</a>'
            '</p>') in (FAMILY / "footer.html").read_text(encoding="utf-8")
    assert '<a href="/methodology">Methodology</a>' in links
    # the kit's stylesheet has the header's rules, and the site's own no longer lays the header out
    kit = (FAMILY / "family.css").read_text(encoding="utf-8")
    assert all(rule in kit for rule in (".wts-masthead__inner {", ".wts-nav {", ".wts-phase-tag"))
    css = (FAMILY.parents[1] / "src" / "styles.css").read_text(encoding="utf-8")
    # the band, the links and the focus ring take the cloth from the kit's class on <body> (kit 2.5.0; decision 46)
    assert not re.search(r"--wts-(band|focus|link|gutter|shelf-width):", css)
    # the build turns the sheet's light-dark() party colours into variables that only a color-scheme in the same
    # sheet switches on; the kit's own color-scheme doesn't reach them, and without it the party bar has no colours
    if "light-dark(" in css:
        assert re.search(r":root \{[^}]*color-scheme: light dark;", css)
    for page in sorted((FAMILY.parents[1]).glob("*.html")):
        assert '<body class="wts-base wts-headings wts-cloth--councils">' in page.read_text(encoding="utf-8"), page.name
    assert not re.search(r"^\.(masthead-inner|masthead-brand|home-link|wordmark|phase-banner|phase-tag)\b", css, re.M)


def test_every_page_loads_the_kits_print_script():
    """Kit 2.11.0 ("Printing"): a site that loads scripts loads print.js too, which opens every closed <details>
    for printing where the browser can't. From this site, so the content security policy needs nothing more."""
    head = (FAMILY.parents[1] / "partials" / "head.html").read_text(encoding="utf-8")
    assert '<script src="/family/print.js" defer></script>' in head
    assert (FAMILY / "print.js").exists()
