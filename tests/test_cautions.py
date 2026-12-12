"""Named votes shown behind a health warning (docs/DECISIONS.md, 81): the store, the owner's commands, and what the
API and the pages give.

On the made-up record of test_pipeline, with two named votes on one Barnsley item (test_statements' and one beside
it). The owner's commands are run as the owner runs them, on the same data folder as the site."""

import re
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from test_api import site_with
from test_pages import every_sitemap
from test_pipeline import BARNSLEY, GUILDFORD, settings  # noqa: F401 - the fixture
from test_statements import VOTE
from typer.testing import CliRunner

from councils import cautions, cli, store
from councils.api import plaintext
from councils.state import open_state

sys.path.insert(0, str(Path(__file__).parent / "golden"))
import shared  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OTHER = f"{BARNSLEY}:1:10:1"        # a second named vote on the same item
VOTE_PAGE, OTHER_PAGE, COUNCIL_PAGE = f"/votes/{VOTE}", f"/votes/{OTHER}", f"/councils/{BARNSLEY}"
INDEX = ('<!doctype html><html lang="en-GB"><head><title>Where Councils Stand</title></head><body><main id="main">'
         '<div id="app"></div>\n      <div id="latest-votes"></div></main></body></html>')


def two_votes(cfg) -> None:
    """Barnsley's named vote of test_statements, and a second on the same item, as a parse writes them."""
    rows = []
    for vote_id, outcome, sides in ((VOTE, "lost", (("1", "Kitching", "for"), ("2", "Houghton", "against"),
                                                    ("3", "Franklin", "against"))),
                                    (OTHER, "carried", (("1", "Kitching", "for"), ("2", "Houghton", "for"),
                                                        ("3", "Franklin", "against")))):
        rows += [{"vote_id": vote_id, "item_id": f"{BARNSLEY}:1:10", "meeting_id": f"{BARNSLEY}:1", "gss": BARNSLEY,
                  "date": date(2025, 2, 26), "year": 2025, "question": "motion", "outcome": outcome, "member_id": m,
                  "name": n, "vote": side, "excerpt": f"Upon being put to the vote the motion was {outcome}."}
                 for m, n, side in sides]
    store.parquet.write(cfg.parquet_dir, "votes", BARNSLEY, rows)


@pytest.fixture
def site(settings, tmp_path, monkeypatch):  # noqa: F811
    """The site with its pages (cut down to what the server fills in, and a home page with its place for the latest
    named votes), the two votes, and the owner's commands on the same data folder: the test client, the site's
    parts, its settings and a function that runs a command and gives its result."""
    pages = shared.web_pages(tmp_path / "dist")
    (pages / "index.html").write_text(INDEX)
    cfg = replace(settings, raw={**settings.raw, "paths": {**settings.raw["paths"], "web_dist": str(pages)}})
    two_votes(cfg)
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(cfg.data_dir))
    c, _, parts, cfg = site_with(cfg)

    def run(*words: str):
        return CliRunner().invoke(cli.app, list(words))

    return c, parts, cfg, run


# The store


def test_a_caution_is_kept_by_the_votes_id_with_a_note_that_is_never_shown(settings):  # noqa: F811
    db = open_state(settings)
    assert "cautions" in db.tables() and cautions.listing(db) == []
    assert cautions.add(db, [VOTE, OTHER], "report 12") == {VOTE: True, OTHER: True}
    assert cautions.add(db, [VOTE]) == {VOTE: False}                          # again: kept as it was
    assert cautions.cautioned(db) == {VOTE, OTHER}
    assert [(r["vote_id"], r["note"]) for r in cautions.listing(db)] == [(VOTE, "report 12"), (OTHER, "report 12")]
    assert cautions.add(db, [OTHER], "checked: one name split") == {OTHER: False}       # a new note replaces it
    assert dict((r["vote_id"], r["note"]) for r in cautions.listing(db))[OTHER] == "checked: one name split"
    # opened again, as by the next command or the site after a restart
    again = open_state(settings)
    assert cautions.cautioned(again) == {VOTE, OTHER}
    assert cautions.remove(again, [VOTE, f"{BARNSLEY}:9:9:9"]) == {VOTE: True, f"{BARNSLEY}:9:9:9": False}
    assert cautions.cautioned(open_state(settings)) == {OTHER}


@pytest.mark.parametrize("typed", [
    VOTE, f"/votes/{VOTE}", f"votes/{VOTE}/", f"https://wherecouncilsstand.com/votes/{VOTE}",
    f"wherecouncilsstand.com/votes/{VOTE}", f"/votes/{VOTE.lower()}", f"  /votes/{VOTE.replace(':', '%3A')} "])
def test_a_vote_is_given_by_its_address_or_its_id(typed):
    assert cautions.vote_id(typed) == VOTE


@pytest.mark.parametrize("typed", ["", "/votes/", f"/councils/{BARNSLEY}", "/b/abcdefghijk", "bins", BARNSLEY,
                                   f"/votes/{VOTE}/more"])
def test_anything_else_is_not_a_vote(typed):
    with pytest.raises(ValueError, match="is not a named vote"):
        cautions.vote_id(typed)


# The owner's commands


def test_the_commands_take_several_votes_at_once_in_any_form(site):
    c, parts, _, run = site
    r = run("caution", VOTE_PAGE, f"https://wherecouncilsstand.com{OTHER_PAGE}", VOTE, "--note", "report 12")
    assert r.exit_code == 0, r.output
    assert r.output.splitlines() == [f"cautioned: {VOTE_PAGE}", f"cautioned: {OTHER_PAGE}"]     # each once
    assert cautions.cautioned(parts.db) == {VOTE, OTHER}
    listed = run("cautions").output
    assert f"{VOTE_PAGE}  cautioned since" in listed and "    report 12" in listed
    assert listed.splitlines()[-1] == "2 named votes cautioned"
    assert "no such named vote" not in listed
    r = run("caution", OTHER)
    assert r.exit_code == 0 and r.output.strip() == f"already cautioned: {OTHER_PAGE}"

    r = run("uncaution", VOTE_PAGE, f"/votes/{BARNSLEY}:9:9:9")
    assert r.exit_code == 0
    assert r.output.splitlines() == [f"caution taken off: {VOTE_PAGE}", f"not cautioned: /votes/{BARNSLEY}:9:9:9"]
    assert run("uncaution", VOTE_PAGE).exit_code == 1                     # nothing to take off
    assert cautions.cautioned(parts.db) == {OTHER}
    assert run("cautions").output.splitlines()[-1] == "1 named vote cautioned"


def test_a_vote_with_no_page_now_is_cautioned_all_the_same_with_a_warning(site):
    _, parts, _, run = site
    gone = f"{BARNSLEY}:1:10:7"
    r = run("caution", f"/votes/{gone}", f"/votes/{GUILDFORD}:5:5:0")
    assert r.exit_code == 0, r.output
    assert f"warning: there is no named vote at /votes/{gone} now" in r.output
    assert f"warning: there is no named vote at /votes/{GUILDFORD}:5:5:0 now" in r.output
    assert cautions.cautioned(parts.db) == {gone, f"{GUILDFORD}:5:5:0"}
    assert f"/votes/{gone}  cautioned since" in run("cautions").output
    assert "(no such named vote now)" in run("cautions").output


def test_one_address_that_is_not_a_vote_changes_nothing(site):
    _, parts, _, run = site
    r = run("caution", VOTE_PAGE, COUNCIL_PAGE)
    assert r.exit_code == 1 and "is not a named vote" in r.output and "Nothing was changed" in r.output
    assert cautions.cautioned(parts.db) == frozenset()
    assert run("caution").exit_code != 0                                 # a vote is required
    assert "councils caution /votes/<id>" in cli.__doc__ and "councils cautions" in cli.__doc__


# What the API and the pages give


def test_a_cautioned_vote_is_still_served_with_the_flag_and_lists_mark_it(site):
    c, _, _, run = site
    before = {p: c.get(p) for p in (f"/api{VOTE_PAGE}", f"/api{OTHER_PAGE}", f"/api{COUNCIL_PAGE}", VOTE_PAGE,
                                    OTHER_PAGE, COUNCIL_PAGE, "/")}
    assert "caution" not in before[f"/api{VOTE_PAGE}"].json()
    assert cautions.MARK not in before[COUNCIL_PAGE].text and cautions.WARNING not in before[VOTE_PAGE].text
    sitemap = every_sitemap(c)

    assert run("caution", VOTE_PAGE).exit_code == 0
    # its own data: everything as before, with the flag
    v = c.get(f"/api{VOTE_PAGE}")
    assert v.status_code == 200 and v.json() == {**before[f"/api{VOTE_PAGE}"].json(), "caution": True}
    assert len(v.json()["members"]) == 3 and any("Houghton" in m["name"] for m in v.json()["members"])
    # the vote beside it on the item links to it, marked
    other = c.get(f"/api{OTHER_PAGE}").json()
    assert "caution" not in other and [s.get("caution") for s in other["siblings"]] == [True]
    # its council's list of votes
    listed = {x["vote_id"]: x for x in c.get(f"/api{COUNCIL_PAGE}").json()["votes"]}
    assert listed[VOTE]["caution"] is True and "caution" not in listed[OTHER]

    # its page as the server sends it: the warning, the link to the minutes, and the names behind a summary
    page = c.get(VOTE_PAGE)
    assert page.status_code == 200 and 'content="noindex' not in page.text
    panel = re.search(r'<div class="wts-note wts-note--warn caution">.*?</div>', page.text, re.S).group(0)
    assert f'<p class="wts-note__title">{cautions.TITLE}</p>' in panel and f"<p>{cautions.WARNING}</p>" in panel
    assert "The item in the council’s own minutes" in panel
    record = re.search(r'<details class="caution-record"><summary>Show the vote</summary>(.*?)</details>', page.text,
                       re.S)
    assert record and "Houghton" in record.group(1) and "Against (2)" in record.group(1)
    assert page.text.index(panel) < page.text.index(record.group(0))
    assert "Houghton" not in page.text.replace(record.group(0), "").split("<h2>From the minutes</h2>")[0]
    assert '<meta name="description" content="This vote may be misread from the minutes.' in page.text
    # in lists: its council's page, the vote beside it, and the home page's latest votes
    mark = f'<span class="caution-mark">{cautions.MARK}</span>'
    assert c.get(COUNCIL_PAGE).text.count(mark) >= 1
    assert mark in c.get(OTHER_PAGE).text and cautions.WARNING not in c.get(OTHER_PAGE).text
    home = c.get("/").text
    assert re.search(rf'<a href="/votes/{re.escape(VOTE)}">[^<]*</a> {re.escape(mark)}', home)
    # still offered to search engines: it is shown, not hidden
    assert VOTE in every_sitemap(c) and every_sitemap(c) == sitemap

    # taken off: everything as it was, at once
    assert run("uncaution", VOTE).exit_code == 0
    for p, was in before.items():
        now = c.get(p)
        assert (now.status_code, now.text) == (was.status_code, was.text), p


def test_a_caution_outlives_a_parse_and_holds_for_a_vote_that_comes_back(site):
    c, parts, cfg, run = site
    assert run("caution", VOTE_PAGE, OTHER_PAGE).exit_code == 0
    # a parse that reads the item again without the second vote: it has no page, and its caution is kept
    store.parquet.write(cfg.parquet_dir, "votes", BARNSLEY,
                        [r for r in store.parquet.read(cfg.parquet_dir, "votes", BARNSLEY) if r["vote_id"] == VOTE])
    assert c.get(f"/api{OTHER_PAGE}").status_code == 404
    assert c.get(f"/api{VOTE_PAGE}").json()["caution"] is True
    assert "(no such named vote now)" in run("cautions").output
    # the next parse reads it again: it comes back behind its warning
    two_votes(cfg)
    assert c.get(f"/api{OTHER_PAGE}").json()["caution"] is True
    assert cautions.cautioned(parts.db) == {VOTE, OTHER}


def test_a_cautioned_vote_is_still_a_source_of_briefings(site):
    c, _, _, run = site
    question = {"question": "What have councils decided about bin collections?"}
    before = c.post("/api/search", json=question).json()["sources"]
    assert any(s["votes"] for s in before)
    assert run("caution", VOTE_PAGE, OTHER_PAGE).exit_code == 0
    assert c.post("/api/search", json=question).json()["sources"] == before


def test_a_hidden_vote_stays_hidden_whether_or_not_it_is_cautioned(site):
    c, _, _, run = site
    assert run("caution", VOTE_PAGE).exit_code == 0
    assert run("hide", VOTE_PAGE, "--note", "We are checking this vote against the minutes.").exit_code == 0
    assert c.get(f"/api{VOTE_PAGE}").status_code == 403 and c.get(VOTE_PAGE).status_code == 403
    assert VOTE not in {x["vote_id"] for x in c.get(f"/api{COUNCIL_PAGE}").json()["votes"]}


def test_the_live_strip_never_shows_a_cautioned_vote():
    close = {"vote_id": "E1:1:1:0", "heading": "Library closures", "title": "x", "item": "Library closures",
             "label": None, "question": "motion", "outcome": "carried", "counts": {"for": 21, "against": 20,
                                                                                   "abstain": 0}, "partial": False}
    plain = {**close, "vote_id": "E1:1:2:0", "counts": {"for": 40, "against": 2, "abstain": 0}}
    assert plaintext.live_vote([close, plain])["vote_id"] == "E1:1:1:0"
    assert plaintext.live_vote([{**close, "caution": True}, plain])["vote_id"] == "E1:1:2:0"
    assert plaintext.live_vote([{**close, "caution": True}]) is None


def test_the_app_says_the_same_words_as_the_server():
    words = (ROOT / "web" / "src" / "format.ts").read_text(encoding="utf-8")
    said = re.sub(r'"\s*\+\s*"', "", words)                      # the strings the app joins
    for constant, text in (("CAUTION_TITLE", cautions.TITLE), ("CAUTION_WARNING", cautions.WARNING),
                           ("CAUTION_SHOW", cautions.SHOW), ("CAUTION_MARK", cautions.MARK)):
        assert f'export const {constant} =' in said and f'"{text}"' in said, constant
