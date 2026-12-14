"""A named vote keeps its id when the reader numbers it differently (vote_ids.py; docs/DECISIONS.md, 84)."""

from councils import store, vote_ids

ITEM = "E06000043:9562:75779"


def _vote(block: int, sides: dict[str, list[str]], item: str = ITEM) -> list[dict]:
    return [{"vote_id": f"{item}:{block}", "item_id": item, "member_id": m, "name": m.title(), "vote": side}
            for side, members in sides.items() for m in members]


AMENDMENT = {"for": ["m1", "m2", "m3"], "against": ["m4", "m5", "m6"]}
MOTION = {"for": ["m1", "m2", "m3", "m4"], "against": ["m5", "m6"]}
EARLIER = {"for": ["m1", "m4", "m5"], "against": ["m2", "m3", "m6"]}          # the same members, other sides
OTHERS = {"for": ["m7", "m8"], "against": ["m9"]}


def _ids(rows: list[dict]) -> dict[str, str]:
    """{vote id: who voted for, as a string} for reading results at a glance."""
    out: dict[str, list[str]] = {}
    for r in rows:
        if r["vote"] == "for":
            out.setdefault(r["vote_id"], []).append(r["member_id"])
    return {k: ",".join(sorted(v)) for k, v in out.items()}


def test_a_vote_read_first_keeps_the_readers_numbers():
    rows = _vote(0, AMENDMENT) + _vote(1, MOTION)
    settled, table = vote_ids.settle([], rows)
    assert settled == rows and [e["vote_id"] for e in table] == [f"{ITEM}:0", f"{ITEM}:1"]


def test_a_table_read_now_before_two_earlier_votes_does_not_take_their_ids():
    """Brighton, 13 December 2026: a vote read now ahead of an item's others moved them along by one."""
    _, table = vote_ids.settle([], _vote(0, AMENDMENT) + _vote(1, MOTION))
    now = _vote(0, EARLIER) + _vote(1, AMENDMENT) + _vote(2, MOTION)
    settled, table = vote_ids.settle(table, now)
    assert _ids(settled) == {f"{ITEM}:0": "m1,m2,m3", f"{ITEM}:1": "m1,m2,m3,m4", f"{ITEM}:2": "m1,m4,m5"}


def test_a_vote_read_with_its_sides_corrected_keeps_its_id():
    """Barnet, 13 December 2026: the same vote with For and Against read the other way round."""
    _, table = vote_ids.settle([], _vote(0, OTHERS) + _vote(1, AMENDMENT))
    corrected = {"for": AMENDMENT["against"], "against": AMENDMENT["for"]}
    settled, _ = vote_ids.settle(table, _vote(0, OTHERS) + _vote(1, corrected))
    assert _ids(settled) == {f"{ITEM}:0": "m7,m8", f"{ITEM}:1": "m4,m5,m6"}


def test_a_vote_left_out_and_read_again_takes_its_id_back_and_no_id_is_given_twice():
    _, table = vote_ids.settle([], _vote(0, AMENDMENT) + _vote(1, MOTION))
    settled, table = vote_ids.settle(table, _vote(0, MOTION))                 # the amendment is left out now
    assert _ids(settled) == {f"{ITEM}:1": "m1,m2,m3,m4"}
    settled, table = vote_ids.settle(table, _vote(0, OTHERS) + _vote(1, MOTION))
    assert _ids(settled) == {f"{ITEM}:2": "m7,m8", f"{ITEM}:1": "m1,m2,m3,m4"}   # not :0, the amendment's
    settled, _ = vote_ids.settle(table, _vote(0, AMENDMENT) + _vote(1, OTHERS) + _vote(2, MOTION))
    assert _ids(settled) == {f"{ITEM}:0": "m1,m2,m3", f"{ITEM}:2": "m7,m8", f"{ITEM}:1": "m1,m2,m3,m4"}


def test_votes_on_other_items_and_names_matched_to_no_member_are_kept_apart():
    other = "E06000043:9562:75780"
    unmatched = [{**r, "member_id": ""} for r in _vote(0, OTHERS, other)]
    _, table = vote_ids.settle([], _vote(0, AMENDMENT) + unmatched)
    settled, _ = vote_ids.settle(table, unmatched + _vote(0, EARLIER) + _vote(1, AMENDMENT))
    assert {r["vote_id"] for r in settled if r["item_id"] == other} == {f"{other}:0"}
    assert _ids([r for r in settled if r["item_id"] == ITEM]) == {f"{ITEM}:1": "m1,m4,m5", f"{ITEM}:0": "m1,m2,m3"}


def test_the_first_settling_starts_from_the_votes_already_stored(tmp_path):
    """No id changes when a council is first read with this: its stored votes are its earlier ones."""
    store.parquet.write(tmp_path, "votes", "E06000043", [
        {**r, "meeting_id": "E06000043:9562", "gss": "E06000043", "date": None, "year": 2024, "question": "",
         "outcome": "", "excerpt": ""} for r in _vote(0, AMENDMENT) + _vote(1, MOTION)])
    known = vote_ids.known(tmp_path, "E06000043")
    assert sorted(e["vote_id"] for e in known) == [f"{ITEM}:0", f"{ITEM}:1"]
    settled, table = vote_ids.settle(known, _vote(0, EARLIER) + _vote(1, AMENDMENT) + _vote(2, MOTION))
    assert _ids(settled)[f"{ITEM}:0"] == "m1,m2,m3"
    store.parquet.write(tmp_path, "vote_ids", "E06000043", table)
    assert vote_ids.known(tmp_path, "E06000043") == table
