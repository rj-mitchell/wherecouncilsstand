"""Why stored meetings have no minutes text: ``councils gaps`` (docs/OPERATIONS.md, "Why meetings have no minutes").

A council is rated "partial" on the councils page when under 70% of its meetings have minutes text (api/data.py).
This says why, meeting by meeting, from the store and the cache alone: nothing is asked of any council's site.

Each stored meeting with no minutes text has one cause:

* ``cancelled``: its stored status says it was cancelled, postponed or withdrawn, so there are no minutes to find;
* ``not_yet``: it is newer than ``[modgov] refetch_days`` (120), so its minutes may not be approved yet;
* ``refused``: a minutes document was found for it, but the site refused to serve documents to the crawler;
* ``scanned``: its minutes document was fetched and held under 200 characters of text, and OCR gave none
  (decision 40);
* ``no_document``: no minutes document was found for it, on its own page or a later agenda;
* ``unknown``: the store and the cache can't tell (a request that failed, a document that isn't a PDF).

A meeting with no minutes may still be read from its published decisions (decision 42): ``with_decisions`` counts
those, whatever their cause. They are still without minutes, and still counted under their cause.

The last four are recorded on the meeting when it is loaded (``minutes_gap`` in the meetings table: ingest.py for
Modern.gov, and the CMIS, CoINS and own-website readers). A council's file written before 29 November 2026 has no
such column. For those, a Modern.gov meeting's cause is worked out again where the store and the cache hold enough:
no document on the following agendas is ``no_document``, and a cached document with no text is ``scanned``. A
document that was found and isn't in the cache was refused or failed, and nothing kept says which, so it is
``unknown``; so is every such meeting on the other systems. The next update writes each council's meetings again,
with the cause.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from typing import Any

from councils import store
from councils.config import Settings
from councils.registry import councils
from councils.sources import documents, modgov

CAUSES = ("not_yet", "cancelled", "refused", "scanned", "no_document", "unknown")
RECORDED = ("refused", "scanned", "no_document")      # what a load writes in a meeting's ``minutes_gap``
# causes that work could change: the others come by themselves, or never
TO_GAIN = ("refused", "scanned", "no_document", "unknown")
_CANCELLED = documents.NOT_HELD       # "Cancelled", "Postponed", "Moved; moved to 19 June", "Withdrawn"


def cause(m: dict[str, Any], later: list[dict[str, Any]], system: str, cache, today: date, refetch_days: int) -> str:
    """Why one stored meeting has no minutes text. ``later`` is its committee's following meetings, nearest first;
    ``cache`` the council's folder of cached Modern.gov responses."""
    if _CANCELLED.search(m.get("status") or ""):
        return "cancelled"
    if (today - m["date"]).days < refetch_days:
        return "not_yet"
    if "minutes_gap" in m:
        return m["minutes_gap"] if m["minutes_gap"] in RECORDED else "unknown"
    # stored before causes were recorded: what the store and the cache can still tell
    if system == "modgov" and not m.get("minutes_document"):
        doc = documents.choose(m["date"], later)
        if doc is None:
            return "no_document"
        path = modgov.document_path(cache, doc["url"])
        if path.exists() and len(documents.pdf_text(path.read_bytes())) < 200:
            return "scanned"
    return "unknown"


def council(settings: Settings, gss: str, today: date) -> dict[str, Any] | None:
    """One council's line: its meetings, those without minutes text, and how many have each cause. None if nothing
    is stored for it."""
    meetings = store.parquet.read(settings.parquet_dir, "meetings", gss)
    if not meetings:
        return None
    known = councils().get(gss)
    refetch_days = int(settings.modgov.get("refetch_days", 120))
    by_committee: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for m in meetings:
        by_committee[m["committee_id"]].append(m)
    counts: Counter[str] = Counter()
    with_decisions = 0
    for ms in by_committee.values():
        ms.sort(key=lambda m: m["date"])      # as the load orders them when it looks for each meeting's document
        for n, m in enumerate(ms):
            if not m["items_with_minutes"]:
                with_decisions += bool(m.get("items_with_decisions"))
                counts[cause(m, ms[n + 1:], known.system if known else "", settings.raw_dir / "modgov" / gss,
                             today, refetch_days)] += 1
    return {"gss": gss, "name": known.name if known else meetings[0].get("council") or gss,
            "meetings": len(meetings), "without_minutes": sum(counts.values()),
            **{c: counts[c] for c in CAUSES}, "to_gain": sum(counts[c] for c in TO_GAIN),
            "with_decisions": with_decisions, "recorded": "minutes_gap" in meetings[0]}


def report(settings: Settings, codes: list[str] | None = None, today: date | None = None
           ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """(a line for each council, the totals) for the councils named, or every council loaded and shown on the site.
    The councils with the most meetings to gain come first."""
    today = today or date.today()
    if codes is None:
        codes = sorted(p.stem for p in (settings.parquet_dir / "meetings").glob("*.parquet")
                       if p.stem not in councils() or not councils()[p.stem].withheld)
    lines = [line for gss in codes if (line := council(settings, gss, today))]
    lines.sort(key=lambda r: (-r["to_gain"], -r["without_minutes"], r["name"]))
    totals: dict[str, Any] = {"councils": len(lines)}
    for key in ("meetings", "without_minutes", *CAUSES, "to_gain", "with_decisions"):
        totals[key] = sum(r[key] for r in lines)
    before = [r["gss"] for r in lines if not r["recorded"]]
    if before:
        totals["not_recorded"] = before
        totals["note"] = (f"{len(before)} of these councils were last loaded before causes were recorded with each "
                          "meeting. For them a document that was found and is not in the cache counts as unknown: "
                          "nothing kept says whether it was refused. The next update records the cause.")
    return lines, totals
