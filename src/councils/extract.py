"""Read named votes and declarations of interest from a council's stored minutes, and store them.

Names are matched first to the members recorded at the meeting, then, because some councils' older attendance lists
are incomplete, to anyone recorded at the council's meetings within a year either side.

Minutes read by OCR from a scanned document (an item whose ``minutes_source`` is "scan") are held to a stricter rule
(decision 40): a named vote is kept only where every name on it is a member's and any count the minutes print equals
the names read. Anything else leaves the whole vote out: a misread name must not put a councillor on the wrong side.

Every named vote read from minutes text, scanned or not, then passes one guard before it is stored (the research plan
of 8 December 2026, K2; ``votes.refusal``): any count of a side the minutes print beside it, wherever it is printed,
must equal the names read on that side, and no member may be on one side twice, as two names matched to one member
would be. A vote that fails, and every vote the reader found and left out, is stored in the ``refused`` table with
why, which the status page counts.

Each vote then keeps the id it had before, wherever the reader now places it on its item (vote_ids.py; decision 84).
"""

from __future__ import annotations

import json
import re
from collections import defaultdict

from councils import store, vote_ids
from councils.config import Settings
from councils.parse import declarations, divisions, redact, votes
from councils.parse.votes import Member
from councils.sources.documents import SCAN

# Roles in Modern.gov attendance lists that aren't elected councillors: staff, members of the public, guests, and
# co-opted or independent members.
NOT_MEMBERS = re.compile(r"officer|public|guest|invitee|observer|secretary|clerk|administrator|staff|witness|speaker"
                         r"|co-?opt|independent member|church|representative|in attendance|spare", re.I)


def is_councillor(role: str) -> bool:
    return not NOT_MEMBERS.search(role or "")


def _pool(attendance: list[dict]) -> tuple[dict[str, list[Member]], list[tuple]]:
    present: dict[str, list[Member]] = defaultdict(list)
    everyone = []
    for a in attendance:
        # no member id: an authority's appointed member who isn't a councillor, whose name isn't kept (decision 20).
        # A member type other than Modern.gov's for members: its types for other people, and "scan", a name read by
        # OCR and found in no other record, which no vote is matched to (decision 40).
        if a["member_type"] not in ("", "U") or not is_councillor(a["role"]) or not a["member_id"]:
            continue
        m = Member(a["member_id"], a["name"], a["role"])
        everyone.append((a["date"], m))
        if a["attendance"].lower().startswith(("present", "in attendance", "attended")):
            present[a["meeting_id"]].append(m)
    return present, everyone


def _around(everyone: list[tuple], d, present: list[Member]) -> list[Member]:
    ids = {m.member_id for m in present}
    out = list(present)
    for when, m in everyone:
        if m.member_id not in ids and abs((when - d).days) <= 366:
            ids.add(m.member_id)
            out.append(m)
    return out


def _excerpt(found: list, block: int) -> str:
    return next((v.excerpt for v in found if v.block == block), "")


def run(settings: Settings, gss: str) -> dict:
    root = settings.parquet_dir
    items = store.parquet.read(root, "items", gss)
    attendance = store.parquet.read(root, "attendance", gss)
    present, everyone = _pool(attendance)
    surnames = redact.councillor_surnames({m.name for _, m in everyone})
    vote_rows, decl_rows, refused_rows = [], [], []
    dropped = 0
    for it in items:
        text = it["minutes_text"]
        if not text:
            continue
        here = present.get(it["meeting_id"], [])
        members = None
        scan = it.get("minutes_source") == SCAN     # read by OCR: read strictly, and kept under the stricter rule
        refused: list[tuple[int, str, str]] = []    # (block, why, extract) for each vote found and left out
        # A vote set out as a table is read from the table; the same names in the text have lost their columns, so a
        # table left out (its own totals disagree with it, or its layout can't be read) is not read from the text.
        tables_left_out: list[str] = []
        if it.get("vote_tables"):
            members = _around(everyone, it["date"], here)
            found = votes.parse_tables(json.loads(it["vote_tables"]), here, text=text, refused=tables_left_out,
                                       pool=members)
        else:
            found = []
        refused += [(-1, why, "") for why in tables_left_out]
        if not found and not tables_left_out:
            reasons: list[str] = []
            # a division set out as the City of London records one, read first and taken out of the text the general
            # reader reads (parse/divisions.py); the votes after it are numbered after it
            divided, rest = [], text
            if divisions.found_in(text):
                members = members or _around(everyone, it["date"], here)
                divided, rest = divisions.read(text, here, reasons, pool=members)
            first = len(reasons) + len({v.block for v in divided})
            found = divided + [votes.Vote(v.block + first, v.side, v.name, v.member_id, v.outcome, v.question,
                                          v.excerpt) for v in votes.parse(rest, here, strict=scan, refused=reasons)]
            refused += [(-1, why, "") for why in reasons]
        if any(not v.member_id for v in found):
            members = members or _around(everyone, it["date"], here)
            matcher = votes.Matcher(members)
            found = [v if v.member_id else votes.Vote(v.block, v.side, v.name, matcher.match(v.name), v.outcome,
                                                       v.question, v.excerpt) for v in found]
        if scan:
            # Every name must be a member's, the whole of it ("Agalnst Dyer" is not Councillor Dyer): one that isn't
            # leaves the whole vote out (decision 40). The counts the minutes print are checked as the vote is read.
            known = {m.member_id: m for m in members or here}
            unsure = {v.block for v in found
                      if v.member_id not in known or not votes.written_as(v.name, known[v.member_id])}
            dropped += len(unsure)
            refused += [(b, "read from a scan, and a name is not wholly a member's", _excerpt(found, b))
                        for b in sorted(unsure)]
            found = [v for v in found if v.block not in unsure]
        # The same member (or the same name) on two sides of one vote: a list was read from the wrong place, as when
        # the previous vote's abstentions start the passage, so leave the whole vote out (docs/PILOT.md).
        sides_by: dict[tuple[int, str], set[str]] = defaultdict(set)
        for v in found:
            sides_by[(v.block, v.member_id or v.name.lower())].add(v.side)
        clash = {block for (block, _), sides in sides_by.items() if len(sides) > 1}
        dropped += len(clash)
        refused += [(b, "one member on two sides", _excerpt(found, b)) for b in sorted(clash)]
        found = [v for v in found if v.block not in clash]
        # A "vote" in which most names match no member was misread from ordinary text: leave it out.
        by_block: dict[int, list] = defaultdict(list)
        for v in found:
            by_block[v.block].append(v)
        for block, vs in by_block.items():
            if sum(1 for v in vs if v.member_id) * 2 < len(vs):
                dropped += 1
                found = [v for v in found if v.block != block]
            elif why := votes.refusal(vs):
                # the guard: a count the minutes print that the names read don't make, or a member on one side twice
                # once names are matched across the year's attendance too (K2)
                dropped += 1
                refused.append((block, why, vs[0].excerpt))
                found = [v for v in found if v.block != block]
        for v in found:
            vote_rows.append({
                "vote_id": f"{it['item_id']}:{v.block}", "item_id": it["item_id"], "meeting_id": it["meeting_id"],
                "gss": gss, "date": it["date"], "year": it["year"], "question": v.question, "outcome": v.outcome,
                "member_id": v.member_id, "name": v.name, "vote": v.side,
                "excerpt": redact.redact(v.excerpt, surnames)[0],
            })
        for block, why, excerpt in refused:
            refused_rows.append({
                "item_id": it["item_id"], "meeting_id": it["meeting_id"], "gss": gss, "date": it["date"],
                "year": it["year"], "block": block, "reason": why,
                "excerpt": redact.redact(excerpt, surnames)[0] if excerpt else "",
            })
        for dcl in declarations.parse(text, here):
            member_id = dcl.member_id
            if not member_id:
                members = members or _around(everyone, it["date"], here)
                member_id = votes.Matcher(members).match(dcl.name)
            decl_rows.append({
                "item_id": it["item_id"], "meeting_id": it["meeting_id"], "gss": gss, "date": it["date"],
                "year": it["year"], "member_id": member_id, "name": dcl.name, "interest": dcl.interest,
                "excerpt": redact.redact(dcl.excerpt, surnames)[0],
            })
    # each vote keeps the id it had, wherever the reader now places it on its item (decision 84)
    vote_rows, ids = vote_ids.settle(vote_ids.known(root, gss), vote_rows)
    store.parquet.write(root, "vote_ids", gss, ids)
    store.parquet.write(root, "votes", gss, vote_rows)
    store.parquet.write(root, "declarations", gss, decl_rows)
    store.parquet.write(root, "refused", gss, refused_rows)
    named = len({r["vote_id"] for r in vote_rows})
    return {"gss": gss, "named_votes": named, "dropped_votes": dropped, "refused_votes": len(refused_rows),
            "vote_rows": len(vote_rows),
            "unmatched_vote_names": sum(1 for r in vote_rows if not r["member_id"]),
            "declarations": len(decl_rows), "unmatched_declarations": sum(1 for r in decl_rows if not r["member_id"])}
