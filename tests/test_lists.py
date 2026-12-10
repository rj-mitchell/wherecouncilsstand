"""Parties from Open Council Data's yearly lists, where a council's own record gives none (decision 37).

No network: the lists are made up here, in the shape of Open Council Data's files."""

from __future__ import annotations

import gzip
import json
from datetime import date

import pytest
from test_pipeline import BARNSLEY, GUILDFORD, settings  # noqa: F401 - the fixture
from typer.testing import CliRunner

from councils import cli, sisters, store
from councils.api.data import Data, coverage
from councils.reference import lists

HEAD = 'Council,"Ward Name","Councillor Name","Next Election","Party Name","Electoral Commission Party Code"\n'
# who is on the made-up council each year, and their party as the list names it
LABOUR, TORY, LD, IND = ("Labour Party", "PP53"), ("Conservative and Unionist", "PP52"), \
    ("Liberal Democrats", "PP90"), ("Independent / Other", "")
GUILDFORD_YEARS = {
    2023: {"Ann North": LABOUR, "Bill South": TORY, "Mary East": LD, "Mark East": LD, "Jane West": IND},
    2024: {"Ann North": LABOUR, "Bill South": IND, "Mary East": LD, "Mark East": LD, "Jane West": IND,
           "Carl Byelection": ("Residents for Guildford and Villages", "PP2990")},
    2025: {"Ann North": LABOUR, "Bill South": IND, "Mary East": LD, "Jane West": IND,
           "Carl Byelection": ("Residents for Guildford and Villages", "PP2990")},
}


def text(year: int, councils: dict | None = None) -> str:
    rows = [f'"{council}",Ward,"{name}",2027-05-06,"{party}",{code}'
            for council, people in (councils or {"Guildford": GUILDFORD_YEARS.get(year, {})}).items()
            for name, (party, code) in people.items()]
    return HEAD + "\n".join(rows) + "\n"


@pytest.fixture
def held(monkeypatch) -> lists.Lists:
    monkeypatch.setattr(lists, "MIN_ROWS", 1)
    return lists.Lists({y: lists.read_list(text(y)) for y in GUILDFORD_YEARS})


def row(name: str, d: date, label: str = "", party: str = "NONE", **more) -> dict:
    return {"meeting_id": f"{GUILDFORD}:1", "gss": GUILDFORD, "date": d, "year": d.year, "member_id": name.lower(),
            "name": name, "party_label": label, "party": party, "party_source": "", "home_gss": "", **more}


# The council year

def test_a_council_year_runs_from_the_first_thursday_of_may():
    assert lists.election_day(2018) == date(2018, 5, 3) and lists.election_day(2026) == date(2026, 5, 7)
    assert lists.council_year(date(2018, 5, 2)) == 2017 and lists.council_year(date(2018, 5, 3)) == 2018
    assert lists.council_year(date(2025, 2, 26)) == 2024


# Reading a list

def test_parties_take_the_sites_codes():
    assert lists.code_for("Labour Party", "PP53") == "LAB"
    assert lists.code_for("Green Party (NI)") == "GRN" and lists.code_for("Scottish Green Party", "PP130") == "GRN"
    assert lists.code_for("Democratic Unionist Party - D.U.P.") == "DUP"
    assert lists.code_for("Ashfield Independents", "PP3902") == "LOCAL"      # a named local party keeps its name
    assert lists.code_for("Independent / Other") == "IND"                    # the lists can't tell which
    assert lists.code_for("Vacant") == ""


def test_what_is_not_the_list_is_refused():
    with pytest.raises(ValueError, match="not Open Council Data"):
        lists.read_list("<html>Service unavailable</html>")
    with pytest.raises(ValueError, match="fewer than"):
        lists.read_list(text(2024))


def test_every_council_is_found_under_the_lists_name_for_it(monkeypatch):
    """The eight councils the lists name otherwise ("Kingston upon Hull", "Na h-Eileanan Siar") are found too."""
    monkeypatch.setattr(lists, "MIN_ROWS", 1)
    named = {"Kingston upon Hull": {"A Hull": LABOUR}, "Na h-Eileanan Siar": {"A Siar": IND},
             "Newcastle upon Tyne": {"A Tyne": LD}, "Glasgow City": {"A Clyde": ("Scottish National Party (SNP)", "PP102")},
             "Bournemouth, Christchurch and Poole": {"A Poole": TORY}}
    held = lists.Lists({2024: lists.read_list(text(2024, named))})
    for gss, code in (("E06000010", "LAB"), ("S12000013", "IND"), ("E08000021", "LD"), ("S12000049", "SNP"),
                      ("E06000058", "CON")):
        assert [m.code for m in held.members(gss, 2024)] == [code], gss


# Matching a name

def test_a_name_is_matched_to_the_one_member_it_can_be(held):
    find = lambda name: getattr(held.find(GUILDFORD, name, 2024), "name", None)  # noqa: E731
    assert find("Councillor Ann North") == "Ann North" and find("Cllr A. North MBE") == "Ann North"
    assert find("North, Ann") == "Ann North" and find("Councillor North") == "Ann North"
    assert find("County Councillor A North") == "Ann North"           # as Powys writes its members
    assert find("Councillor William South") == "Bill South"          # a short form of the same name
    assert find("Councillor Mary East") == "Mary East"
    assert find("Councillor M East") is None and find("Councillor East") is None     # two members fit
    assert find("Councillor John West") is None                      # not Jane West
    assert find("Councillor Nobody") is None and find("") is None


def test_a_surname_that_is_a_title_is_the_surname(monkeypatch):
    """"Alderman" and "Baillie" are titles before a name and surnames after one, as the vote parser reads them
    (Pembrokeshire's Steve Alderman, Southampton's two Baillies; docs/DECISIONS.md, 76). Before, "G Alderman" lost
    its surname and was matched to no one."""
    assert lists.words("Councillor Gwen Alderman") == ["gwen", "alderman"]
    assert lists.words("Alderman, Gwen") == ["gwen", "alderman"] and lists.words("Gwen Alderman MBE")[-1] == "alderman"
    assert lists.words("Councillor Alderman") == ["alderman"]
    assert lists.words("Alderman J Brook") == ["j", "brook"] and lists.words("Aldermen") == ["aldermen"]
    assert lists.words("Bailie Rhona Brook") == ["rhona", "brook"]        # Glasgow's title, spelt with one l
    monkeypatch.setattr(lists, "MIN_ROWS", 1)
    named = {"Guildford": {"Gwen Alderman": LABOUR, "Owen Baillie": TORY, "Rhona Baillie": LD, "Ann North": LABOUR}}
    held = lists.Lists({2024: lists.read_list(text(2024, named))})
    find = lambda name: getattr(held.find(GUILDFORD, name, 2024), "name", None)  # noqa: E731
    assert [find(n) for n in ("Councillor Gwen Alderman", "G Alderman", "Cllr Alderman")] == ["Gwen Alderman"] * 3
    assert [find(n) for n in ("O Baillie", "Councillor Rhona Baillie", "Baillie")] == ["Owen Baillie", "Rhona Baillie",
                                                                                       None]
    assert find("Alderman Ann North") == "Ann North"


def test_lord_at_the_end_of_a_name_is_the_surname(monkeypatch):
    """"Lord" is a surname as the last word of a name (Pendle's Dorothy Lord, Lewes's Jim Lord), and a title before a
    name or a role: "D Lord" in a list of those present lost its surname and was matched to no one."""
    assert lists.words("Councillor Dora Lord") == ["dora", "lord"]
    assert lists.words("Lord, Dora") == ["dora", "lord"] and lists.words("Dora Lord OBE") == ["dora", "lord"]
    assert lists.words("The Lord Mayor, Councillor Ann North") == ["ann", "north"]
    assert lists.words("Lord Provost Ann North") == ["ann", "north"]
    assert lists.words("Ann North Lord Mayor") == ["ann", "north"]
    monkeypatch.setattr(lists, "MIN_ROWS", 1)
    named = {"Guildford": {"Dora Lord": LABOUR, "Ann North": LABOUR}}
    held = lists.Lists({2024: lists.read_list(text(2024, named))})
    find = lambda name: getattr(held.find(GUILDFORD, name, 2024), "name", None)  # noqa: E731
    assert [find(n) for n in ("Councillor Dora Lord", "D Lord", "Cllr Lord")] == ["Dora Lord"] * 3
    assert find("The Lord Mayor, Councillor Ann North") == "Ann North"


# The rule

def test_the_party_is_the_one_both_lists_either_side_give(held):
    party = lambda name, d: getattr(held.party(GUILDFORD, name, d), "code", None)  # noqa: E731
    assert party("Councillor Ann North", date(2024, 2, 1)) == "LAB"          # the lists of 2023 and 2024 agree
    # Bill South is a Conservative on the list of 2023 and an independent on that of 2024: not guessed in that year
    assert party("Councillor Bill South", date(2024, 2, 1)) is None
    assert party("Councillor Bill South", date(2024, 9, 1)) == "IND"         # the lists of 2024 and 2025 agree


def test_a_councillor_on_one_list_only_takes_its_party(held):
    party = lambda name, d: getattr(held.party(GUILDFORD, name, d), "code", None)  # noqa: E731
    assert party("Councillor Carl Byelection", date(2024, 3, 1)) == "LOCAL"  # elected during the year
    # Mark East had gone by May 2025; with him gone, "M East" can only be Mary on the later list, but not the earlier
    assert party("Councillor Mark East", date(2024, 9, 1)) == "LD"
    assert held.party(GUILDFORD, "Councillor Carl Byelection", date(2024, 3, 1)).party == \
        "Residents for Guildford and Villages"


def test_the_newest_year_takes_the_newest_list_and_nothing_is_guessed_beyond_the_lists(held):
    party = lambda name, d: getattr(held.party(GUILDFORD, name, d), "code", None)  # noqa: E731
    assert party("Councillor Ann North", date(2025, 11, 1)) == "LAB"
    assert party("Councillor Ann North", date(2026, 6, 1)) is None           # no list for that year yet
    assert party("Councillor Ann North", date(2022, 6, 1)) is None           # no list for 2022 to agree with
    assert lists.Lists({}).party(GUILDFORD, "Councillor Ann North", date(2024, 2, 1)) is None


# Filling a council's attendance

def test_only_records_with_no_party_of_their_own_are_filled(held):
    d = date(2024, 9, 1)
    rows = [row("Councillor Ann North", d), row("Councillor Mary East", d, label="Conservative", party="CON"),
            row("Councillor Jane West", d, label="XYZ", party=""),            # a label the rules can't read
            row("Councillor Nobody", d), row("Councillor Ann North", d, member_id="")]
    assert lists.fill(rows, GUILDFORD, held) == 1
    assert (rows[0]["party"], rows[0]["party_label"], rows[0]["party_source"]) == \
        ("LAB", "Labour Party", "Open Council Data")
    assert rows[1]["party"] == "CON" and rows[1]["party_source"] == ""       # the council's own record stands
    assert rows[2]["party"] == "" and rows[3]["party"] == "NONE" and rows[4]["party"] == "NONE"
    assert lists.fill([row("Councillor Ann North", d)], GUILDFORD, None) == 0


def test_filling_again_works_each_party_out_afresh(held):
    d = date(2024, 2, 1)
    rows = [row("Councillor Bill South", d, label="Conservative and Unionist", party="CON",
                party_source="Open Council Data")]                             # filled before the list of 2024 came
    assert lists.fill(rows, GUILDFORD, held) == 0
    assert (rows[0]["party"], rows[0]["party_label"], rows[0]["party_source"]) == ("NONE", "", "")


def test_an_authoritys_member_is_looked_up_at_their_home_council(held):
    d = date(2024, 9, 1)
    rows = [row("Councillor Ann North", d, gss="E47000001", home_gss=GUILDFORD, party=""),
            row("Councillor Mary East", d, gss="E47000001", home_gss=GUILDFORD, party="LD",
                party_source="home council"),                                  # from her council's own record
            row("Councillor Ann North", d, gss="E47000001", party="")]         # no home council known
    assert lists.fill(rows, "E47000001", held) == 1
    assert rows[0]["party_source"] == "Open Council Data" and rows[1]["party_source"] == "home council"
    assert rows[2]["party"] == ""


# The files, and the nightly update's refresh

def test_the_refresh_fetches_what_is_missing_and_keeps_what_it_has(settings, monkeypatch):  # noqa: F811
    monkeypatch.setattr(lists, "MIN_ROWS", 1)
    monkeypatch.setattr(lists, "FIRST_YEAR", 2023)
    asked = []

    def fetch(url):
        asked.append(int(url[-4:]))
        return text(asked[-1])

    today = date(2025, 11, 29)
    assert lists.refresh(settings, fetch, today) == {"years": [2023, 2024, 2025]} and asked == [2023, 2024, 2025]
    assert lists.refresh(settings, fetch, today) == {"years": [2023, 2024, 2025]} and len(asked) == 3   # all held
    assert lists.load(settings).party(GUILDFORD, "Councillor Ann North", date(2024, 9, 1)).code == "LAB"

    def down(url):
        raise OSError("Connection refused")

    # a year that can't be fetched is named, and the copies held are untouched
    path = lists.folder(settings) / "2024.csv.gz"
    path.unlink()
    assert lists.refresh(settings, down, today) == {"years": [2023, 2025], "failed": {"2024": "Connection refused"}}
    assert lists.refresh(settings, lambda url: "<html>", today)["failed"]["2024"].startswith("not Open Council Data")
    with gzip.open(lists.folder(settings) / "2025.csv.gz", "rt", encoding="utf-8") as fh:
        assert "Ann North" in fh.read()
    # a new year's list isn't expected until some months after its elections
    assert lists.refresh(settings, down, date(2026, 6, 1)) == {"years": [2023, 2025],
                                                               "failed": {"2024": "Connection refused"}}
    assert "2026" in lists.refresh(settings, down, date(2026, 11, 1))["failed"]


def test_the_nightly_update_fetches_the_lists_first_and_records_them(settings, monkeypatch):  # noqa: F811
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(settings.data_dir))
    seen = []
    monkeypatch.setattr("councils.load.update",
                        lambda s, chosen, workers: iter([{"gss": BARNSLEY, "lists": seen.append("councils")}]))
    monkeypatch.setattr("councils.index.build.update_index", lambda s, changed, embedder, max_seconds: {})
    monkeypatch.setattr("councils.index.lance.get_embedder", lambda s: None)
    monkeypatch.setattr(sisters, "_get", lambda url: (_ for _ in ()).throw(OSError("down")))
    monkeypatch.setattr(lists, "_get", lambda url: (seen.append("lists"), (_ for _ in ()).throw(OSError("down")))[1])
    CliRunner().invoke(cli.app, ["update", BARNSLEY])
    summary = json.loads((settings.data_dir / "updates.jsonl").read_text().splitlines()[-1])
    assert summary["lists"]["years"] == [] and "down" in next(iter(summary["lists"]["failed"].values()))
    assert seen[0] == "lists" and seen[-1] == "councils"


# What the site says

def test_coverage_says_how_much_of_the_party_record_is_from_the_lists():
    good = {"gss": GUILDFORD, "loaded": True, "with_minutes": 0.95, "from": "2018-05-24", "to": "2026-10-22"}
    today = date(2026, 11, 5)
    r, why = coverage(good, 1000, 990, today, from_lists=900)
    assert r == "full" and len(why) == 2 and "90%" in why[1] and "Open Council Data" in why[1]
    assert coverage(good, 1000, 990, today)[1] == coverage(good, 1000, 990, today, from_lists=0)[1]
    assert len(coverage(good, 1000, 990, today)[1]) == 1


def test_the_parties_command_fills_stored_attendance_and_the_pages_say_so(settings, monkeypatch):  # noqa: F811
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(settings.data_dir))
    monkeypatch.setattr(lists, "MIN_ROWS", 1)
    monkeypatch.setattr(lists, "FIRST_YEAR", 2024)
    people = {"Hannah Kitching": LD, "Steve Houghton": LABOUR, "Robin Franklin": LABOUR}
    lists.refresh(settings, lambda url: text(0, {"Barnsley": people}), date(2025, 11, 29))
    rows = store.parquet.read(settings.parquet_dir, "attendance", BARNSLEY)
    for r in rows:                      # as a council whose record gives no party: no label at all
        r.update(party_label="", party="NONE")
    store.parquet.write(settings.parquet_dir, "attendance", BARNSLEY, rows)
    assert "party_from_lists" not in Data(settings).council(BARNSLEY)

    out = CliRunner().invoke(cli.app, ["parties", BARNSLEY]).output
    assert json.loads(out.splitlines()[-1])["from_lists"] == 3
    rows = store.parquet.read(settings.parquet_dir, "attendance", BARNSLEY)
    assert {r["name"]: (r["party"], r["party_source"]) for r in rows} == {
        "Councillor Hannah Kitching": ("LD", "Open Council Data"),
        "Councillor Sir Steve Houghton": ("LAB", "Open Council Data"),
        "Councillor Robin Franklin": ("LAB", "Open Council Data")}
    page = Data(settings).council(BARNSLEY)
    assert page["party_from_lists"] == 1.0 and "Open Council Data" in page["reasons"][-1]
    # a council whose own record gives the parties says nothing of the lists
    assert "party_from_lists" not in Data(settings).council(GUILDFORD)
