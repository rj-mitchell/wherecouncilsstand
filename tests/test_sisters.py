"""Where the record meets the sister sites' (decision 31) and the home page's latest named votes (decision 32).

The MPs whose seats overlap a council: the static file built from the ONS lookup (scripts/mp_links.py), Where MPs
Stand's list of MPs as this site keeps it, and the nightly update's refresh of that list, which keeps the last good
copy when the other site can't be had. No network: Where MPs Stand is stood in for."""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

import pytest
from test_pages import VOTE, site  # noqa: F401 - the fixture
from test_pipeline import BARNSLEY, GUILDFORD, settings  # noqa: F401 - the fixture
from typer.testing import CliRunner

from councils import cli, sisters, store
from councils.api.data import Data
from councils.registry import councils

ROOT = Path(__file__).resolve().parents[1]
SHELF = ROOT / "web" / "public" / "family" / "shelf.html"


def people(n: int = 650, *, seat: str = "Seat {i}", house: str = "commons") -> dict:
    """Where MPs Stand's /api/people, made up: ``n`` sitting MPs, and a peer, who is never an MP."""
    rows = [{"number": 1000 + i, "name": f"Member {i}", "slug": f"member-{i}", "house": house,
             "constituency": seat.format(i=i), "party": "Independent", "current": True} for i in range(n)]
    rows.append({"number": 9, "name": "Lord Nine", "slug": "lord-nine", "house": "lords", "constituency": None,
                 "party": "Crossbench", "current": True})
    return {"people": rows}


# The static file

def test_every_council_and_authority_has_the_seats_that_overlap_it():
    with open(sisters.CONSTITUENCIES, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert list(rows[0]) == ["gss", "pcon_code", "pcon_name", "wards"]
    assert all(re.fullmatch(r"(?:E14|W07|S14|N05)\d{6}", r["pcon_code"]) and r["pcon_name"] and int(r["wards"]) > 0
               for r in rows)
    assert len({r["pcon_code"] for r in rows}) == 650                       # the House of Commons, 2024 boundaries
    assert len({(r["gss"], r["pcon_code"]) for r in rows}) == len(rows)    # each pair once
    every = councils()
    assert {r["gss"] for r in rows} == set(every)                          # every council and authority, no other
    seats = {gss: {r["pcon_name"] for r in rows if r["gss"] == gss} for gss in ("E08000038", "E12000007",
                                                                                 "E10000016", "E47000002")}
    assert seats["E08000038"] == {"Barnsley North", "Barnsley South", "Penistone and Stocksbridge"}  # 2019 code
    assert len(seats["E12000007"]) == 75                                  # the GLA: London's 75 seats
    assert seats["E08000038"] <= seats["E47000002"]                       # South Yorkshire: its councils' seats
    assert "Canterbury" in seats["E10000016"]                             # a county: its districts' seats


def test_the_kept_list_of_mps_has_an_mp_for_every_seat():
    listing = json.loads(sisters.MPS_SEED.read_text(encoding="utf-8"))
    assert listing["source"] == "https://wherempsstand.com/api/people" and date.fromisoformat(listing["fetched"])
    assert len(listing["mps"]) >= sisters.MIN_MPS
    assert all(set(m) == {"number", "name", "slug", "constituency", "party"} for m in listing["mps"])
    assert sisters.unmatched(listing) == []


def test_seats_are_matched_by_name_without_accents_case_or_punctuation():
    assert sisters.seat_key("Ynys Môn") == sisters.seat_key("ynys mon") == "ynys mon"
    assert sisters.seat_key("Brighton Kemptown & Peacehaven") == "brighton kemptown and peacehaven"
    assert sisters.seat_key("Weston-super-Mare") == sisters.seat_key("Weston super Mare")


def test_the_spine_is_the_family_kits_own():
    spine = sisters.spine("mps")
    assert spine.startswith('<svg class="wts-spine wts-cloth--mps"') and spine in SHELF.read_text(encoding="utf-8")


# A council's page

def test_a_councils_page_lists_the_mps_whose_seats_overlap_it(site, settings):  # noqa: F811
    listing = sisters.mps_listing({"people": [
        {"number": 1, "name": "Ann North", "slug": "ann-north", "house": "commons", "constituency": "Barnsley North",
         "party": "Labour", "current": True},
        {"number": 2, "name": "Ben South", "slug": "ben-south", "house": "commons", "constituency": "Barnsley South",
         "party": "Reform UK", "current": True},
        *people(500)["people"]]}, fetched="2026-11-21")
    sisters.mps_path(settings).write_text(json.dumps(listing), encoding="utf-8")    # the update's copy

    page = site.get(f"/api/councils/{BARNSLEY}").json()["mps"]
    assert page["site"] == "Where MPs Stand" and page["fetched"] == "2026-11-21"
    assert [s["name"] for s in page["seats"]] == ["Barnsley North", "Barnsley South", "Penistone and Stocksbridge"]
    assert page["seats"][0]["mp"] == {"name": "Ann North", "party": "Labour",
                                      "url": "https://wherempsstand.com/people/1/ann-north"}
    assert page["seats"][2]["mp"] is None                       # no MP on the list: named, never linked

    html = site.get(f"/councils/{BARNSLEY}").text
    app = html[html.index('<div id="app">'):html.index("</main>")]
    section = re.search(r'<section class="seats".*?</section>', app, re.S).group(0)
    assert '<h2 id="mps-heading">MPs whose seats overlap this council</h2>' in section
    assert '<p class="sister-name">On Where MPs Stand</p>' in section
    assert f'<span class="spine" aria-hidden="true">{sisters.spine("mps")}</span>' in section
    assert ('<li><a href="https://wherempsstand.com/people/1/ann-north">Ann North</a>, Labour, MP for Barnsley '
            "North</li>") in section
    assert "<li>Penistone and Stocksbridge: no MP listed on Where MPs Stand</li>" in section
    assert section.count("<a ") == 2
    # the seats come before the named votes, and the description and structured data say nothing of them
    assert app.index("MPs whose seats overlap") < app.index('<h2 id="named-votes">Named votes')
    assert "Ann North" not in html[:html.index("<body")]


def test_an_authoritys_page_lists_the_mps_whose_seats_overlap_its_area(site):  # noqa: F811
    html = site.get("/councils/E12000007").text
    assert "MPs whose seats overlap this authority" in html and "75 Westminster constituencies" in html


# The nightly update's refresh

def test_the_update_refreshes_the_list_and_keeps_the_last_good_copy_if_it_cannot(settings, monkeypatch):  # noqa: F811
    path = sisters.mps_path(settings)
    assert not path.exists()
    assert sisters.refresh_mps(settings, fetch=lambda url: people(seat="{i} Town")) == {
        "mps": 650, "unmatched": sorted(sisters.all_seats().values())}       # made-up seats match none
    good = path.read_text(encoding="utf-8")
    assert json.loads(good)["mps"][0]["name"] == "Member 0" and "Lord Nine" not in good

    def down(url):
        raise OSError("Connection refused")

    for fetch in (down, lambda url: {"error": "maintenance"}, lambda url: people(100), lambda url: b"<html>"):
        before = path.stat().st_mtime_ns
        out = sisters.refresh_mps(settings, fetch=fetch)
        assert set(out) == {"error", "kept"} and out["kept"] == json.loads(good)["fetched"], out
        assert path.read_text(encoding="utf-8") == good and path.stat().st_mtime_ns == before
    # fewer than half the last copy is refused too, even when there are enough to be a list of MPs
    monkeypatch.setattr(sisters, "MIN_MPS", 100)
    assert "against 650 in the last copy" in sisters.refresh_mps(settings, fetch=lambda url: people(300))["error"]
    assert path.read_text(encoding="utf-8") == good
    # with no copy of its own yet, the one kept with the code is the last good copy
    path.unlink()
    out = sisters.refresh_mps(settings, fetch=down)
    assert out == {"error": "Connection refused", "kept": json.loads(sisters.MPS_SEED.read_text())["fetched"]}
    assert not path.exists()
    assert sisters.listed_mps(settings)["by_seat"]["barnsley north"]["constituency"] == "Barnsley North"


def test_the_nightly_update_records_the_refresh_in_its_summary(settings, monkeypatch):  # noqa: F811
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(settings.data_dir))
    monkeypatch.setattr("councils.load.update", lambda s, chosen, workers: iter([{"gss": BARNSLEY}]))
    monkeypatch.setattr("councils.index.build.update_index", lambda s, changed, embedder, max_seconds: {})
    monkeypatch.setattr("councils.index.lance.get_embedder", lambda s: None)
    monkeypatch.setattr(sisters, "_get", lambda url: (_ for _ in ()).throw(OSError("Network is unreachable")))
    monkeypatch.setattr("councils.reference.lists._get", sisters._get)      # the yearly lists: no network either
    CliRunner().invoke(cli.app, ["update", BARNSLEY])
    summary = json.loads((settings.data_dir / "updates.jsonl").read_text().splitlines()[-1])
    assert summary["mps"]["error"] == "Network is unreachable" and summary["mps"]["kept"]


# The home page's latest named votes

INDEX = ('<!doctype html><html lang="en-GB"><head><title>Where Councils Stand</title></head><body><main id="main">'
         '<div id="app"></div>\n      <div id="latest-votes"></div><noscript><p>This page needs JavaScript.</p>'
         "</noscript></main></body></html>")


def council_votes(settings, gss: str, *days: date) -> list[str]:  # noqa: F811
    """A named vote at ``gss`` on each of ``days``, all on one item, in that order; their ids."""
    ids = [f"{gss}:2:20:{n}" for n in range(len(days))]
    store.parquet.write(settings.parquet_dir, "votes", gss, [
        {"vote_id": vote_id, "item_id": f"{gss}:2:20", "meeting_id": f"{gss}:2", "gss": gss,
         "date": d, "year": d.year, "question": "motion", "outcome": "carried", "member_id": m, "name": n,
         "vote": side, "excerpt": "The motion was put to the vote and <carried>."}
        for vote_id, d in zip(ids, days, strict=True)
        for m, n, side in (("7", "McShane", "for"), ("8", "Anderson", "for"), ("9", "Spooner", "against"))])
    return ids


def guildford_votes(settings, *days: date) -> list[str]:  # noqa: F811
    return council_votes(settings, GUILDFORD, *days)


def other_councils(n: int) -> list[str]:
    """``n`` councils of the registry that are shown, other than Barnsley and Guildford, in their codes' order."""
    every = councils()
    return sorted(g for g, c in every.items()
                  if g not in (BARNSLEY, GUILDFORD) and not c.withheld and not c.is_planned)[:n]


def test_the_home_page_lists_the_latest_named_votes_from_every_council(site, settings, tmp_path):  # noqa: F811
    (tmp_path / "dist" / "index.html").write_text(INDEX)
    guildford = guildford_votes(settings, date(2025, 3, 5))
    html = site.get("/").text
    section = re.search(r'<div id="latest-votes"><section class="latest-votes".*?</section></div>', html, re.S)
    assert section and html.index('<div id="app">') < section.start()         # outside the app, which leaves it
    text = section.group(0)
    assert '<h2 id="latest-votes-heading">Latest named votes</h2>' in text
    items = re.findall(r'<li class="wts-keep">(.*?)</li>', text)        # kept on one page in print
    assert len(items) == 2                                                    # newest first, across councils
    assert items[0].startswith(f'<a href="/votes/{guildford[0]}">Waste and Recycling Strategy</a>')
    assert '<p class="meta">Guildford Borough Council, <time datetime="2025-03-05">5 March 2025</time></p>' in items[0]
    assert '<p class="latest-result">Carried. For 2, Against 1, Abstained 0.</p>' in items[0]
    assert items[1].startswith(f'<a href="/votes/{VOTE}">Notice of Motion - Weekly Bin Collections</a>')
    assert "Barnsley Metropolitan Borough Council, <time datetime=\"2025-02-26\">26 February 2025</time>" in items[1]
    assert "Lost. For 1, Against 2, Abstained 0." in items[1]
    # each title is its vote's own page's heading
    heading = re.search(r"<h1>(.*?)</h1>", site.get(f"/votes/{guildford[0]}").text).group(1)
    assert f">{heading}</a>" in items[0]
    assert "This page needs JavaScript" not in html


def test_the_home_page_shows_a_vote_beside_the_question_box_without_scripts(site, settings, tmp_path):  # noqa: F811
    """Kit 2.8.0's live strip (decision 57), written by the server beside the app's place for the question box, whose
    block then takes the kit's wts-ask-live. Here neither vote was close, so it is the newest, said so."""
    (tmp_path / "dist" / "index.html").write_text(INDEX.replace(
        '<div id="app"></div>', '<div class="home-ask" id="home-ask"><div id="app"></div><div id="live-vote"></div></div>'))
    guildford = guildford_votes(settings, date(2025, 3, 5))
    html = site.get("/").text
    assert '<div class="home-ask wts-ask-live" id="home-ask"><div id="app">' in html
    strip = re.search(r'<aside class="wts-live live-vote".*?</aside>', html, re.S).group(0)
    assert html.index('<div id="app">') < html.index(strip) < html.index('<div id="latest-votes">')
    assert '<h2 class="wts-live__label" id="live-vote-head">The latest named vote</h2>' in strip
    assert ('<p class="wts-live__meta">Guildford Borough Council, <time datetime="2025-03-05">5 March 2025</time></p>'
            in strip)
    assert (f'<p class="wts-live__title"><a href="/votes/{guildford[0]}">Waste and Recycling Strategy, carried 2 to 1'
            '</a></p>') in strip
    assert '<p class="wts-live__more"><a href="#latest-votes">More of the latest named votes</a></p>' in strip
    assert "<script" not in strip


def test_the_live_strip_takes_the_closest_of_the_newest_votes():
    from councils.api.plaintext import (
        LIVE_FROM,
        is_close,
        live_vote,
        live_vote_text,
        with_live_vote,
    )

    def vote(n: int, ayes: int, noes: int, **more) -> dict:
        return {"vote_id": f"{GUILDFORD}:2:20:{n}", "heading": f"Motion: Subject {n}", "item": f"Subject {n}",
                "council": "Guildford Borough Council", "date": f"2026-11-{30 - n:02d}",
                "counts": {"for": ayes, "against": noes, "abstain": 0},
                "outcome": "carried" if ayes > noes else "lost", "question": "motion", **more}

    votes = [vote(0, 40, 2), vote(1, 25, 21), vote(2, 30, 26), vote(3, 21, 25)]
    assert live_vote(votes)["vote_id"].endswith(":1")       # 25 to 21 and 21 to 25 are as close: the newer
    assert is_close(vote(1, 25, 21)) and not is_close(vote(0, 41, 12)) and not is_close(vote(0, 12, 0))
    # one side read, a title that says nothing, a Scottish motion against an amendment, a result that disagrees with
    # the count: none is chosen
    assert live_vote([vote(0, 20, 19, partial=True), vote(1, 20, 19, item="Motions"),
                      vote(2, 20, 19, question="motion or amendment"), vote(3, 20, 19, outcome="lost")]) is None
    # only the newest few are looked at; with none close, the newest of them, said so
    assert live_vote([vote(n, 40, 1) for n in range(LIVE_FROM)] + [vote(LIVE_FROM, 20, 19)])["vote_id"].endswith(":0")
    text = live_vote_text(vote(1, 25, 21))
    assert '<h2 class="wts-live__label" id="live-vote-head">A close vote</h2>' in text
    assert ">Motion: Subject 1, carried 25 to 21</a>" in text and "29 November 2026" in text
    # nothing to show: the page as it was, the box alone
    page = '<div class="home-ask" id="home-ask"><div id="app"></div><div id="live-vote"></div></div>'
    assert with_live_vote(page, []) == page


def test_the_latest_named_votes_are_kept_until_the_record_changes_and_leave_out_what_is_hidden(settings):  # noqa: F811
    data = Data(settings)
    guildford_votes(settings, *[date(2025, 3, d) for d in range(1, 25)])      # 24 votes, newer than Barnsley's
    for k, gss in enumerate(other_councils(12)):                              # two each, older than Guildford's
        council_votes(settings, gss, date(2025, 2, 27 - k), date(2025, 2, 27 - k))
    first = data.latest_votes(20)
    assert len(first) == 20 and data.latest_votes(20) is first               # kept: not made again
    assert first[0]["date"] == "2025-03-24" and first[0]["council"] == "Guildford Borough Council"
    hidden = {first[0]["vote_id"]}
    shown = data.latest_votes(20, lambda vote_id: vote_id in hidden, frozenset(hidden))
    assert first[0]["vote_id"] not in {v["vote_id"] for v in shown} and len(shown) == 20
    assert [v["date"] for v in shown if v["gss"] == GUILDFORD] == ["2025-03-23", "2025-03-22"]  # the next instead
    # the record changes: made again from it
    guildford_votes(settings, date(2025, 3, 1))
    again = data.latest_votes(20)
    assert again is not first and len(again) == 20


def test_the_latest_named_votes_give_at_most_two_from_a_council_and_fill_the_list_from_others(settings):  # noqa: F811
    """The owner, 4 December 2026 (decision 32): at most two votes from any one council or strategic authority."""
    data = Data(settings)
    guildford_votes(settings, *[date(2025, 3, d) for d in range(1, 25)])      # 24 votes, the newest in the record
    others = other_councils(12)
    for k, gss in enumerate(others):            # three each, all older than Guildford's newest two
        council_votes(settings, gss, *[date(2025, 3, 20 - k)] * 3)
    latest = data.latest_votes(20)
    per = Counter(v["gss"] for v in latest)
    assert len(latest) == 20 and max(per.values()) == 2
    # Guildford's newest two only; the rest of the places go to the next newest of the other councils
    assert [(v["gss"], v["date"]) for v in latest[:2]] == [(GUILDFORD, "2025-03-24"), (GUILDFORD, "2025-03-23")]
    assert [v["gss"] for v in latest[2:]] == [g for g in others[:9] for _ in range(2)]
    # newest first; of one council's votes on one day, the first two as its page lists them
    assert [v["date"] for v in latest] == sorted((v["date"] for v in latest), reverse=True)
    first_other = [v["vote_id"] for v in data.votes(others[0])][:2]
    assert [v["vote_id"] for v in latest[2:4]] == first_other


def test_votes_on_one_day_are_listed_by_council(settings):  # noqa: F811
    data = Data(settings)
    a, b, c = other_councils(3)
    for gss in (c, a, b):
        council_votes(settings, gss, date(2025, 3, 10), date(2025, 3, 10), date(2025, 3, 10))
    every = councils()
    latest = data.latest_votes(20)
    names = [v["council"] for v in latest if v["date"] == "2025-03-10"]
    assert names == sorted(names) and Counter(names) == {every[g].name: 2 for g in (a, b, c)}
    # with too few votes to fill the list: every one that may be shown, two at most from each
    assert len(latest) == 6


def test_the_lists_sentence_says_at_most_two_from_a_council():
    from councils.api import app
    from councils.api.plaintext import latest_votes_text

    vote = {"vote_id": f"{GUILDFORD}:2:20:0", "heading": "A vote", "item": "Waste and Recycling Strategy",
            "council": "Guildford Borough Council",
            "date": "2025-03-05", "counts": {"for": 2, "against": 1, "abstain": 0}, "outcome": "carried",
            "question": "motion"}
    text = latest_votes_text([vote])
    assert app.LATEST_VOTES == 20 and app.LATEST_PER_COUNCIL == 2
    assert "The newest named votes in the record whose minutes give every side’s count and whose title says what was " \
        "voted on, at most two from any one council or strategic authority, newest first." in text   # decision 56
    assert "20 newest" not in text


# Titles that say nothing (the owner, 5 December 2026; the rule is the implementer's: decision 56). The examples are
# item titles of named votes on the live site between June and November 2026.
SAY_NOTHING = [
    None, "", "Minutes", "Minutes of the meeting held on 2 September 2026", "Minutes Standing Referred to Council",
    "Motion", "Motions", "Notices of Motion", "NOTICES OF MOTION", "Notice of Motions", "Motions on Notice",
    "NOTICE OF MOTION (Standing Order 17)", "Notice of Motion - 1", "Motions for Time Limited Debate",
    "Motions on Notice deferred from the previous meeting", "Notice of Motion by Councillor Boulton",
    "Motion on Notice from Councillor Chapelard", "NOTICE OF MOTION SUBMITTED BY COUNCILLORS ROB EVANS AND NYSIA EVANS",
    "Motion 542 submitted by Moses Iyengunmwena", "Standing in the name of Councillor Heather Williams",
    "To consider the following motion submitted under rule 10.1 of the Council's Rules of Procedure",
    "Councillor Kerr to move:", "Cllr Stuart Graham", "Councillor Bernie O’Neill",
    "Planning Policy Committee - 3 September 2026", "Council - Thursday, 16 July 2026",
    "Questions by Councillors", "Public Questions (20 Minutes)", "Urgent Business", "Chair's Business",
    "Any other urgent business to be dealt with on the night", "Communications and Apologies for Absence",
    "RECOMMENDATIONS OF CABINET AND COUNCIL COMMITTEES", "Report of the Head of Democratic Services",
]
SAY_WHAT = [
    "Climate Emergency", "Council Tax Base 2027-2028", "Motion: Keeping the Taps Running", "Motion - Charter Trustees",
    "Notice of Motion Relating to Manorbier School", "Motion on Notice - Opposition to Antisemitism in Charnwood",
    "Motion submitted by Cllr I Spratt - Local Government Reorganisation",
    "Liverpool Foundation Homes by Councillor Carl Cashman, seconded by Councillor Josie Mullen",
    "Removal of Oxford's Traffic Filter and Review LTN (ANPR) Access Filter Scheme (proposed by Cllr David Henwood, "
    "seconded by Cllr Ian Yeatman)",
    "Notices of Motion- Notice of Motion 1 - Farming (Agenda item 12)",
    "Small Boat Disembarkation at Eastney, 6 September 2026",
    "Cabinet 30 September 2026 - Minute No. 63 - Lease of premises - Southbourne Promenade",
    "Petition - Save Park Farm Community Centre From Sale", "Exclusion of the Public", "Councillor Allowances Scheme",
    "Vote of No Confidence in the Portfolio Holder for Economic Development",
]


@pytest.mark.parametrize(("item", "says"), [(t, False) for t in SAY_NOTHING] + [(t, True) for t in SAY_WHAT])
def test_a_title_says_what_a_vote_was_about_unless_it_is_only_a_heading_a_name_or_a_meeting(item, says):
    from councils.api.titles import says_what, well_named

    assert says_what({"item": item}) is says
    assert well_named({"item": item, "partial": False}) is says
    assert well_named({"item": item, "partial": True}) is False


def test_the_latest_named_votes_prefer_a_full_count_and_a_title_that_says_what_was_voted_on(settings):  # noqa: F811
    """Decision 56: votes with a full count and a title that says what they were about are taken first, newest first
    and two at most from a council; the others fill the list only where those are too few."""
    from councils.api.plaintext import LATEST_WELL_NAMED, latest_votes_text

    data = Data(settings)
    other = other_councils(1)[0]
    newest = council_votes(settings, other, date(2025, 3, 20), date(2025, 3, 20))   # no item title: says nothing
    # Guildford's on "Waste and Recycling Strategy": the newest has names on one side only, and the minutes say
    # nothing of the other
    day = {0: date(2025, 3, 12), 1: date(2025, 3, 10), 2: date(2025, 3, 9)}
    store.parquet.write(settings.parquet_dir, "votes", GUILDFORD, [
        {"vote_id": f"{GUILDFORD}:2:20:{n}", "item_id": f"{GUILDFORD}:2:20", "meeting_id": f"{GUILDFORD}:2",
         "gss": GUILDFORD, "date": day[n], "year": 2025, "question": "motion", "outcome": "carried", "member_id": m,
         "name": name, "vote": side,
         "excerpt": "The Mayor declared the motion carried." if n == 0 else "The motion was put to the vote."}
        for n in range(3)
        for m, name, side in (("7", "McShane", "for"), ("8", "Anderson", "for"), ("9", "Spooner", "against"))
        if n or side == "for"])
    votes = {v["vote_id"]: v for v in data.votes(GUILDFORD)}
    assert votes[f"{GUILDFORD}:2:20:0"]["partial"] and not votes[f"{GUILDFORD}:2:20:1"]["partial"]
    two = data.latest_votes(2)
    assert [v["vote_id"] for v in two] == [f"{GUILDFORD}:2:20:1", f"{GUILDFORD}:2:20:2"]
    assert LATEST_WELL_NAMED in latest_votes_text(two)
    # too few of those: the others fill the list, newest first, under the same cap (Guildford has its two)
    five = data.latest_votes(5)
    assert [v["vote_id"] for v in five] == newest + [f"{GUILDFORD}:2:20:1", f"{GUILDFORD}:2:20:2"]
    text = latest_votes_text(five)
    assert LATEST_WELL_NAMED not in text
    assert "The newest named votes in the record, at most two from any one council or strategic authority" in text


@pytest.mark.parametrize("partial", [False, True])
def test_a_votes_counts_are_as_the_record_has_them(partial):
    from councils.api.plaintext import latest_result

    v = {"counts": {"for": 0 if partial else 10, "against": 12, "abstain": 0}, "outcome": "lost", "partial": partial,
         "question": "motion"}
    assert latest_result(v) == ("Lost. Only one side could be read from the minutes: Against 12." if partial else
                                "Lost. For 10, Against 12, Abstained 0.")
    # a result the count contradicts is left out, as in a vote's title (api/titles.py, outcome)
    assert latest_result({**v, "counts": {"for": 30, "against": 12}, "partial": False}).startswith("For 30")
    scottish = {"counts": {"for": 20, "against": 18, "abstain": 1}, "outcome": "", "question": "motion or amendment"}
    assert latest_result(scottish) == "For the motion 20, For the amendment 18, Abstained 1."


@pytest.mark.parametrize(("said", "partial"), [
    ("There were no votes against or abstentions.", False),
    ("Against: None. Abstentions: None.", False),
    ("The Mayor declared the motion carried.", True),
])
def test_a_vote_with_names_on_one_side_is_partial_unless_the_minutes_say_the_others_had_none(settings, said,  # noqa: F811
                                                                                            partial):
    store.parquet.write(settings.parquet_dir, "votes", GUILDFORD, [
        {"vote_id": f"{GUILDFORD}:2:20:0", "item_id": f"{GUILDFORD}:2:20", "meeting_id": f"{GUILDFORD}:2",
         "gss": GUILDFORD, "date": date(2025, 3, 5), "year": 2025, "question": "motion", "outcome": "carried",
         "member_id": m, "name": n, "vote": "for",
         "excerpt": f"The votes were recorded as follows: For the Motion: Councillors McShane and Anderson. {said}"}
        for m, n in (("7", "McShane"), ("8", "Anderson"))])
    from councils.api.plaintext import latest_result

    v = Data(settings).votes(GUILDFORD)[0]
    assert v["partial"] is partial and v["counts"] == {"for": 2, "against": 0, "abstain": 0}
    assert latest_result(v) == ("Carried. Only one side could be read from the minutes: For 2." if partial else
                                "Carried. For 2, Against 0, Abstained 0.")
