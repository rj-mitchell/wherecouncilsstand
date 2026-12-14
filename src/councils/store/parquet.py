"""Zstd-compressed Parquet storage: one file per table and council.

Each table lives at ``parquet/<table>/<gss>.parquet`` and is replaced whole when a council is loaded again, which
keeps loading idempotent. The raw responses are cached separately (sources/modgov.py), so reloading is cheap.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

MEETING_SCHEMA = pa.schema([
    ("meeting_id", pa.string()),        # "<gss>:<Modern.gov meeting id>"
    ("gss", pa.string()),
    ("council", pa.string()),
    ("committee_id", pa.int64()),
    ("committee_title", pa.string()),
    ("kind", pa.string()),              # "council", "cabinet", "policy"; an authority's "board", "mayor", "scrutiny"
    ("date", pa.date32()),
    ("year", pa.int32()),
    ("status", pa.string()),
    ("location", pa.string()),
    ("webcast", pa.bool_()),
    ("minutes_published", pa.bool_()),
    ("items", pa.int32()),
    ("items_with_minutes", pa.int32()),
    ("earlier_minutes", pa.string()),   # JSON: documents attached for approving earlier meetings' minutes
    ("minutes_document", pa.string()),  # this meeting's own minutes as a document, where its text came from one
    ("attendees", pa.int32()),
    ("url", pa.string()),
    # why the meeting has no minutes text, where the load could tell (gaps.py): "no_document", "refused" or
    # "scanned"; "" if it has minutes or the load couldn't tell. Missing in files written before 29 November 2026
    ("minutes_gap", pa.string()),
    # the items whose published decision is read because the meeting has no minutes (decision 42); 0 if it has
    # minutes. Missing in files written before 30 November 2026
    ("items_with_decisions", pa.int32()),
])

ITEM_SCHEMA = pa.schema([
    ("item_id", pa.string()),           # "<meeting_id>:<agenda item id>"
    ("meeting_id", pa.string()),
    ("gss", pa.string()),
    ("date", pa.date32()),
    ("year", pa.int32()),
    ("position", pa.int32()),
    ("number", pa.string()),            # as the minutes number it: "187."
    ("title", pa.string()),
    ("agenda_text", pa.string()),
    ("minutes_text", pa.string()),
    ("minutes_source", pa.string()),    # "html" (the web service), "document" (the meeting's minutes document),
                                        # "scan" (a scanned minutes document, read by OCR: decision 40) or
                                        # "decision" (not minutes: the item's published decision, decision 42)
    ("vote_tables", pa.string()),       # JSON: tables in the minutes that could be named votes (parse/votes.py)
    ("is_decision", pa.bool_()),
    ("is_restricted", pa.bool_()),
    ("is_call_in", pa.bool_()),
    ("declaration_count", pa.int32()),
    ("documents", pa.int32()),
    ("url", pa.string()),
])

ATTENDANCE_SCHEMA = pa.schema([
    ("meeting_id", pa.string()),
    ("gss", pa.string()),
    ("date", pa.date32()),
    ("year", pa.int32()),
    ("member_id", pa.string()),         # Modern.gov's id for the person on that council's site
    ("member_type", pa.string()),       # Modern.gov's own; "scan" for a name read by OCR from a scanned document and
                                        # found in no other record: no vote is matched to it (decision 40)
    ("name", pa.string()),              # as recorded: "Councillor Dave Leech"
    ("role", pa.string()),              # "Mayor", "Committee Member", "Chair"
    ("attendance", pa.string()),        # "Present, as expected", "Apologies", "Absent"
    ("party_label", pa.string()),       # the council's own label on the date: "LAB", "Labour", "REFUK"
    ("party", pa.string()),             # standard code (parse/parties.py); "" if not recognised
    ("ward", pa.string()),
    # strategic authorities only (authority.py); empty, or missing in files written before, for councils
    ("representing", pa.string()),      # as recorded: "Bradford Council", "West Yorkshire Business Board"
    ("home_gss", pa.string()),          # the council that body is, where it is one
    ("member_role", pa.string()),       # "mayor", "constituent", "non_constituent", "substitute", "co_opted",
                                        # "appointed" (not a councillor: name removed)
    ("party_source", pa.string()),      # "home council", "authority", "as elected" (the mayor)
])

VOTE_SCHEMA = pa.schema([
    ("vote_id", pa.string()),           # "<item_id>:<n>"
    ("item_id", pa.string()),
    ("meeting_id", pa.string()),
    ("gss", pa.string()),
    ("date", pa.date32()),
    ("year", pa.int32()),
    ("question", pa.string()),          # what was voted on, as the minutes put it, where they say
    ("outcome", pa.string()),           # "carried", "lost", or "" if the minutes don't say
    ("member_id", pa.string()),         # matched to the meeting's attendance; "" if not matched
    ("name", pa.string()),              # as written in the minutes
    ("vote", pa.string()),              # "for", "against", "abstain"
    ("excerpt", pa.string()),           # the passage of the minutes the vote was read from
])

DECLARATION_SCHEMA = pa.schema([
    ("item_id", pa.string()),
    ("meeting_id", pa.string()),
    ("gss", pa.string()),
    ("date", pa.date32()),
    ("year", pa.int32()),
    ("member_id", pa.string()),
    ("name", pa.string()),
    ("interest", pa.string()),          # "disclosable pecuniary", "pecuniary", "non-pecuniary", "other registrable",
                                        # "personal", "prejudicial", "" (as the minutes call it)
    ("excerpt", pa.string()),
])

# Named votes found in the minutes and left out, with why (extract.py; the research plan of 8 December 2026, K2): a
# count the minutes print that the names read don't make, a member on two sides or on one side twice, a list that
# couldn't be read the way it is headed. Counted on the status page. Missing for a council until it is parsed again.
REFUSED_SCHEMA = pa.schema([
    ("item_id", pa.string()),
    ("meeting_id", pa.string()),
    ("gss", pa.string()),
    ("date", pa.date32()),
    ("year", pa.int32()),
    ("block", pa.int32()),              # the vote's number on the item, as its id would have had; -1 where the reader
                                        # left it out before numbering
    ("reason", pa.string()),
    ("excerpt", pa.string()),           # the vote's passage, names of people who aren't councillors removed; "" if none
])

# Every named vote a council's items have had, read now or not, so that each keeps its id (vote_ids.py; decision 84).
# Not read by the site.
VOTE_ID_SCHEMA = pa.schema([
    ("vote_id", pa.string()),
    ("item_id", pa.string()),
    ("position", pa.int32()),           # its place among the votes read on the item, when last read
    ("voters", pa.string()),            # JSON: [member id, or "name:" and the name where none matched; side], sorted
])

SCHEMAS = {"meetings": MEETING_SCHEMA, "items": ITEM_SCHEMA, "attendance": ATTENDANCE_SCHEMA,
           "votes": VOTE_SCHEMA, "declarations": DECLARATION_SCHEMA, "refused": REFUSED_SCHEMA,
           "vote_ids": VOTE_ID_SCHEMA}


def path(root: Path, table: str, gss: str) -> Path:
    return Path(root) / table / f"{gss}.parquet"


def write(root: Path, table: str, gss: str, rows: Iterable[dict[str, Any]]) -> Path:
    """Replace one council's rows in one table."""
    p = path(root, table, gss)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".parquet.tmp")
    pq.write_table(pa.Table.from_pylist(list(rows), schema=SCHEMAS[table]), tmp, compression="zstd")
    os.replace(tmp, p)
    return p


def read(root: Path, table: str, gss: str) -> list[dict[str, Any]]:
    p = path(root, table, gss)
    return pq.read_table(p).to_pylist() if p.exists() else []


def items_read_as(root: Path, gss: str, source: str) -> set[str]:
    """The ids of a council's items whose text has that ``minutes_source``."""
    p = path(root, "items", gss)
    if not p.exists():
        return set()
    found = pq.read_table(p, columns=["item_id"], filters=[("minutes_source", "=", source)])
    return set(found.column("item_id").to_pylist())


def scanned_items(root: Path, gss: str) -> set[str]:
    """The ids of a council's items whose minutes were read by OCR from a scanned document (decision 40), for the
    pages that show a passage of them to say so."""
    return items_read_as(root, gss, "scan")


def decision_items(root: Path, gss: str) -> set[str]:
    """The ids of a council's items whose text is the published decision, not minutes (decision 42), for the pages
    and briefings that use a passage of them to say so."""
    return items_read_as(root, gss, "decision")


def attach(con: duckdb.DuckDBPyConnection, root: Path) -> list[str]:
    """A view per table over every council's file. Returns the views created."""
    made = []
    for table in SCHEMAS:
        files = sorted(str(p) for p in (Path(root) / table).glob("*.parquet"))
        if files:
            con.execute(f"CREATE OR REPLACE VIEW {table} AS SELECT * FROM read_parquet({files!r}, union_by_name=true)")
            made.append(table)
    return made
