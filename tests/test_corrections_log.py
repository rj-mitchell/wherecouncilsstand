"""Withdrawn briefings left off the public corrections log (config/corrections.toml; docs/DECISIONS.md, 51).

The owner asked on 4 December 2026 for the pre-launch test entry to come off the log: the briefing withdrawn on 18
November 2026 with the note "Written as a test during a pre-launch check; not a reader's question.". The log never
publishes a briefing's id, so the list names it by that day and that note. It is left off everywhere the log is shown
(the corrections page and /api/corrections), and is still withdrawn: its address says so, with the reason.
"""

import sys
from dataclasses import replace
from pathlib import Path

import pytest
from test_api import site_with
from test_pipeline import settings  # noqa: F401 - the fixture
from wts_core.state import StateDB
from wts_core.testing import FixedClock
from wts_core.usage import BriefingListing

from councils.replies import LeftOff, corrections, left_off_the_log
from councils.state import open_archive

sys.path.insert(0, str(Path(__file__).parent / "golden"))
import shared  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEST_NOTE = "Written as a test during a pre-launch check; not a reader's question."


@pytest.fixture
def site(settings, tmp_path):  # noqa: F811
    """The site with the real corrections page, its test client and its working parts. The corrections the site made
    in its own code (``[[published]]``) are left out (tests/conftest.py): they are tested on their own below."""
    pages = shared.web_pages(tmp_path / "dist")
    (pages / "corrections.html").write_text((ROOT / "web" / "corrections.html").read_text())
    cfg = replace(settings, raw={**settings.raw, "paths": {**settings.raw["paths"], "web_dist": str(pages)}})
    c, _, parts, cfg = site_with(cfg)
    return c, parts, cfg


def withdrawn(cfg, bid: str, note: str, on: str = "2026-11-18T10:15:00+00:00") -> None:
    """A briefing kept under ``bid`` and withdrawn with ``note`` at ``on``, in the site's own database."""
    archive = open_archive(StateDB(cfg.state_db), FixedClock(on))
    assert archive.save("What have councils decided about bin collections?", {}, [], id=bid).id == bid
    assert archive.withdraw(bid, note)


def test_the_list_names_the_pre_launch_test_by_its_day_and_note_with_its_reason():
    listed = left_off_the_log()
    assert [(e.briefing_id, e.withdrawn_on, e.withdrawn_note) for e in listed] == [(None, "2026-11-18", TEST_NOTE)]
    assert all(e.why for e in listed)


def test_the_pre_launch_test_is_off_the_log_and_the_page_but_still_withdrawn(site):
    c, _, cfg = site
    withdrawn(cfg, "preLaunchT1", TEST_NOTE)
    # withdrawn on another day, or with another note: on the log as before
    withdrawn(cfg, "laterOne001", TEST_NOTE, on="2026-11-19T09:00:00+00:00")
    withdrawn(cfg, "sameDay0001", "It named the wrong council.", on="2026-11-18T16:00:00+00:00")

    assert c.get("/api/corrections").json()["corrections"] == [
        {"date": "2026-11-19", "heading": "Briefing withdrawn", "note": TEST_NOTE.replace("'", "’")},
        {"date": "2026-11-18", "heading": "Briefing withdrawn", "note": "It named the wrong council."}]
    page = c.get("/corrections").text
    listed = page[page.index('<ol class="corrections-log">'):]
    listed = listed[:listed.index("</ol>")]
    assert listed.count("<li>") == 2 and 'datetime="2026-11-18"' in listed and "wrong council" in listed

    # its own address still says it was withdrawn, and why
    assert c.get("/b/preLaunchT1").status_code == 410
    gone = c.get("/api/briefings/preLaunchT1")
    assert gone.status_code == 410 and gone.json()["detail"] == f"This briefing has been withdrawn: {TEST_NOTE}"


def test_with_only_the_pre_launch_test_withdrawn_the_log_says_none_so_far(site):
    c, _, cfg = site
    withdrawn(cfg, "preLaunchT1", TEST_NOTE)
    assert c.get("/api/corrections").json() == {"corrections": []}
    assert "Nothing yet. When we put something right, it’s listed here with the date." in c.get("/corrections").text


def test_with_nothing_left_off_every_withdrawn_briefing_is_on_the_log(site):
    _, parts, cfg = site
    withdrawn(cfg, "preLaunchT1", TEST_NOTE)
    archive = open_archive(StateDB(cfg.state_db))
    assert [e["date"] for e in corrections(parts.replies, archive, left_off=())] == ["2026-11-18"]
    assert corrections(parts.replies, archive) == []


def listing(bid: str = "preLaunchT1", at: str | None = "2026-11-18T10:15:00+00:00", note: str | None = TEST_NOTE):
    return BriefingListing(bid, "2026-11-18T10:00:00+00:00", "A question.", at, note)


def test_an_entry_matches_only_on_every_key_it_gives():
    by_day_and_note = LeftOff(why="A test.", withdrawn_on="2026-11-18", withdrawn_note=TEST_NOTE)
    assert by_day_and_note.matches(listing()) and by_day_and_note.matches(listing("another0001"))
    assert by_day_and_note.matches(listing(note=TEST_NOTE.replace("'", "’") + " "))  # as typed or as shown
    assert not by_day_and_note.matches(listing(at="2026-11-19T10:15:00+00:00"))
    assert not by_day_and_note.matches(listing(note="It named the wrong council."))
    assert not by_day_and_note.matches(listing(at=None))  # a briefing that is not withdrawn is never on the log
    by_id = LeftOff(why="A test.", briefing_id="preLaunchT1")
    assert by_id.matches(listing()) and not by_id.matches(listing("another0001"))


@pytest.mark.parametrize(("entry", "refused"), [
    ('why = "A test."', "by its id, or by both"),
    ('why = "A test."\nwithdrawn_on = 2026-11-18', "by its id, or by both"),
    (f'why = "A test."\nwithdrawn_note = "{TEST_NOTE}"', "by its id, or by both"),
    ('withdrawn_on = 2026-11-18\nwithdrawn_note = "x"', "say why"),
    ('briefing_id = "preLaunchT1"\nwhy = "A test."\nnote = "x"', "unknown keys"),
    ('why = "A test."\nwithdrawn_on = "18 November"\nwithdrawn_note = "x"', "is a day"),
])
def test_an_entry_that_could_match_more_than_it_means_is_refused(tmp_path, entry, refused):
    path = tmp_path / "corrections.toml"
    path.write_text(f"[[left_off]]\n{entry}\n", encoding="utf-8")
    with pytest.raises(ValueError, match=refused):
        left_off_the_log(path)


def test_without_the_file_nothing_is_left_off(tmp_path):
    assert left_off_the_log(tmp_path / "none.toml") == ()


# Corrections the site made in its own code (config/corrections.toml, [[published]]; docs/DECISIONS.md, 63)

def test_the_corrections_of_7_to_13_december_2026_are_on_the_log_among_the_rest(settings, tmp_path, published):  # noqa: F811
    listed = published.published_corrections()
    assert [e.date for e in listed] == ["2026-12-07", "2026-12-07", "2026-12-08", "2026-12-08", "2026-12-09",
                                        "2026-12-09", "2026-12-12", "2026-12-13"]
    assert "couldn’t read" in listed[0].note and "minutes not published yet" in listed[1].note
    # the named votes read again after the parser's fixes (the research plan of 8 December 2026, K6; decision 68)
    assert "councillors on the wrong side" in listed[2].note and "status page" in listed[2].note
    # and the second set of fixes (K7; decision 73): which of a motion and an amendment, titles, casting votes
    assert "“amendment carried”" in listed[3].note and "casting vote" in listed[3].note
    # and the third (K8; decision 75): sides read wrongly, elections, names lost
    assert "Elections between two nominees" in listed[4].note and "status page" in listed[4].note
    # and the votes the third round left out (K9; decision 76): tables, and a surname taken for a title
    assert "counted twice" in listed[5].note and "Steve Alderman" in listed[5].note
    # and the fifth (K10; decision 79): names wrapped over lines, tables' own totals, square brackets
    assert "hidden on 11 December" in listed[6].note and "Michael Williams" in listed[6].note
    # and the seventh (K12; decision 82): Barnet's marks half a column out from their headings
    assert "half a column out" in listed[7].note and "22 for and 37 against" in listed[7].note
    pages = shared.web_pages(tmp_path / "dist")
    (pages / "corrections.html").write_text((ROOT / "web" / "corrections.html").read_text())
    cfg = replace(settings, raw={**settings.raw, "paths": {**settings.raw["paths"], "web_dist": str(pages)}})
    c, _, _, cfg = site_with(cfg)
    withdrawn(cfg, "sameDay0001", "It named the wrong council.", on="2026-11-18T16:00:00+00:00")
    log = c.get("/api/corrections").json()["corrections"]
    assert [(e["date"], e["heading"]) for e in log] == [("2026-12-13", "Correction"), ("2026-12-12", "Correction"),
        ("2026-12-09", "Correction"), ("2026-12-09", "Correction"),
        ("2026-12-08", "Correction"),
        ("2026-12-08", "Correction"),
        ("2026-12-07", "Correction"), ("2026-12-07", "Correction"), ("2026-11-18", "Briefing withdrawn")]
    assert "couldn’t read" in c.get("/corrections").text


@pytest.mark.parametrize("entry", ['date = 2026-12-07', 'note = "No day."', 'date = 2026-12-07\nnote = "x"\nby = "me"'])
def test_a_published_correction_needs_its_day_and_note_and_nothing_else(tmp_path, entry, published):
    path = tmp_path / "corrections.toml"
    path.write_text(f"[[published]]\n{entry}\n")
    with pytest.raises(ValueError):
        published.published_corrections(path)
