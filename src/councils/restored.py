"""After a restore from a backup: erase again what was erased after the backup was made (the charity's privacy plan
of December 2026, Part C, item 8; docs/DECISIONS.md, 59).

Three things, each safe to run at any time, and each doing nothing where nothing was restored:

1. what the record of erasures names (erased.py, the module every Where They Stand site on the server keeps): a
   closed report's contact address, a statement that ended and its confirming address, a withdrawn briefing;
2. in the site's old tables, while they are kept, the contact of a report closed since (state.py,
   ``ERASED_TOO``): the record is told of it through the module's ``extra``;
3. the suppression list. The list is a file beside the database (suppress.py), so a restore leaves it as it
   is; but the saved and cached briefings a restore brings back are the copies from before a name was put on
   the list. They are shown without the name all the same (the list is applied as a page is served), and the
   stored copies are rewritten without it again here (``scrub.stored_briefings``), for the whole list.

The site does all three when it starts (api/app.py), every night (`councils tidy`) and on
`councils reapply-erased`; `councils backup` and `councils restore` bring the record up to date first (cli.py).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from wts_core.state import StateDB

from councils import erased, scrub
from councils.config import Settings
from councils.state import ERASED_TOO


def note(settings: Settings, now: datetime) -> int:
    """Add to the record what the database has erased and the record does not say; how many were added."""
    return erased.note(settings.state_db, now, extra=ERASED_TOO)


def reapply(settings: Settings, db: StateDB, now: datetime, *,
            forget_cached: Callable[[str], Any] | None = None) -> tuple[dict[str, int], int]:
    """Erase again whatever a restore brought back: what was done of each kind the record names, and how many
    stored briefings were rewritten without the names on the suppression list."""
    done = erased.reapply(Path(db.path), now, extra=ERASED_TOO, forget_cached=forget_cached)
    rewritten = scrub.stored_briefings(db, settings.parquet_dir, settings.data_dir, only_listed=True)
    return done, rewritten


def said(done: dict[str, int], rewritten: int, added: int | None = None) -> str:
    """One line for the owner: the module's own sentence, and what the suppression list took out again."""
    line = erased.said(done, added)
    if rewritten:
        copies = "1 stored briefing" if rewritten == 1 else f"{rewritten} stored briefings"
        line += f" {copies} rewritten without what is on the suppression list."
    return line
