"""scripts/compare_votes.py: named votes before and after ``councils parse``, for the owner after a parser fix (the
research plan of 8 December 2026, K6; docs/OPERATIONS.md, "After a parser fix")."""

import importlib.util
from datetime import date
from pathlib import Path

from councils.store import parquet

ROOT = Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location("compare_votes", ROOT / "scripts" / "compare_votes.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _row(vote_id: str, member_id: str, name: str, side: str, outcome: str = "") -> dict:
    item = vote_id.rsplit(":", 1)[0]
    return {"vote_id": vote_id, "item_id": item, "meeting_id": item.split(":")[1], "gss": vote_id.split(":")[0],
            "date": date(2025, 2, 26), "year": 2025, "question": "", "outcome": outcome, "member_id": member_id,
            "name": name, "vote": side, "excerpt": ""}


def test_it_says_what_changed_and_which_hidden_votes_can_be_shown_again(tmp_path, capsys):
    before, after = tmp_path / "before", tmp_path / "parquet"
    g = "E08000003"
    parquet.write(before, "votes", g, [
        _row(f"{g}:1:2:0", "A Ali", "Ali", "against"), _row(f"{g}:1:2:0", "B Bell", "Bell", "for"),   # sides swapped
        _row(f"{g}:1:3:0", "A Ali", "Ali", "for"), _row(f"{g}:1:3:0", "B Bell", "Bell", "against"),   # the same
        _row(f"{g}:1:4:0", "A Ali", "Ali", "for"), _row(f"{g}:1:4:0", "A Ali", "A Ali", "for")])      # refused now
    parquet.write(after, "votes", g, [
        _row(f"{g}:1:2:0", "A Ali", "Ali", "for"), _row(f"{g}:1:2:0", "B Bell", "Bell", "against"),
        _row(f"{g}:1:3:0", "A Ali", "Ali", "for"), _row(f"{g}:1:3:0", "B Bell", "Bell", "against")])
    parquet.write(after, "refused", g, [{"item_id": f"{g}:1:4", "meeting_id": "1", "gss": g, "date": date(2025, 2, 26),
                                         "year": 2025, "block": 0, "excerpt": "",
                                         "reason": "one member twice on one side: Ali and A Ali"}])
    hidden = tmp_path / "hidden.txt"
    hidden.write_text(f"/votes/{g}:1:2:0  hidden since 2026-12-08\n    note\n/votes/{g}:1:3:0  hidden since "
                      f"2026-12-08\n    note\n/votes/{g}:1:4:0  hidden since 2026-12-08\n    note\n")
    assert _script().main([str(before / "votes"), str(after / "votes"), "--hidden", str(hidden), "--list"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("3 votes before, 2 after: 1 same, 1 changed, 0 new, 1 gone")
    assert "     1  one member twice on one side" in out
    assert (f"  {g}:1:2:0: changed (for 1 against 1 abstain 0 -> for 1 against 1 abstain 0); after checking it "
            f"against the minutes:\n    docker compose run --rm -T app councils unhide /votes/{g}:1:2:0") in out
    assert f"  {g}:1:3:0: same (read as before: keep it hidden)" in out
    assert f"  {g}:1:4:0: gone (left out now" in out
    assert f"{g}:1:2:0\tchanged\n  for: -['Bell=B Bell'] +['Ali=A Ali']" in out
    assert "0 votes with their result read differently\n" in out


def test_a_result_read_differently_is_counted_and_listed(tmp_path, capsys):
    """K7: the sides the same, the result now said as the minutes say it (a casting vote; which of a motion and an
    amendment was carried)."""
    before, after = tmp_path / "before", tmp_path / "parquet"
    g = "S12000014"
    parquet.write(before, "votes", g, [_row(f"{g}:1:2:0", "A Ali", "Ali", "for", "carried"),
                                       _row(f"{g}:1:2:0", "B Bell", "Bell", "against", "carried")])
    parquet.write(after, "votes", g, [_row(f"{g}:1:2:0", "A Ali", "Ali", "for", "amendment carried"),
                                      _row(f"{g}:1:2:0", "B Bell", "Bell", "against", "amendment carried")])
    assert _script().main([str(before / "votes"), str(after / "votes"), "--list"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("1 votes before, 1 after: 1 same, 0 changed, 0 new, 0 gone\n"
                          "1 votes with their result read differently: 1 “carried” -> “amendment carried”")
    assert f"{g}:1:2:0\tsame\n  result: “carried” -> “amendment carried”" in out
