"""The privacy notices' shared blocks, which come from the Where They Stand family kit (kit 2.9.0; the charity's
privacy plan of December 2026, Part C, item 10; docs/DECISIONS.md, 61).

The kit words six blocks once for every site: "Data controller", the paragraph about Cloudflare, "Outside the UK",
"Your rights", "Complaints" and, for the notice used while measurement is on, the section on measuring visits. Its
sync writes them into ``web/privacy``, and ``web/privacy.html`` and ``web/privacy-measurement.html`` include them
when the pages are built. This checks that the folder is the kit's and untouched, that nothing in it is served,
and that each notice holds each block once, in its place, with the site's own sections around it as they were.
The build's own include step is run over the same pages in ``web/src/__tests__/privacy.test.ts``.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from notices import INCLUDE, NOTICES, PRIVACY, WEB, blocks, notice, text, words
from test_measure import TAG, a_dist, finished
from test_pipeline import settings  # noqa: F401 - the fixture

from councils.api.app import create_app
from councils.state import open_state

REPO = WEB.parent
FAMILY = WEB / "public" / "family"
# the kit's name for each block's file, in the order the notices have them
FILES = {"controller": "controller", "cloudflare": "cloudflare", "measurement": "measurement",
         "outsideUk": "outside-uk", "rights": "rights", "complaints": "complaints"}
# every heading of each notice, in order: the kit's and, between them, the site's own
HEADINGS = {
    "privacy.html": ["Data controller", "Visitors", "People named in council records", "Outside the UK",
                     "Legal basis", "Your rights", "Complaints"],
    "privacy-measurement.html": ["Data controller", "Visitors", "Measuring visits for Google’s advertising grant",
                                 "People named in council records", "Outside the UK", "Legal basis", "Your rights",
                                 "Complaints"],
}


def held(folder: Path) -> list[str]:
    """Every file of a folder the kit wrote but VERSION, as paths with "/", in order of their code points."""
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file() and p.name != "VERSION")


def main(page: str) -> str:
    return page[page.index("<main"):page.index("</main>")]


def test_the_privacy_folder_is_the_kits_and_untouched():
    version = (PRIVACY / "VERSION").read_text(encoding="utf-8")
    lines = version.splitlines()
    kit = re.search(r"^kit (\S+)$", (FAMILY / "VERSION").read_text(encoding="utf-8"), re.M).group(1)
    # the same kit as web/public/family, which CI's kit job pins (tests/test_family.py), and written for this site
    assert f"kit {kit}" in lines and "site councils" in lines
    assert held(PRIVACY) == [
        "cloudflare.html", "complaints.html", "controller.html", "measurement/cloudflare.html",
        "measurement/complaints.html", "measurement/controller.html", "measurement/measurement.html",
        "measurement/outside-uk.html", "measurement/rights.html", "outside-uk.html", "privacy.json", "rights.html"]
    h = hashlib.sha256()
    for path in held(PRIVACY):
        h.update(path.encode("utf-8"))
        h.update(b"\0")
        h.update((PRIVACY / path).read_bytes())
        h.update(b"\0")
    expected = re.search(r"^sha256 ([0-9a-f]{64})$", version, re.M).group(1)
    assert h.hexdigest() == expected, "web/privacy was edited, or a file is missing: sync the kit again with --privacy"
    # the two forms of each block say the same: the HTML the notices include is privacy.json's words
    for name, variant in NOTICES.items():
        folder = PRIVACY if variant == "plain" else PRIVACY / "measurement"
        for key, block in blocks(name).items():
            written = (folder / f"{FILES[key]}.html").read_text(encoding="utf-8")
            assert text(written) == " ".join([block.get("heading", ""), *map(words, block["paragraphs"])]).strip()
    assert sorted(blocks("privacy-measurement.html")) == sorted(FILES)
    assert sorted(blocks("privacy.html")) == sorted(set(FILES) - {"measurement"})


def test_nothing_in_the_privacy_folder_is_served(settings, tmp_path):  # noqa: F811
    """The measurement set is a draft until the charity is registered ("charity number NNNNNNN"), so the folder must
    be at no public address. It is beside the pages, not under web/public, which is all the build copies besides the
    pages it is told to build; the image the server runs holds only the build's output; and the server sends files
    from that output alone. scripts/measure-ci.sh checks the real build and the running site in CI."""
    assert "NNNNNNN" in (PRIVACY / "measurement" / "controller.html").read_text(encoding="utf-8")
    assert PRIVACY.parent == WEB and "public" not in PRIVACY.relative_to(REPO).parts
    # the build: the pages it builds are the ones it names, each a file in web/ itself, and none is in the folder
    config = (WEB / "vite.config.ts").read_text(encoding="utf-8")
    pages = re.findall(r'"([\w/.-]+)"', re.search(r"const pages = \[(.*?)\];", config, re.S).group(1))
    assert "privacy" in pages and "privacy-measurement" in pages and not any("/" in page for page in pages)
    assert "here(`./${p}.html`)" in config and "publicDir" not in config and "copy" not in config.lower()
    # the image: after the pages are built, only the build's output is taken into it
    image = (REPO / "Dockerfile").read_text(encoding="utf-8")
    server = image[image.index("FROM python:"):]
    assert [line for line in server.splitlines() if "web" in line] == ["COPY --from=web /web/dist ./web/dist"]
    # the server, off and measuring: with the pages built, no address under /privacy/ answers, whatever the ending
    for folder, ads in (("off", None), ("on", {"measurement": True, "tag": TAG})):
        dist = a_dist(tmp_path / folder, notice=finished())
        settings.raw.setdefault("paths", {})["web_dist"] = str(dist)
        settings.raw["ads"] = ads or {"measurement": False, "tag": ""}
        site = TestClient(create_app(settings, state=open_state(settings)))
        assert site.get("/privacy").status_code == 200
        for path in ["VERSION", *held(PRIVACY)]:
            for address in (f"/privacy/{path}", f"/privacy/{path.removesuffix('.html')}", f"/web/privacy/{path}",
                            f"/family/../privacy/{path}", f"/family/%2e%2e/%2e%2e/privacy/{path}"):
                answer = site.get(address, follow_redirects=False)
                assert answer.status_code == 404, (folder, address)
                assert "NNNNNNN" not in answer.text and "family kit" not in answer.text, (folder, address)
    # and CI asks the same of the real build and the running site
    ci = (REPO / "scripts" / "measure-ci.sh").read_text(encoding="utf-8")
    assert "[[ ! -e web/dist/privacy ]]" in ci and '"http://127.0.0.1:$PORT/privacy/$file"' in ci
    assert "bash scripts/measure-ci.sh" in (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")


@pytest.mark.parametrize("name", NOTICES)
def test_each_notice_takes_each_block_from_the_kit_once_and_in_its_place(name):
    source = (WEB / name).read_text(encoding="utf-8")
    kit = blocks(name)
    prefix = "privacy/" if NOTICES[name] == "plain" else "privacy/measurement/"
    # the page's own file names each block once, in the order the notice has always had them, from its own set
    # (privacy.json's blocks are in the kit's order, which has the measurement section last)
    placed = [key for key in FILES if key in kit]
    assert re.findall(r"<!--#include (privacy/[\w/-]+)-->", source) == [prefix + FILES[key] for key in placed]
    page = notice(name)
    assert "#include privacy" not in page and not INCLUDE.search(page)
    # the headings: the kit's and the site's own, each once, in the order they had; all <h2>, as they were
    assert re.findall(r"<h2[^>]*>(.*?)</h2>", page) == HEADINGS[name]
    assert not re.search(r"<h[3-6]\b", main(page)) and main(page).count("<h1>") == 1
    seen = text(main(page))
    for key, block in kit.items():
        if "heading" in block:
            opening = f' id="{block["id"]}"' if "id" in block else ""
            assert page.count(f"<h2{opening}>{block['heading']}</h2>") == 1, key
            assert block["heading"] in HEADINGS[name], key
        for paragraph in map(words, block["paragraphs"]):
            # the kit's words, whole and once; and no second paragraph that starts as it does (an old copy left in)
            assert seen.count(paragraph) == 1, (key, paragraph[:50])
            assert seen.count(" ".join(paragraph.split()[:4])) == 1, (key, paragraph[:50])
    # each block stands where its own copy stood: "Data controller" first, the paragraph about Cloudflare as one
    # item of "Visitors" between the site's own items on Anthropic and on the server, then the rest in order
    at = lambda words: seen.index(words)  # noqa: E731
    para = lambda key, n=0: words(kit[key]["paragraphs"][n])  # noqa: E731
    order = [at("Last updated 6 December 2026"), at("Data controller"), at(para("controller")), at("Visitors"),
             at("Anthropic’s privacy policy"), at(para("cloudflare")), at("The site runs on a virtual server rented"),
             at("People named in council records"), at(para("outsideUk")), at("Legal basis"), at(para("rights")),
             at(para("rights", 1)), at("Complaints"), at(para("complaints"))]
    assert order == sorted(order)
    item = re.search(r"<li>((?:(?!</li>).)*?Cloudflare carries visits.*?)</li>", page, re.S).group(1)
    assert text(item) == para("cloudflare") and item.count("<p>") == 1
    # nothing of the copies the blocks replaced (decision 61, "What changed for readers")
    for old in ("Cloudflare carries visits to the site.", "security cookie of its own", "(during an attack, say)"):
        assert old not in seen, old
    # the site's own sentences beside the kit's paragraph about Cloudflare are still said, once
    for own in ("Requests aren’t logged.", "Under Anthropic’s commercial terms, they aren’t used to train its models.",
                "passes through Cloudflare’s email routing to the charity’s email account at Google (Gmail)."):
        assert seen.count(own) == 1, own


def test_the_two_notices_differ_only_as_measurement_needs():
    today, measuring = (text(main(notice(name))) for name in NOTICES)
    kit = blocks("privacy-measurement.html")
    section = words(kit["measurement"]["paragraphs"][0])
    # the measurement section, with its id for "Measurement choices", is in the draft only, after the list under
    # "Visitors" and before the site's own section on the people named, where it has always been
    assert 'id="measurement"' not in notice("privacy.html") and "Google LLC" not in today
    assert measuring.index("to the charity’s email account at Google (Gmail).") < measuring.index(section) \
        < measuring.index("People named in council records The minutes come from the councils’ own websites")
    assert "finish reading a briefing (when the end of it comes into view)" in section
    assert "no list of the pages you read, and never your questions or anything else you type" in section
    # the draft says who the controller will be, and is still a draft: the kit's number and the page's own date
    assert measuring.count("NNNNNNN") == 1 and "NNNNNNN" not in today
    assert "Last updated 6 December 2026 (draft, for when measurement is turned on)." in measuring
    assert "Last updated 6 December 2026. Data controller" in today
    # the kit's sentence on where the Google tag's information goes, and on withdrawing consent, in the draft only
    for sentence in ("If you accept measurement, what the Google tag sends goes to Google LLC in the United States, "
                     "under the same certification.",
                     "You can withdraw your consent to measurement at any time, as above; this does not affect "
                     "measurement made before you withdrew it."):
        assert measuring.count(sentence) == 1 and sentence not in today


def test_only_the_notices_include_the_kits_privacy_blocks_and_the_build_places_them():
    for page in [*sorted(WEB.glob("*.html")), *sorted((WEB / "partials").glob("*.html"))]:
        if page.name not in NOTICES:
            assert "#include privacy" not in page.read_text(encoding="utf-8"), page.name
    # the build's include step finds a privacy block where tests/notices.py does, and nowhere under web/public
    step = (WEB / "includes.ts").read_text(encoding="utf-8")
    assert 'if (name.startsWith("privacy/")) return `${name}.html`;' in step
    assert r"/<!--#include ((?:family\/|privacy\/(?:measurement\/)?)?[\w-]+)-->/g" in step
    assert "throw new Error(`an include the build can't place:" in step
    config = (WEB / "vite.config.ts").read_text(encoding="utf-8")
    assert 'import { withIncludes } from "./includes.ts";' in config
    assert "withIncludes(html, (file) => readFileSync(here(`./${file}`), \"utf8\"))" in config
    # a list item that holds the kit's paragraph is spaced as the items beside it are
    assert re.search(r"\.prose li > p:only-child \{\s*margin-block-end: 0;",
                     (WEB / "src" / "styles.css").read_text(encoding="utf-8"))
