"""Wales's corporate joint committees (decision 38): listed with the strategic authorities and read as one on a
council's site is, and called corporate joint committees. Committee lists and meetings are real responses from the
host councils' web services (29 November 2026), trimmed, in tests/fixtures/modgov: minutes shortened, and the names of
people who aren't councillors replaced."""

import shutil
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from lxml import etree

from councils import authority, ingest
from councils.api.data import authority_facts
from councils.api.plaintext import authority_text
from councils.config import load_settings
from councils.parse.redact import REMOVED
from councils.reference import lists
from councils.registry import (
    authorities,
    authorities_of,
    councils,
    get,
    members_of,
    shares_site_with_council,
)
from councils.sources import meeting as meeting_rows
from councils.sources import modgov

FIXTURES = Path(__file__).parent / "fixtures" / "modgov"
NORTH, MID, SOUTH_WEST, SOUTH_EAST = ("SA-CJC-NORTH-WALES", "SA-CJC-MID-WALES", "SA-CJC-SOUTH-WEST-WALES",
                                      "SA-CJC-SOUTH-EAST-WALES")
HOSTS = {NORTH: ("gwynedd", "W06000002"), MID: ("powys", "W06000023"),
         SOUTH_WEST: ("neath_port_talbot", "W06000012"), SOUTH_EAST: ("rhondda_cynon_taf", "W06000016")}


def test_the_registry_lists_the_four_with_the_councils_that_make_them_up():
    joint = [a for a in authorities() if a.is_joint_committee]
    assert {a.gss for a in joint} == set(HOSTS) and all(a.nation == "wales" and a.region == "wales" for a in joint)
    assert all(a.noun == "corporate joint committee" and shares_site_with_council(a) for a in joint)
    assert get("E47000003").noun == "strategic authority" and get("W06000002").noun == "council"
    assert authority_facts(get(NORTH))["kind_name"] == "Corporate joint committee"
    every = [m.council for a in joint for m in members_of(a.gss)]
    # each of Wales's 22 councils is a member of exactly one
    assert sorted(every) == sorted(c.gss for c in councils().values() if c.nation == "wales" and not c.is_authority)
    assert [m.authority for m in authorities_of("W06000023")] == [MID]


@pytest.fixture
def cached(tmp_path):
    s = replace(load_settings(), data_dir=tmp_path)

    def client(name: str, gss: str) -> modgov.Client:
        dest = tmp_path / "raw" / "modgov" / gss / "committees.xml"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / f"{name}_committees.xml", dest)
        return modgov.Client(s, gss, get(gss).modgov_url)

    return client


@pytest.mark.parametrize("gss,expected", [
    (NORTH, {433: "board", 450: "scrutiny"}), (MID, {920: "board", 954: "scrutiny"}),
    (SOUTH_WEST, {491: "board", 499: "scrutiny"}),
    (SOUTH_EAST, {423: "scrutiny"}),      # its own meetings aren't on a council's site: the registry says why
])
def test_only_the_committee_and_its_scrutiny_are_read_from_the_hosts_site(cached, gss, expected):
    host, host_gss = HOSTS[gss]
    with cached(host, gss) as client:
        chosen = ingest.selected_committees(client, get(gss))
    assert {cid: kind for cid, (_, kind) in chosen.items()} == expected      # no sub-committee, no growth deal board
    # and the host council's own record takes none of the joint committee's
    with cached(host, host_gss) as client:
        own = ingest.selected_committees(client, get(host_gss))
    assert own and not set(own) & set(expected)
    assert {kind for _, kind in own.values()} <= {"council", "cabinet"}
    assert "isn’t" not in (get(gss).reason or "") and bool(get(gss).reason) == (gss == SOUTH_EAST)


def listed(people: dict[str, list[str]], year: int = 2025) -> lists.Lists:
    """Open Council Data's list for a year, made up: who is a councillor of which council."""
    return lists.Lists({year: {lists.council_key(council): [lists.Listed(n, "IND", "Independent / Other") for n in names]
                               for council, names in people.items()}})


def rows(name: str, gss: str, mid: int, committee: int, title: str, kind: str = "board", held=None):
    root = etree.fromstring((FIXTURES / f"{name}_meeting_{mid}.xml").read_bytes())
    ctx = meeting_rows.Context(gss, get(gss).name, get(gss).modgov_url, committee, title, kind)
    meeting, items, att = meeting_rows.rows(root, ctx)
    return meeting, authority.classify(att, get(gss), Path("/nonexistent"), held)


def test_north_waless_members_are_the_councils_leaders_and_no_officer_is_stored():
    """20 March 2026, on Gwynedd's site: six leaders, each with the council they lead (Gwynedd under its Welsh name,
    "Cyngor Gwynedd"), the national park authority's member, and the councils' chief executives listed as "Public"."""
    leaders = listed({"Isle of Anglesey": ["Gary Pritchard"], "Wrexham": ["Mark Pritchard"],
                      "Denbighshire": ["Jason McLellan"], "Flintshire": ["Dave Hughes"]})
    meeting, (members, removed) = rows("north_wales", NORTH, 5696, 433, "North Wales Corporate Joint Committee",
                                       held=leaders)
    assert meeting["items_with_minutes"] > 0
    by = {m["name"]: m for m in members}
    assert {m["home_gss"] for m in members if m["member_role"] == "constituent"} == {
        "W06000001", "W06000002", "W06000003", "W06000004", "W06000005", "W06000006"}
    assert by["Nia Wyn Jeffreys"]["home_gss"] == "W06000002" and by["Nia Wyn Jeffreys"]["party"] == "PC"
    # Anglesey isn't stored here and Gwynedd's site gives him no party: none yet, for the yearly lists to fill (37)
    assert by["Gary Pritchard"]["party"] == "NONE" and by["Gary Pritchard"]["party_label"] == ""
    # the national park authority's member has no councillor's title and no party on the site: counted, not named
    assert removed == ["Edgar W Orton"] and [m["member_role"] for m in members if m["name"] == REMOVED] == ["appointed"]
    assert len(members) == 7 and not any("Person" in m["name"] for m in members)


def test_mid_waless_members_are_read_from_names_written_surname_first():
    """29 January 2026, on Powys's site: "Davies, Bryan - (Ceredigion County Council)"; Powys's own leader with no
    body named; a national park's member who is a councillor; and Powys's chief executive listed as a member."""
    held = listed({"Ceredigion": ["Bryan Davies"], "Powys": ["Jake Berriman", "Gareth Ratcliffe"]})
    _, (members, removed) = rows("mid_wales", MID, 9875, 920, "CJC - Mid Wales Corporate Joint Committee", held=held)
    by = {m["name"]: m for m in members}
    # Ceredigion's chief executive is listed as a committee member, with the council: Open Council Data's list of
    # its councillors doesn't have him, so he is counted and not named
    assert set(by) == {"Jake Berriman", "Bryan Davies", "Gareth Ratcliffe", REMOVED} and removed == ["Emyr Edwards"]
    assert by[REMOVED]["member_role"] == "appointed" and not by[REMOVED]["home_gss"]
    # and with no list and no stored record to know a leader by, a member with no title and no party isn't named
    _, (unknown, gone) = rows("mid_wales", MID, 9875, 920, "CJC - Mid Wales Corporate Joint Committee")
    assert sorted(gone) == ["Bryan Davies", "Emyr Edwards"] and "Jake Berriman" in {m["name"] for m in unknown}
    assert by["Bryan Davies"]["home_gss"] == "W06000008" and by["Bryan Davies"]["member_role"] == "constituent"
    assert by["Jake Berriman"]["home_gss"] == "W06000023" and by["Jake Berriman"]["party"] == "LD"
    assert by["Gareth Ratcliffe"]["member_role"] == "non_constituent" and by["Gareth Ratcliffe"]["party"] == "LD"


def test_south_east_waless_scrutiny_members_are_found_whatever_the_spelling():
    """3 March 2026, on Rhondda Cynon Taf's site: "Coucillor", "Counciilor", councils written "Bridgend CBC",
    "Caerphilly (Deputy Member)", "Newport"; reserves are substitutes."""
    _, (members, removed) = rows("south_east_wales_scrutiny", SOUTH_EAST, 50005839, 423,
                                 "CJC Joint Overview and Scrutiny Committee", "scrutiny")
    by = {m["name"]: m for m in members}
    assert removed == [] and all(m["home_gss"].startswith("W06") for m in members)
    assert by["Coucillor Colin Elsbury"]["home_gss"] == "W06000018"
    assert by["Coucillor Colin Elsbury"]["member_role"] == "substitute"       # a reserve, "Caerphilly (Deputy Member)"
    assert by["Councillor Simon Griffiths"]["home_gss"] == "W06000013"        # "Bridgend CBC"
    assert by["Counciillor Trevor Watkins"]["member_role"] == "constituent"   # "Newport"
    assert authority.bare_name("Counciilor Allan Screen") == "Allan Screen"
    assert not any("Person" in m["name"] for m in members)                     # listed as "Public"


def test_a_joint_committee_has_no_single_party_and_is_never_called_a_strategic_authority():
    from councils.rag.sources import Lookup, record_source
    from councils.rank.evidence import evidence_group, group_label
    from councils.reference.people import party_name
    from councils.suppress import Suppressions

    key = authority.control_key(MID, date(2026, 1, 29))
    assert key == "CJC:NONE" and party_name(key) == "No single party"
    assert group_label(key, "control") == "Wales’s corporate joint committees"
    assert evidence_group({"control": key}) != evidence_group({"control": "SA:NONE"})
    assert authority.control_key("E47000018", date(2025, 6, 1)) == "SA:NONE"         # Lancashire, as before
    r = {"record_id": f"{MID}:9875:1", "gss": MID, "council_type": "strategic_authority",
         "council_name": "Mid Wales Corporate Joint Committee", "committee": "CJC - Mid Wales Corporate Joint Committee",
         "kind": "board", "date": "2026-01-29", "control": key, "item_title": "Regional transport plan",
         "heading": "", "text": "RESOLVED to accept the report.", "url": "https://example/1", "members": []}
    lookup = Lookup.__new__(Lookup)
    lookup.votes, lookup.people, lookup.surnames, lookup.suppressions = {}, {}, {}, Suppressions()
    title = record_source(1, r, lookup).title
    assert "corporate joint committee of councils in Wales: no single party in control" in title
    assert "strategic authority" not in title


def test_its_page_says_what_it_is():
    c = {"gss": MID, "name": "Mid Wales Corporate Joint Committee", **authority_facts(get(MID)), "loaded": False,
         "region_name": "Wales", "reasons": ["Not loaded yet."], "constituents": [], "mayors": []}
    html = authority_text(c)
    assert "Corporate joint committee, Wales" in html and "This corporate joint committee isn’t covered yet" in html
    assert "trategic authority" not in html and "Mayor" not in html


def test_they_are_counted_apart_from_englands_strategic_authorities(tmp_path):
    from councils.api.data import Data

    data = Data(replace(load_settings(), data_dir=tmp_path))
    totals = data.totals()
    directory = {"by_gss": {r["gss"]: r for r in data.directory()["councils"]}}
    assert (totals["authorities"], totals["joint_committees"], totals["joint_committees_loaded"]) == (20, 4, 0)
    row = directory["by_gss"][SOUTH_EAST]
    assert row["joint"] and row["noun"] == "corporate joint committee" and row["nation"] == "wales"
    assert row["control"]["name"] == "No single party" and row["control"]["mayor"] is None
    assert row["coverage"] == "not_yet" and "Rhondda Cynon Taf" in row["reasons"][0]
    assert "joint" not in directory["by_gss"]["E47000003"]
    # and the two authorities agreed, not yet created; and Surrey's two new councils
    assert len(directory["by_gss"]) == 382 + 2 + 20 + 4 + 2 and totals["councils"] == 384


def test_an_authority_agreed_but_not_created_is_listed_with_the_reason_and_counted_with_none(tmp_path):
    """Decision 39: Greater Essex, and Norfolk and Suffolk. Listed, each saying why it isn't read and when it is
    expected; not one of England's 20; and no council's page says it is part of one."""
    from councils.api.data import Data

    planned = [a for a in authorities() if a.is_planned]
    assert {a.gss for a in planned} == {"SA-GREATER-ESSEX", "SA-NORFOLK-SUFFOLK"}
    assert all(a.modgov_status == "none" and "agreed but not created" in a.reason for a in planned)
    data = Data(replace(load_settings(), data_dir=tmp_path))
    assert data.totals()["authorities"] == 20
    page = data.council("SA-GREATER-ESSEX")
    assert page["planned"] and page["coverage"] == "not_yet" and "4 May 2028" in page["reasons"][0]
    assert [m["gss"] for m in page["constituents"]] == ["E10000012", "E06000033", "E06000034"]
    assert data.council("E10000012")["authorities"] == []        # Essex County Council isn't part of it yet
    html = authority_text({**page, "region_name": "East of England"})
    assert "Mayoral combined county authority; agreed, not yet created." in html
    assert "<h2>Mayor" not in html and "isn’t covered yet" in html        # nothing said of a mayor yet


def test_surreys_new_councils_are_listed_and_the_councils_they_replace_say_so(tmp_path):
    """Decision 39: East Surrey and West Surrey, shadow councils since May 2026, take over on 1 April 2027 from Surrey
    County Council and its eleven districts. West Surrey's full meetings are read from Guildford's site, as a guest
    there: only the committees named for it, and Guildford's own record unchanged."""
    from councils import committees
    from councils.api.data import Data
    from councils.api.plaintext import succession_text
    from councils.registry import predecessors, site_sharers, succession

    west, east, guildford = get("NEW-WEST-SURREY"), get("NEW-EAST-SURREY"), get("E07000209")
    assert (west.type, west.host, west.modgov_url, west.modgov_status) == (
        "unitary", "E07000209", guildford.modgov_url, "ok")
    assert east.modgov_status == "blocked" and east.host == "E10000030"     # on Surrey's site, which refuses
    assert site_sharers(guildford) == [] and site_sharers(west) == []
    assert committees.kind("West Surrey Shadow Authority", west.gss) == "council"
    assert committees.kind("West Surrey Shadow Authority Standards Committee", west.gss) is None
    assert committees.kind("Council", west.gss) is None and committees.kind("Executive", west.gss) is None
    assert committees.kind("Council", guildford.gss) == "council"
    assert committees.kind("West Surrey Shadow Authority", guildford.gss) is None
    assert succession("E10000030").successors == ("NEW-EAST-SURREY", "NEW-WEST-SURREY")
    assert len(predecessors(west.gss)) == 7 and len(predecessors(east.gss)) == 6      # each with the county
    data = Data(replace(load_settings(), data_dir=tmp_path))
    page = data.council("E07000210")                                            # Mole Valley
    assert page["ends"] == {"on": "2027-04-01", "successors": [{"gss": "NEW-EAST-SURREY",
                                                                "name": "East Surrey Council"}]}
    assert "is to be replaced on 1 April 2027 by" in succession_text(page, date(2026, 11, 29))
    assert "was replaced on 1 April 2027 by" in succession_text(page, date(2027, 4, 1))
    new = data.council(west.gss)
    assert len(new["takes_over"]["from"]) == 7 and "takes over on 1 April 2027 from" in succession_text(
        new, date(2026, 11, 29))
    assert data.council(east.gss)["coverage"] == "not_yet"
    assert "ends" not in data.council("E08000038") and succession_text(data.council("E08000038")) == ""
