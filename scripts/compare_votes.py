"""Named votes before and after ``councils parse``, compared: for the owner, after a change to the vote parser (the
research plan of 8 December 2026, K6; docs/OPERATIONS.md, "After a parser fix"). Reads only the two copies of the
store's ``votes`` folder (one council per file) and, where given, the ``refused`` folder and the output of
``councils hidden``. Changes nothing. The image doesn't hold the scripts, so their folder is given to the container:

    docker compose run --rm -T app councils hidden > /opt/wherecouncilsstand/deploy/hidden-before.txt
    docker compose run --rm --no-deps -T -v /opt/wherecouncilsstand/scripts:/app/scripts:ro \
      -v /opt/wherecouncilsstand/deploy:/deploy:ro app \
      python scripts/compare_votes.py /data/votes-before /data/parquet/votes --hidden /deploy/hidden-before.txt

It prints how many votes are the same, changed (a councillor on another side, added or gone), new (not in the copy
before) and gone (left out now: refused, or not read), council by council; the reasons votes are left out now (from
``refused``); and each hidden vote: what became of it, with the command to show it again where it now reads
differently. A hidden vote shown again is one the owner has looked at on its page (as the admin sees it) against
the minutes. ``--list`` prints every changed, new and gone vote, one per line, with each side's names before and
after. Results are compared too (K7): a vote whose sides are the same but whose result as read changed ("carried"
-> "motion carried"; "" -> "lost on the casting vote") is counted apart and, with ``--list``, listed with both.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq

SIDES = ("for", "against", "abstain")


def votes(folder: Path) -> dict[str, dict[str, list[str]]]:
    """Each vote's sides: the names as the minutes write them, with the member each was matched to."""
    out: dict[str, dict[str, list[str]]] = defaultdict(lambda: {s: [] for s in SIDES})
    for f in sorted(Path(folder).glob("*.parquet")):
        for r in pq.read_table(f, columns=["vote_id", "member_id", "name", "vote"]).to_pylist():
            out[r["vote_id"]][r["vote"]].append(f"{r['name']}={r['member_id'] or '?'}")
    return {k: {s: sorted(v[s]) for s in SIDES} for k, v in out.items()}


def results(folder: Path) -> dict[str, str]:
    """Each vote's result as read from the minutes (the store's ``outcome``), "" where none was."""
    out: dict[str, str] = {}
    for f in sorted(Path(folder).glob("*.parquet")):
        for r in pq.read_table(f, columns=["vote_id", "outcome"]).to_pylist():
            out[r["vote_id"]] = r["outcome"] or ""
    return out


def hidden_votes(text: str) -> list[str]:
    """The vote ids in what ``councils hidden`` printed ("/votes/<id>  hidden since ...")."""
    return re.findall(r"/votes/([^\s/]+)", text)


def counts(v: dict[str, list[str]]) -> str:
    return " ".join(f"{s} {len(v[s])}" for s in SIDES)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("before", type=Path, help="the votes folder copied before councils parse")
    ap.add_argument("after", type=Path, help="the votes folder now (/data/parquet/votes)")
    ap.add_argument("--refused", type=Path, default=None,
                    help="the refused folder now (default: beside the votes folder)")
    ap.add_argument("--hidden", type=Path, default=None, help="what councils hidden printed ('-' for standard input)")
    ap.add_argument("--list", action="store_true", help="every changed, new and gone vote, with its sides")
    a = ap.parse_args(argv)
    old, new = votes(a.before), votes(a.after)
    status: dict[str, str] = {}
    for vid in old.keys() | new.keys():
        status[vid] = "new" if vid not in old else "gone" if vid not in new else \
            "same" if old[vid] == new[vid] else "changed"
    total = Counter(status.values())
    print(f"{len(old)} votes before, {len(new)} after: " + ", ".join(f"{total[k]} {k}" for k in
                                                                       ("same", "changed", "new", "gone")))
    was, now = results(a.before), results(a.after)
    moved = {vid for vid, st in status.items() if st in ("same", "changed") and was.get(vid, "") != now.get(vid, "")}
    kinds = Counter((was.get(vid, ""), now.get(vid, "")) for vid in moved)
    print(f"{len(moved)} votes with their result read differently" + (": " if moved else "") +
          ", ".join(f"{n} “{a or 'none'}” -> “{b or 'none'}”" for (a, b), n in kinds.most_common()))
    by_council: dict[str, Counter] = defaultdict(Counter)
    for vid, st in status.items():
        by_council[vid.split(":")[0]][st] += 1
    print("\nCouncils with any vote changed, new or gone (gss: changed, new, gone):")
    for gss, c in sorted(by_council.items(), key=lambda kv: -(kv[1]["changed"] + kv[1]["new"] + kv[1]["gone"])):
        if c["changed"] or c["new"] or c["gone"]:
            print(f"  {gss}: {c['changed']}, {c['new']}, {c['gone']}")
    refused = a.refused or a.after.parent / "refused"
    if refused.is_dir():
        reasons: Counter = Counter()
        for f in refused.glob("*.parquet"):
            for r in pq.read_table(f, columns=["reason"]).to_pylist():
                reasons[re.split(r"[:“]", r["reason"] or "")[0].strip() or "(no reason)"] += 1
        print(f"\n{sum(reasons.values())} votes left out now, by reason:")
        for why, n in reasons.most_common():
            print(f"  {n:6}  {why}")
    if a.hidden:
        text = sys.stdin.read() if str(a.hidden) == "-" else a.hidden.read_text(encoding="utf-8")
        ids = hidden_votes(text)
        print(f"\n{len(ids)} hidden votes:")
        for vid in ids:
            st = status.get(vid, "not in either copy")
            line = f"  {vid}: {st}"
            if st == "changed":
                line += f" ({counts(old[vid])} -> {counts(new[vid])}); after checking it against the minutes:\n" \
                        f"    docker compose run --rm -T app councils unhide /votes/{vid}"
            elif st == "gone":
                line += " (left out now: its page is gone, and it can stay hidden)"
            elif st == "same":
                line += " (read as before: keep it hidden)"
            print(line)
    if a.list:
        print("\nEvery vote changed, new or gone, or with its result read differently:")
        for vid in sorted(k for k, st in status.items() if st != "same" or k in moved):
            print(f"{vid}\t{status[vid]}")
            for s in SIDES:
                before, after = (old.get(vid) or {}).get(s, []), (new.get(vid) or {}).get(s, [])
                if before != after:
                    print(f"  {s}: -{sorted(set(before) - set(after))} +{sorted(set(after) - set(before))}")
            if vid in moved:
                print(f"  result: “{was.get(vid) or 'none'}” -> “{now.get(vid) or 'none'}”")
    return 0


if __name__ == "__main__":
    sys.exit(main())
