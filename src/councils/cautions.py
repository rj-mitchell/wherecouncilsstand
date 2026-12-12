"""Named votes shown behind a health warning (docs/DECISIONS.md, 81).

A named vote the parser has read slightly wrong (a count one off the minutes' own total, one name split in two or two
run together) is not hidden: its page shows a warning in place of its names and counts, which the reader can click
through, and every list that links to it marks it "may be misread". The warning is the same for every such vote:
no page says what is wrong with one. A vote that can't be salvaged (its sides swapped, its columns misread, most of
its names missing) is hidden instead, with `councils hide` (src/councils/replies.py), which this does not touch.

The owner cautions a vote with `councils caution`, and the table is the state database's ``cautions``
(src/councils/state.py): the vote's id, when, and a note for the owner that is never shown. It is kept by the vote's
id, apart from the store, so a caution outlives `councils parse` and the nightly update, and a vote that a parse
takes away and a later one brings back is cautioned again. The pages ask for it on each request, as they ask what
is hidden, so a caution, and taking one off, show at once; nothing the site keeps of a council's pages
(api/data.py) is made from it. A cautioned vote stays a source of briefings, as it was before.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any
from urllib.parse import unquote, urlsplit

import pyarrow.parquet as pq
from wts_core.ports import SYSTEM_CLOCK, Clock
from wts_core.state import StateDB, iso

from councils import store
from councils.config import Settings

# What a cautioned vote's page says, in place of its names and counts until the reader asks for them (vote.tsx and
# api/plaintext.py say the same; tests/test_cautions.py checks that they do)
TITLE = "This vote may be misread"
WARNING = ("We may have read this vote wrongly from the council’s minutes. The names or counts below may not match "
           "the minutes exactly. Check the minutes before relying on it.")
SHOW = "Show the vote"
# beside a cautioned vote wherever a list links to it
MARK = "may be misread"

# a named vote's id: its council's code (a letter and eight digits), then the rest of it
_VOTE_ID = re.compile(r"^[A-Za-z]\d{8}:\S+$")


def vote_id(typed: str) -> str:
    """A named vote's id, from the vote's address as a reader would copy it (a full address or a path, with or without
    a slash on the end) or the id alone, with the council's code in capitals, as the store has it. A ValueError for
    anything else."""
    a = unquote((typed or "").strip())
    if "://" in a:
        a = urlsplit(a).path
    elif "/" in a and not a.startswith("/") and "." in a.split("/", 1)[0]:     # wherecouncilsstand.com/votes/…
        a = "/" + a.split("/", 1)[1]
    a = a.strip("/")
    if a.startswith("votes/"):
        a = a.removeprefix("votes/")
    if "/" in a or not _VOTE_ID.match(a):
        raise ValueError(f"{typed!r} is not a named vote: give its address, such as /votes/E08000016:5021:71234:0, "
                         "or its id")
    gss, _, rest = a.partition(":")
    return f"{gss.upper()}:{rest}"


def path(vote: str) -> str:
    return f"/votes/{vote}"


def add(db: StateDB, votes: Iterable[str], note: str | None = None,
        clock: Clock = SYSTEM_CLOCK) -> dict[str, bool]:
    """Caution each vote (ids, as ``vote_id`` gives them), and say of each whether it is new (False: it was cautioned
    already, and keeps the day it was first cautioned; a note given replaces its note)."""
    out: dict[str, bool] = {}
    with db.connect() as con:
        for v in votes:
            there = con.execute("SELECT 1 FROM cautions WHERE vote_id = ?", (v,)).fetchone() is not None
            if there:
                if note:
                    con.execute("UPDATE cautions SET note = ? WHERE vote_id = ?", (note, v))
            else:
                con.execute("INSERT INTO cautions (vote_id, at, note) VALUES (?, ?, ?)", (v, iso(clock), note or None))
            out[v] = not there
    return out


def remove(db: StateDB, votes: Iterable[str]) -> dict[str, bool]:
    """Take the caution off each vote, and say of each whether it had one."""
    with db.connect() as con:
        return {v: con.execute("DELETE FROM cautions WHERE vote_id = ?", (v,)).rowcount > 0 for v in votes}


def listing(db: StateDB) -> list[dict[str, Any]]:
    """Every cautioned vote, the longest cautioned first: its id, when, and the owner's note."""
    with db.connect() as con:
        return [dict(r) for r in con.execute("SELECT vote_id, at, note FROM cautions ORDER BY at, vote_id")]


def cautioned(db: StateDB) -> frozenset[str]:
    """The ids of every cautioned vote: asked on each request, as what is hidden is (api/app.py)."""
    with db.connect() as con:
        return frozenset(r["vote_id"] for r in con.execute("SELECT vote_id FROM cautions"))


def missing(settings: Settings, votes: Iterable[str]) -> set[str]:
    """Those of the votes that the site has no page for now: not in their council's stored named votes (or the
    council isn't one the site shows). Read from each council's file of votes, its ids alone."""
    from councils.registry import councils

    known = councils()
    by_council: dict[str, list[str]] = {}
    for v in votes:
        by_council.setdefault(v.split(":", 1)[0], []).append(v)
    out: set[str] = set()
    for gss, ids in by_council.items():
        file = store.parquet.path(settings.parquet_dir, "votes", gss)
        if gss not in known or known[gss].withheld or not file.exists():
            out.update(ids)
            continue
        stored = set(pq.read_table(file, columns=["vote_id"]).column("vote_id").to_pylist())
        out.update(v for v in ids if v not in stored)
    return out


# What the pages and the API give: each cautioned vote with "caution": true, and every other as it was


def marked(votes: list[dict[str, Any]], now: frozenset[str]) -> list[dict[str, Any]]:
    """A list of named votes, each cautioned one with ``"caution": True`` (a copy: the list kept for a council's
    pages is never changed)."""
    if not now or not any(v.get("vote_id") in now for v in votes):
        return votes
    return [{**v, "caution": True} if v.get("vote_id") in now else v for v in votes]


def marked_vote(v: Mapping[str, Any], now: frozenset[str]) -> dict[str, Any]:
    """A vote's page, as the API gives it: the vote itself, and the votes it links to (on the same item, at the same
    meeting, and the ones before and after it), each marked if cautioned."""
    out = dict(v)
    if not now:
        return out
    if out.get("vote_id") in now:
        out["caution"] = True
    for key in ("siblings", "same_meeting"):
        if out.get(key):
            out[key] = marked(out[key], now)
    for key in ("earlier", "later"):
        if out.get(key) and out[key].get("vote_id") in now:
            out[key] = {**out[key], "caution": True}
    return out
