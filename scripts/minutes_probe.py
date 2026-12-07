"""What the store and the cache hold for one council's meetings without minutes, or minutes without named votes: for
the maintainer, to see why ``councils gaps`` counts what it counts, or why named votes stop (the charity's plan of
7 December 2026, Batch 1, item 5). Reads only the data folder; asks nothing of any council's site. The image doesn't
hold the scripts, so their folder is given to the container (docs/OPERATIONS.md):

    docker compose run --rm --no-deps -T -v /opt/wherecouncilsstand/scripts:/app/scripts:ro app \
      python scripts/minutes_probe.py agendas W06000018 --limit 3
    docker compose run --rm --no-deps -T -v /opt/wherecouncilsstand/scripts:/app/scripts:ro app \
      python scripts/minutes_probe.py votes E08000025 --since 2022-04-01 > /tmp/birmingham-votes.jsonl

``agendas`` (Modern.gov only): for the council's stored meetings with no minutes, newest first, the cached agenda of
the committee's next meeting, item by item: its title, whether the reader takes it for a minutes item, the documents
attached and whether any item has a published decision. That is where a minutes document is looked for
(sources/documents.py, ``choose``), so it shows why none was found.

``votes``: passages of stored minutes since a date that announce a recorded vote ("recorded vote", "roll call",
"voting was as follows", a side's heading) in an item where no named vote was read, with the text that follows the
announcement, as the parser saw it (parse/votes.py). Minutes text is the council's own, and may name members of the
public: what this prints is for the maintainer's eyes, never for a fixture as it stands (scripts/check_names.py).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date

from councils import store
from councils.config import load_settings
from councils.registry import get
from councils.sources import documents, modgov
from councils.sources.meeting import FOLLOWING_MINUTES, HELD_ON, MINUTES_ITEM

ANNOUNCED = re.compile(r"recorded vote|named vote|roll[- ]call|voting (?:was|were) as follows|voted as follows|"
                       r"\b(?:for|against) the (?:motion|amendment|recommendations?)\b", re.I)


def agendas(gss: str, limit: int) -> None:
    s = load_settings()
    meetings = store.parquet.read(s.parquet_dir, "meetings", gss)
    by_committee: dict[int, list[dict]] = {}
    for m in sorted(meetings, key=lambda m: m["date"]):
        by_committee.setdefault(m["committee_id"], []).append(m)
    shown = 0
    for m in sorted(meetings, key=lambda m: m["date"], reverse=True):
        if m["items_with_minutes"] or (date.today() - m["date"]).days < 120 or shown >= limit:
            continue
        shown += 1
        ms = by_committee[m["committee_id"]]
        later = ms[ms.index(m) + 1:]
        print(f"== {m['date']} {m['committee_title']} ({m['meeting_id']}): gap {m.get('minutes_gap')!r}, "
              f"chosen {documents.choose(m['date'], later)}")
        for nxt in later[:1]:
            root = modgov.cached_meeting(s.raw_dir, gss, int(nxt["meeting_id"].split(":")[1]))
            if root is None:
                print(f"   next meeting {nxt['meeting_id']}: not in the cache")
                continue
            print(f"   next meeting {nxt['date']} ({nxt['meeting_id']}), earlier_minutes {nxt.get('earlier_minutes')!r}")
            for it in root.iterfind("agendaitems/agendaitem"):
                title = (it.findtext("agendaitemtitle") or "").strip()
                docs = [(d.findtext("title") or "").strip() for d in it.iterfind("linkeddocuments/linkeddoc")]
                mark = "MINUTES" if MINUTES_ITEM.search(title) else "following" if FOLLOWING_MINUTES.search(title) \
                    else "held on" if HELD_ON.search(title) else ""
                decided = "decision" if (it.findtext("decisionnonemptyhtmlbody") or "").strip() else ""
                print(f"   {mark:9} {decided:8} {title[:90]!r} {docs}")


def votes(gss: str, since: date, width: int) -> None:
    s = load_settings()
    items = store.parquet.read(s.parquet_dir, "items", gss)
    voted = {r["item_id"] for r in store.parquet.read(s.parquet_dir, "votes", gss)}
    found = 0
    for it in sorted(items, key=lambda i: i["date"]):
        if it["date"] < since or it["item_id"] in voted or not it.get("minutes_text"):
            continue
        for match in ANNOUNCED.finditer(it["minutes_text"]):
            found += 1
            print(json.dumps({"item_id": it["item_id"], "date": str(it["date"]), "title": it["title"],
                              "source": it.get("minutes_source"),
                              "text": it["minutes_text"][max(0, match.start() - 200):match.start() + width]},
                             ensure_ascii=False))
            break
    print(f"{found} items since {since} announce a vote and have no named vote read", file=sys.stderr)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="what", required=True)
    a = sub.add_parser("agendas")
    a.add_argument("council")
    a.add_argument("--limit", type=int, default=3)
    v = sub.add_parser("votes")
    v.add_argument("council")
    v.add_argument("--since", type=date.fromisoformat, default=date(2022, 4, 1))
    v.add_argument("--width", type=int, default=1500)
    args = p.parse_args()
    gss = get(args.council).gss
    if args.what == "agendas":
        agendas(gss, args.limit)
    else:
        votes(gss, args.since, args.width)


if __name__ == "__main__":
    main()
