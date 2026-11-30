"""The site's own part of the weekly report (``councils weekly-report``): how many bodies' records are read fully,
partly and not yet, and whose rating changed since the report before (docs/OPERATIONS.md, "Briefing statistics").

The report itself is the shared package's (``wts_core.cli.stats_commands``): the week's figures on briefings, saved as
``<year>-W<week>.md`` and ``.json`` in the reports folder. Once it has saved them, the site adds a "Coverage" section
to the page and a ``coverage`` entry to the JSON, from the directory the councils page shows (api/data.py).

What is compared with last week's is kept where the report keeps the rest: in each week's JSON, as every body's
rating when that report was written (``coverage.ratings``). So it is deleted with the report, after 13 months, by
the nightly tidy. The ratings are those of the day the report is written, not of the week it covers. So when an
earlier week's report is written again (``--week``), the coverage it held is put back as it was, and a week that
never had one says so: what the ratings were then can't be worked out afterwards.
"""

from __future__ import annotations

import contextlib
import json
from collections.abc import Callable, Iterable, Mapping
from datetime import date, timedelta
from pathlib import Path
from typing import Any

RATINGS = ("full", "partial", "not_yet")
LABELS = {"full": "Full", "partial": "Partial", "not_yet": "Not yet"}      # as the councils page calls them
AUTHORITY = "strategic_authority"
HEADING = "## Coverage"       # the section is the page's last, and is replaced whole when written again


# Which report was written

def marks(folder: Path) -> dict[str, int]:
    """Each saved report's JSON, by its week, with the file's inode: the package replaces the file whole when it
    saves a week, so the week whose inode has changed is the one just written."""
    return {p.stem: p.stat().st_ino for p in Path(folder).glob("*-W*.json")}


def written(folder: Path, before: Mapping[str, int]) -> str | None:
    """The week whose report was saved since ``before`` was taken (``2026-W48``); None if none was, or more than
    one."""
    changed = [week for week, inode in marks(folder).items() if before.get(week) != inode]
    return changed[0] if len(changed) == 1 else None


def last_whole_week(today: date) -> str:
    """The week the report covers when none is named: the one before today's, as the report's files name it."""
    year, week, _ = (today - timedelta(weeks=1)).isocalendar()
    return f"{year}-W{week:02d}"


def recorded(folder: Path) -> dict[str, dict[str, Any]]:
    """The coverage each saved report holds, by week: read before a report is written again, which replaces its
    JSON."""
    out: dict[str, dict[str, Any]] = {}
    for path in sorted(Path(folder).glob("*-W*.json")):
        with contextlib.suppress(OSError, ValueError, AttributeError):
            found = json.loads(path.read_text(encoding="utf-8")).get("coverage")
            if found and found.get("ratings"):
                out[path.stem] = found
    return out


# The coverage now, beside the report before

def coverage(rows: Iterable[Mapping[str, Any]], today: date, before: tuple[str, Mapping[str, Any]] | None
             ) -> dict[str, Any]:
    """The coverage as the directory's rows give it: how many bodies have each rating (all of them, councils, and
    the bodies listed with the strategic authorities: those, Wales's joint committees and any agreed but not yet
    created), every body's rating, and the bodies whose rating differs from the one the report
    ``before`` (its week, its coverage) recorded, each with its reasons now. A body the earlier report didn't list
    is given with no earlier rating."""
    rows = sorted(rows, key=lambda r: r["name"])
    counts = {group: dict.fromkeys(RATINGS, 0) for group in ("all", "councils", "authorities")}
    for r in rows:
        counts["all"][r["coverage"]] += 1
        counts["authorities" if r["type"] == AUTHORITY else "councils"][r["coverage"]] += 1
    earlier = before[1]["ratings"] if before else {}
    changed = [{"gss": r["gss"], "name": r["name"], "authority": r["type"] == AUTHORITY,
                "was": earlier.get(r["gss"]), "now": r["coverage"], "reasons": list(r["reasons"])}
               for r in rows if before and earlier.get(r["gss"]) != r["coverage"]]
    return {"at": today.isoformat(), "counts": counts, "compared_with": before[0] if before else None,
            "changed": changed, "ratings": {r["gss"]: r["coverage"] for r in rows}}


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def _row(name: str, counts: Mapping[str, int]) -> str:
    return f"| {name} | " + " | ".join(f"{counts[r]:,}" for r in RATINGS) + " |"


def markdown(found: Mapping[str, Any] | None) -> str:
    """The page's section. ``found`` is None for an earlier week written again that never had its coverage kept."""
    if found is None:
        return (f"{HEADING}\n\nCoverage was not recorded when this week's report was first written, and what the "
                "ratings were then cannot be worked out afterwards.\n")
    counts = found["counts"]
    lines = [HEADING, "",
             f"How fully each body's record is read, as the councils page rates it, on {_day(found['at'])}.", "",
             "| | " + " | ".join(LABELS[r] for r in RATINGS) + " |", "|---|---|---|---|",
             _row("Every body listed", counts["all"]), _row("Councils", counts["councils"]),
             # with Wales's corporate joint committees (decision 38) and authorities agreed, not yet created (39)
             _row("Strategic authorities and joint committees", counts["authorities"]), ""]
    if found["compared_with"] is None:
        lines += ["No earlier report recorded the ratings, so there is nothing to compare these with yet.", ""]
    elif not found["changed"]:
        lines += [f"No rating has changed since the report for {found['compared_with']}.", ""]
    else:
        lines += [f"### Ratings changed since the report for {found['compared_with']}", ""]
        for c in found["changed"]:
            was = LABELS[c["was"]].lower() if c["was"] else "not listed"
            lines.append(f"- {c['name']} ({c['gss']}): {was} to {LABELS[c['now']].lower()}. " + " ".join(c["reasons"]))
        lines.append("")
    return "\n".join(lines)


def summary(found: Mapping[str, Any] | None) -> str:
    """The line the command prints."""
    if found is None:
        return "Coverage: not recorded for this week."
    n = found["counts"]["all"]
    said = f"Coverage: {n['full']:,} bodies read fully, {n['partial']:,} partly, {n['not_yet']:,} not yet"
    if found["compared_with"] is None:
        return said + "; no earlier report to compare with."
    return said + f"; {len(found['changed']):,} ratings changed since {found['compared_with']}."


# Adding it to the saved report

# The report's two files are written again where the package has just saved them, so they stay as it made them: for
# the owner only. The package's own way of saving a report (to a file beside it, then moved into place) isn't among
# the names it offers (wts-core 0.4.0), and a site carries no copy of the package's code (the charity's
# family/ENGINE.md). So a run stopped in the middle of these two short writes can leave a file cut short; the
# report is then written again (``councils weekly-report --week``), and ``recorded`` passes over a JSON it can't read.

def add(folder: Path, week: str, earlier: Mapping[str, Mapping[str, Any]], rows: Callable[[], Iterable[Mapping[str, Any]]],
        today: date, fresh: bool) -> str:
    """Add the coverage to the report just saved for ``week``, and give the line to print. ``earlier`` is what each
    saved report held before this one was written (``recorded``). ``fresh`` says the report is the latest whole
    week's, so its coverage is today's (``rows`` gives the directory's rows), compared with the newest earlier
    week's. Otherwise an earlier week has been written again, and the coverage it held is put back unchanged."""
    if fresh:
        older = max((w for w in earlier if w < week), default=None)
        found: Mapping[str, Any] | None = coverage(rows(), today, (older, earlier[older]) if older else None)
    else:
        found = earlier.get(week)
    data, page = Path(folder) / f"{week}.json", Path(folder) / f"{week}.md"
    saved = json.loads(data.read_text(encoding="utf-8"))
    saved["coverage"] = found
    data.write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    text = page.read_text(encoding="utf-8").split(f"\n{HEADING}\n")[0].rstrip("\n")
    page.write_text(f"{text}\n\n{markdown(found)}", encoding="utf-8")
    return summary(found)
