"""A named vote keeps its id (docs/DECISIONS.md, 84).

A vote's id is its agenda item's id and a number, ``E06000043:9562:75779:1``. The reader numbers the votes it finds
on an item in order (``votes.Vote.block``), so a parser that learns to read one more table on an item would number
the votes after it one higher, and the address a reader saved, a briefing cited, or a caution, a hiding or a
statement was filed under would show a different vote. So the number is settled here, against every vote the
council's item has had, before the votes are stored:

* the votes read now are matched in order to the item's earlier ones, by who voted and how (the members, or the names
  where no member matched, and their sides). A pair must share at least half its voters; of the ways to pair the two
  lists in order, the one closest overall is taken, so two votes with the same voters (an amendment, then the motion)
  keep their order, and a vote read differently now (its sides corrected) is still the same vote;
* a vote matched keeps its number; one not matched takes the next number never used on the item;
* the table ``vote_ids`` keeps every vote the council's items have had, even one no longer read (left out by a later
  guard), so a vote that comes back takes its number again, and no number is ever given to two votes.

The first time a council is read with this, its stored votes are its earlier ones, so no id changes.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from councils import store

# the least share of the voters two readings must have in common to be one vote
MIN_SHARED = 0.5


def _block(vote_id: str) -> int:
    return int(vote_id.rsplit(":", 1)[1])


def _voters(rows: Iterable[dict[str, Any]]) -> list[list[str]]:
    return sorted({(r.get("member_id") or "name:" + (r.get("name") or "").strip().lower(), r.get("vote") or "")
                   for r in rows})


def known(root: Path, gss: str) -> list[dict[str, Any]]:
    """Every vote the council's items have had: the ``vote_ids`` table, or, before there is one, its stored votes."""
    kept = store.parquet.read(root, "vote_ids", gss)
    if kept or store.parquet.path(root, "vote_ids", gss).exists():
        return kept
    by_id: dict[str, list[dict]] = defaultdict(list)
    for r in store.parquet.read(root, "votes", gss):
        by_id[r["vote_id"]].append(r)
    return [{"vote_id": vid, "item_id": rows[0]["item_id"], "position": _block(vid),
             "voters": json.dumps(_voters(rows))} for vid, rows in by_id.items()]


def _likeness(a: list[list[str]], b: list[list[str]]) -> float | None:
    """How alike two readings are (0 to 1), or None if they share less than half their voters."""
    who_a, who_b = {k for k, _ in a}, {k for k, _ in b}
    if not who_a or not who_b:
        return None
    shared = len(who_a & who_b) / len(who_a | who_b)
    if shared < MIN_SHARED:
        return None
    pa, pb = {tuple(p) for p in a}, {tuple(p) for p in b}
    return (shared + len(pa & pb) / len(pa | pb)) / 2


def _pair(before: list[list[list[str]]], now: list[list[list[str]]]) -> dict[int, int]:
    """The pairing of the two lists, in order, whose likeness adds up to most: {index in now: index in before}."""
    n, m = len(before), len(now)
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            options = [best[i + 1][j], best[i][j + 1]]
            if (like := _likeness(before[i], now[j])) is not None:
                options.append(like + best[i + 1][j + 1])
            best[i][j] = max(options)
    out, i, j = {}, 0, 0
    while i < n and j < m:
        like = _likeness(before[i], now[j])
        if like is not None and abs(best[i][j] - (like + best[i + 1][j + 1])) < 1e-9:
            out[j] = i
            i, j = i + 1, j + 1
        elif abs(best[i][j] - best[i + 1][j]) < 1e-9:
            i += 1
        else:
            j += 1
    return out


def settle(earlier: list[dict[str, Any]], rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict]]:
    """The vote rows with each vote's id settled, and the ``vote_ids`` table to keep. ``rows`` carry the ids the
    reader gave (the item's id and the vote's place on it); ``earlier`` is ``known``."""
    found: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        found[r["item_id"]][r["vote_id"]].append(r)
    had: dict[str, list[dict]] = defaultdict(list)
    for e in earlier:
        had[e["item_id"]].append(e)
    renamed: dict[str, str] = {}
    table = {e["vote_id"]: dict(e) for e in earlier}
    for item_id, votes_now in found.items():
        now_ids = sorted(votes_now, key=_block)
        before = sorted(had.get(item_id, []), key=lambda e: (e["position"], _block(e["vote_id"])))
        now_voters = [_voters(votes_now[v]) for v in now_ids]
        pairs = _pair([json.loads(e["voters"]) for e in before], now_voters)
        free = 1 + max((_block(e["vote_id"]) for e in before), default=-1)
        for j, vid in enumerate(now_ids):
            if j in pairs:
                settled = before[pairs[j]]["vote_id"]
            else:
                settled, free = f"{item_id}:{free}", free + 1
            renamed[vid] = settled
            table[settled] = {"vote_id": settled, "item_id": item_id, "position": _block(vid),
                              "voters": json.dumps(now_voters[j])}
    out = [{**r, "vote_id": renamed[r["vote_id"]]} for r in rows]
    return out, sorted(table.values(), key=lambda e: (e["item_id"], _block(e["vote_id"])))
