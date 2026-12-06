"""What minutes text and agenda items' titles go through before they are searched, shown or given to the model, in one
place (docs/DECISIONS.md, 9):

1. each declaration of interest is cut down to who declared, the item and the kind of interest, without the reason
   (parse/declarations.py, ``without_reasons``);
2. the names of people who aren't councillors are removed (parse/redact.py);
3. the names and phrases on the owner's suppression list are removed (suppress.py).

The search index is built with them (index/build.py). They are applied again as a page is served or a briefing's
sources are made, so a change to the rules or to the suppression list reaches readers and the model at once, before
the index is built again; and to saved and cached briefings as they are shown, which were written before.

When an entry is added to the suppression list (``councils suppress add``), the saved and cached briefings kept in the
state database are rewritten as they are shown (``stored_briefings``), so the stored copies don't keep the name
either; and so are their questions and plans, with the suppression list only.
"""

from __future__ import annotations

import copy
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from wts_core.state import StateDB

from councils import store, suppress
from councils.parse import declarations, redact
from councils.parse.clean import clean


def minutes_text(text: str, surnames: set[str], suppressions: suppress.Suppressions, gss: str, item_id: str = "",
                 title: str = "") -> str:
    """Minutes text as it may be searched, shown or given to the model."""
    if not text:
        return text
    text = declarations.without_reasons(clean(text), clean(title))
    text, _ = redact.redact(text, surnames)
    return suppressions.apply(text, gss, item_id)


def item_title(title: str, surnames: set[str], suppressions: suppress.Suppressions, gss: str,
               item_id: str = "") -> str:
    """An agenda item's title as it may be searched, shown or given to the model ("Presentation of CIL Petition –
    Mr Steve Darby" names the petitioner)."""
    if not title:
        return title
    return suppressions.apply(redact.redact(clean(title), surnames)[0], gss, item_id)


def _attendance_stamp(root: Path, gss: str) -> float:
    p = store.parquet.path(root, "attendance", gss)
    return p.stat().st_mtime if p.exists() else 0.0


@lru_cache(maxsize=512)
def _surnames(root: Path, gss: str, _stamp: float) -> frozenset[str]:
    attendance = store.parquet.read(root, "attendance", gss)
    return frozenset(redact.councillor_surnames({a["name"] for a in attendance if a.get("member_id")}))


def surnames(root: Path, gss: str) -> set[str]:
    """The surnames of a council's councillors, from its attendance lists (read again when they change)."""
    return set(_surnames(Path(root), gss, _attendance_stamp(Path(root), gss)))


# What in a saved briefing's events is never minutes text or a name: left as it is
_LEAVE = {"type", "url", "source", "gss", "record_id", "vote_id", "date", "id", "kind", "control", "parties", "group",
          "status", "n", "ranking", "item_number", "council_name", "committee", "sources", "question", "plan"}


def _councils(events: list[dict[str, Any]]) -> list[str]:
    """The councils whose minutes a briefing was written from."""
    return sorted({card.get("gss") for e in events if e.get("type") == "sources"
                   for card in e.get("sources") or [] if card.get("gss")})


def briefing_events(events: list[dict[str, Any]], root: Path, data_dir: Path) -> list[dict[str, Any]]:
    """A saved or cached briefing's events as they may be shown now: its sources' minutes text and titles, and its
    own words, through the same steps as a new briefing's (written before a rule or an entry on the suppression
    list was added, it may hold what they now remove). The reader's question and the plan are left as they are."""
    sup = suppress.load(data_dir)
    councils = _councils(events)
    names: dict[str, set[str]] = {g: surnames(root, g) for g in councils}
    everyone = set().union(*names.values()) if names else set()

    def own_words(text: str) -> str:
        # what the model wrote: a name it repeated from the minutes before a rule removed it, and any suppressed
        return sup.apply_any(redact.redact(text, everyone)[0], councils) if text else text

    def walk(value: Any, fix) -> Any:
        if isinstance(value, str):
            return fix(value)
        if isinstance(value, list):
            return [walk(v, fix) for v in value]
        if isinstance(value, dict):
            return {k: v if k in _LEAVE else walk(v, fix) for k, v in value.items()}
        return value

    def card(c: dict[str, Any]) -> dict[str, Any]:
        gss, rid = c.get("gss") or "", c.get("record_id") or ""
        here = names.get(gss, set())
        out = {}
        for k, v in c.items():
            if k == "text" and isinstance(v, str):
                out[k] = minutes_text(v, here, sup, gss, rid, c.get("item_title") or "")
            elif k == "votes":       # councillors' names and how they voted: only the suppression list applies
                out[k] = walk(v, lambda s: sup.apply(s, gss, rid))
            elif k in _LEAVE:
                out[k] = v
            else:
                out[k] = walk(v, lambda s: item_title(s, here, sup, gss, rid))
        return out

    out = []
    for e in copy.deepcopy(events):
        if e.get("type") == "sources":
            e = {**e, "sources": [card(c) for c in e.get("sources") or []]}
        elif e.get("type") in ("final", "text"):
            e = {k: v if k in _LEAVE else walk(v, own_words) for k, v in e.items()}
        out.append(e)
    return out


def asked(value: Any, sup: suppress.Suppressions, councils: list[str]) -> Any:
    """A reader's question, or a plan made from one (its ``filters`` aside, which are codes and dates), with the
    suppression list's entries for these councils removed. The automatic rules are not applied: they are written
    for minutes, and a question is the reader's own words."""
    if isinstance(value, str):
        return sup.apply_any(value, councils)
    if isinstance(value, list):
        return [asked(v, sup, councils) for v in value]
    if isinstance(value, dict):
        return {k: v if k == "filters" else asked(v, sup, councils) for k, v in value.items()}
    return value


# Where saved and cached briefings are kept in the state database (state.py): the shared package's tables, and the
# site's old ones while they are kept (``OLD_TABLES``); a saved one has its question and options beside its events
STORED = (("wts_briefings", "id", True), ("briefings", "id", True), ("wts_answer_cache", "key", False),
          ("answer_cache", "key", False))


def _letters(text: str) -> str:
    """The longest run of plain letters in a name or phrase, in lower case: what any stored copy of it must hold,
    however its other characters were written down (a stored copy is JSON, which escapes some)."""
    return max(re.findall(r"[a-z]+", text.lower()), key=len, default="")


def stored_briefings(db: StateDB, root: Path, data_dir: Path, *, only_listed: bool = False) -> int:
    """Rewrite the saved and cached briefings kept in the state database as ``briefing_events`` shows them, and a
    saved one's question and plan through ``asked`` (and the question in its record, ``wts_briefing_log``), so that
    what is stored holds no more than what is shown. For ``councils suppress add``. Only rows that change are
    written, each column as the package writes it; how many briefings changed is returned.

    ``only_listed``: for after a restore from a backup, which brings the stored copies back as they were before a
    name was put on the list (restored.py; decision 59). The same rewrite, for the whole list, of every row that
    holds the letters of any entry on it; a row that holds none is not read further, so the site starts as
    quickly as before, and with nothing on the list nothing is read at all."""
    sup = suppress.load(data_dir)
    needles = sorted({_letters(e.text) for e in sup.entries})
    if only_listed and not sup.entries:
        return 0
    changed = 0
    with db.connect() as con:
        tables = {r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for table, key, saved in STORED:
            if table not in tables:
                continue
            for row in con.execute(f"SELECT {key} AS k, {'question, options, ' if saved else ''}events "
                                   f"FROM {table}").fetchall():
                if only_listed and "" not in needles:
                    held = " ".join(str(row[c]) for c in (("question", "options", "events") if saved
                                                           else ("events",))).lower()
                    if not any(needle in held for needle in needles):
                        continue
                events = json.loads(row["events"])
                councils = _councils(events)
                old = {"events": events}
                new = {"events": [{**e, "plan": asked(e["plan"], sup, councils)} if e.get("type") == "plan" and
                                  "plan" in e else e for e in briefing_events(events, root, data_dir)]}
                if saved:
                    old |= {"question": row["question"], "options": json.loads(row["options"])}
                    new |= {"question": asked(row["question"], sup, councils),
                            "options": {k: asked(v, sup, councils) if k == "plan" else v
                                        for k, v in old["options"].items()}}
                if new == old:
                    continue
                changed += 1
                columns = {k: v if isinstance(v, str) else json.dumps(v, default=str) for k, v in new.items()
                           if v != old[k]}
                con.execute(f"UPDATE {table} SET {', '.join(f'{c} = ?' for c in columns)} WHERE {key} = ?",
                            (*columns.values(), row["k"]))
                if table == "wts_briefings" and "question" in columns and "wts_briefing_log" in tables:
                    for log in con.execute("SELECT id, question FROM wts_briefing_log WHERE briefing_id = ?",
                                           (row["k"],)).fetchall():
                        con.execute("UPDATE wts_briefing_log SET question = ? WHERE id = ?",
                                    (asked(log["question"], sup, councils), log["id"]))
    return changed
