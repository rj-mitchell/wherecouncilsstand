"""A restore from a backup does not bring back what was erased after the backup was made (src/councils/erased.py,
restored.py; the charity's privacy plan of December 2026, Part C, item 8; docs/DECISIONS.md, 59).

The scenario is the one the plan names: a backup is made; then a report is closed (its contact address deleted), a
statement is withdrawn by its author, a briefing is withdrawn, and a name is put on the suppression list (the
stored briefings rewritten without it); then the backup is restored with the site's own command. Without the record
of erasures, and the suppression list applied again, every one of them would be back."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from test_pipeline import BARNSLEY, item, settings  # noqa: F401 - the fixture
from typer.testing import CliRunner
from wts_core.testing import FixedClock
from wts_core.usage import SqliteAnswerCache

from councils import cli, erased, restored, scrub, store, suppress
from councils.api.app import create_app
from councils.api.data import Data
from councils.replies import open_replies
from councils.state import BACKUPS, ERASED_TOO, OLD_CONTACT, open_archive, open_state

STATEMENT = {"name": "Ada Example", "role": "Councillor, a made-up council",
             "text": "My position is set out in the record I gave.", "link": ""}
NAMED = "The petition of Pat Quill was noted."


def run(*args, exit_code=0):
    result = CliRunner().invoke(cli.app, list(args))
    assert result.exit_code == exit_code, result.output
    return result.stdout


def rows(db, sql, *args):
    con = sqlite3.connect(db.path)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.close()


@pytest.fixture
def site(settings, monkeypatch):  # noqa: F811
    """The made-up record, with a clock the test moves, as the site and the owner's commands both see it."""
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(settings.data_dir))
    clock = FixedClock("2026-12-01T09:00:00+00:00")
    monkeypatch.setattr(cli, "CLOCK", clock)
    store.parquet.write(settings.parquet_dir, "items", BARNSLEY, store.parquet.read(
        settings.parquet_dir, "items", BARNSLEY) + [item(BARNSLEY, 5, 4, date(2025, 2, 26), "Petitions", NAMED)])
    db = open_state(settings, clock)
    archive = open_archive(db, clock)
    replies = open_replies(db, lambda: Data(settings), archive, clock)
    return settings, db, archive, replies, clock


def a_briefing(archive, db, clock):
    """A saved briefing and a cached answer that hold a name the minutes gave, as they were before it was listed."""
    card = {"n": 1, "gss": BARNSLEY, "record_id": f"{BARNSLEY}:5:4", "title": "Petitions", "item_title": "Petitions",
            "text": NAMED, "url": "u"}
    events = [{"type": "sources", "sources": [card]}, {"type": "final", "answer": {"markdown": "Pat Quill was thanked."}}]
    archive.save("What about Pat Quill?", {"mode": "summary"}, events, id="named01")
    SqliteAnswerCache(db, clock=clock).put("k1", events, 24)


def test_a_restore_does_not_bring_back_what_was_erased_since_the_backup(site, tmp_path):
    settings, db, archive, replies, clock = site  # noqa: F811
    council = f"/councils/{BARNSLEY}"
    closed = replies.report(kind="error", page=council, message="The date in the second point is wrong.",
                            contact="reader@example.org")
    replies.report(kind="other", page=None, message="A report that stays open throughout.",
                   contact="other@example.org")
    withdrawn = replies.submit(item=replies.items.resolve(council), email="ada@member.example", **STATEMENT)
    shown = replies.submit(item=replies.items.resolve(council), email="bea@member.example",
                           **{**STATEMENT, "name": "Bea Example"})
    for sid in (withdrawn, shown):
        replies.publish(sid, checked="Replied from the published address")
    archive.save("Bins?", {}, [{"type": "final", "answer": {"markdown": "A briefing."}}], id="saved01")
    a_briefing(archive, db, clock)

    # the nightly backup, as the timer makes it
    backups = tmp_path / "backups"
    assert run("backup", "--to", str(backups)).startswith("backup: ")
    (backup,) = backups.glob(f"{BACKUPS.prefix}*")

    # the next day: a report is closed, a statement and a briefing withdrawn, and a name put on the suppression list
    clock.advance(days=1)
    replies.close(closed, outcome="resolved", note="Put right.")
    replies.withdraw(withdrawn, note="Its author asked.")
    assert run("withdraw", "saved01", "--reason", "It named a private person.") == "withdrawn\n"
    assert "2 stored copies of saved or cached briefings rewritten without it" in run(
        "suppress", "add", "Barnsley", "Pat Quill", "--note", "report 1")
    before = {"contacts": rows(db, "SELECT id, contact FROM wts_reports ORDER BY id"),
              "statements": rows(db, "SELECT id, status, email FROM wts_statements ORDER BY id"),
              "briefings": rows(db, "SELECT * FROM wts_briefings ORDER BY id"),
              "cache": rows(db, "SELECT * FROM wts_answer_cache ORDER BY key")}
    assert [r["contact"] for r in before["contacts"]] == [None, "other@example.org"]
    assert "Pat Quill" not in json.dumps([before["briefings"], before["cache"]])

    # the restore, with the site's own command: it notes what the live database had erased, then puts the backup
    # in its place. Everything erased since the backup is back.
    assert run("restore", str(backup), "--yes").startswith(f"restored {db.path} from {backup}")
    assert rows(db, "SELECT contact FROM wts_reports WHERE id = ?", closed) == [{"contact": "reader@example.org"}]
    assert rows(db, "SELECT status FROM wts_statements WHERE id = ?", withdrawn) == [{"status": "published"}]
    assert rows(db, "SELECT withdrawn_at FROM wts_briefings WHERE id = 'saved01'") == [{"withdrawn_at": None}]
    assert "Pat Quill" in rows(db, "SELECT events FROM wts_briefings WHERE id = 'named01'")[0]["events"]
    assert "Pat Quill" in rows(db, "SELECT events FROM wts_answer_cache")[0]["events"]
    # the record of erasures: numbers and times, never an address or a name; and the list, which a restore leaves
    record = erased.read(db.path)
    assert {(e["what"], e["id"]) for e in record} == {("report-contact", closed), ("statement", withdrawn),
                                                      ("briefing", "saved01")}
    written = erased.record_path(db.path).read_text()
    assert "example" not in written and "Pat Quill" not in written and "Ada" not in written
    assert oct(erased.record_path(db.path).stat().st_mode & 0o777) == "0o600"
    assert [e.text for e in suppress.load(settings.data_dir).entries] == ["Pat Quill"]

    # erased again, by the command the restore instructions name (the site does the same when it starts, and each
    # night): the three the record names, and the two stored copies that held the name on the suppression list
    assert run("reapply-erased") == (
        "Erased again after a restore: 1 report contact address(es) deleted, 1 statement(s) ended, 1 briefing(s) "
        "withdrawn. 2 stored briefings rewritten without what is on the suppression list.\n")
    assert rows(db, "SELECT id, contact FROM wts_reports ORDER BY id") == before["contacts"]
    assert rows(db, "SELECT id, status, email FROM wts_statements ORDER BY id") == before["statements"]
    assert rows(db, "SELECT * FROM wts_briefings ORDER BY id") == before["briefings"]
    assert rows(db, "SELECT * FROM wts_answer_cache ORDER BY key") == before["cache"]
    assert rows(db, "SELECT action, note FROM wts_statement_log WHERE statement = ? ORDER BY id DESC LIMIT 1",
                withdrawn) == [{"action": "withdrawn",
                                "note": "Ended again after a restore from a backup made before it ended."}]
    # the statement still shown, and the report still open, are as they were: nothing else is touched
    assert rows(db, "SELECT status, email FROM wts_statements WHERE id = ?", shown) == [
        {"status": "published", "email": "bea@member.example"}]
    assert run("reapply-erased") == "Nothing erased had come back: no restore to make good.\n"


def test_the_site_erases_again_when_it_starts_and_the_nightly_tidy_says_what_it_did(site, tmp_path):
    settings, db, archive, replies, clock = site  # noqa: F811
    report = replies.report(kind="error", page=None, message="The date in the second point is wrong.",
                            contact="reader@example.org")
    a_briefing(archive, db, clock)
    backups = tmp_path / "backups"
    run("backup", "--to", str(backups))
    (backup,) = backups.glob(f"{BACKUPS.prefix}*")
    clock.advance(days=1)
    replies.close(report, outcome="resolved")
    run("suppress", "add", "Barnsley", "Pat Quill")
    assert "Nothing erased had come back: no restore to make good. 1 new erasure(s) noted in erased.jsonl." in run("tidy")
    run("restore", str(backup), "--yes")
    assert rows(db, "SELECT contact FROM wts_reports") == [{"contact": "reader@example.org"}]
    assert "Pat Quill" in rows(db, "SELECT events FROM wts_briefings")[0]["events"]
    # the site is started again on the restored database, as the restore instructions say: before it answers anything
    TestClient(create_app(settings, state=open_state(settings, clock), clock=clock))
    assert rows(db, "SELECT contact FROM wts_reports") == [{"contact": None}]
    assert "Pat Quill" not in json.dumps(rows(db, "SELECT question, events FROM wts_briefings"))
    assert "Pat Quill" not in json.dumps(rows(db, "SELECT events FROM wts_answer_cache"))
    assert "Nothing erased had come back: no restore to make good. 0 new erasure(s) noted" in run("tidy")
    # with nothing on the list, the stored briefings are not read at all
    suppress.path(settings.data_dir).unlink()
    assert scrub.stored_briefings(db, settings.parquet_dir, settings.data_dir, only_listed=True) == 0
    assert restored.said({"report-contact": 0}, 1) == ("Nothing erased had come back: no restore to make good. "
                                                       "1 stored briefing rewritten without what is on the "
                                                       "suppression list.")


def test_the_sites_old_tables_are_not_brought_back_either(tmp_path):
    """Until 1 February 2027 the database keeps the tables the site had before the shared package, and each night
    takes out of them what the package's tables no longer hold (state.py, OLD_TABLES). A restore brings those rows
    back too. The contact of a report the owner closed is the one of them that time alone does not take out
    again: the record is told of it through the module's ``extra`` (state.py, ERASED_TOO)."""
    db = tmp_path / "state.db"
    con = sqlite3.connect(db)
    con.executescript(
        "CREATE TABLE reports (id INTEGER PRIMARY KEY, at TEXT NOT NULL, kind TEXT NOT NULL, page TEXT, message TEXT "
        "NOT NULL, contact TEXT, closed_at TEXT);"
        "CREATE TABLE wts_reports (id INTEGER PRIMARY KEY, at TEXT NOT NULL, kind TEXT, page TEXT, message TEXT NOT "
        "NULL, contact TEXT, briefing_id TEXT, status TEXT, closed_at TEXT, resolution TEXT, public_note TEXT);")
    now = datetime(2026, 12, 5, 12, tzinfo=UTC)
    sent, closed = (now - timedelta(days=30)).isoformat(), (now - timedelta(days=2)).isoformat()
    for table in ("reports", "wts_reports"):          # the same rows in both, as the move left them
        con.execute(f"INSERT INTO {table} (id, at, kind, message, contact) VALUES (1, ?, 'error', 'x', "
                    "'reader@example.org')", (sent,))
        con.execute(f"INSERT INTO {table} (id, at, kind, message, contact) VALUES (2, ?, 'other', 'y', "
                    "'other@example.org')", (sent,))
    con.commit()
    as_backed_up = db.read_bytes()
    assert erased.note(db, now, extra=ERASED_TOO) == 0                 # nothing erased yet
    # the owner closes report 1 (the package deletes its contact), and the night's tidy takes it out of the old row
    con.execute("UPDATE wts_reports SET contact = NULL, closed_at = ?, status = 'resolved' WHERE id = 1", (closed,))
    con.execute("UPDATE reports SET contact = NULL WHERE id = 1")
    con.commit()
    con.close()
    assert erased.note(db, now, extra=ERASED_TOO) == 2 and erased.note(db, now, extra=ERASED_TOO) == 0
    assert {(e["what"], e["id"]) for e in erased.read(db)} == {("report-contact", 1), (OLD_CONTACT, 1)}
    assert "example" not in erased.record_path(db).read_text()

    db.write_bytes(as_backed_up)                                       # the restore: both rows are back
    done = erased.reapply(db, now, extra=ERASED_TOO)
    assert done == {"report-contact": 1, "statement": 0, "briefing": 0, OLD_CONTACT: 1}
    assert erased.said(done) == ("Erased again after a restore: 1 report contact address(es) deleted, 1 report "
                                 "contact address(es) deleted from the site's old tables.")
    con = sqlite3.connect(db)
    assert con.execute("SELECT id, contact FROM reports ORDER BY id").fetchall() == [(1, None), (2, "other@example.org")]
    assert con.execute("SELECT id, contact FROM wts_reports ORDER BY id").fetchall() == [
        (1, None), (2, "other@example.org")]
    con.close()
    assert erased.reapply(db, now, extra=ERASED_TOO)[OLD_CONTACT] == 0   # and nothing more to do
    # remembered as long as the package's own entry, and no longer: neither is noted again once it has gone
    later = now + timedelta(days=erased.KEEP_DAYS + erased.THREE_MONTHS + 5)
    assert erased.note(db, later, extra=ERASED_TOO) == 0 and erased.read(db) == []


def test_a_number_alone_is_never_enough_and_old_entries_go(tmp_path):
    """After a restore the next report takes the number of one that came after the backup: an entry is matched by
    its number and its time of arrival together. An entry no backup could still contradict is dropped."""
    db = tmp_path / "state.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE wts_reports (id INTEGER PRIMARY KEY, at TEXT NOT NULL, kind TEXT, page TEXT, message "
                "TEXT NOT NULL, contact TEXT, briefing_id TEXT, status TEXT, closed_at TEXT, resolution TEXT, "
                "public_note TEXT)")
    now = datetime(2026, 12, 5, 12, tzinfo=UTC)
    con.execute("INSERT INTO wts_reports (id, at, message, contact, closed_at) VALUES (1, ?, 'x', NULL, ?)",
                ((now - timedelta(days=3)).isoformat(), (now - timedelta(days=1)).isoformat()))
    con.commit()
    assert erased.note(db, now) == 1 and erased.note(db, now) == 0
    # a different report now has the number 1 (the database was restored, and a new report arrived)
    con.execute("UPDATE wts_reports SET at = ?, contact = 'new@example.org', closed_at = NULL WHERE id = 1",
                (now.isoformat(),))
    con.commit()
    assert erased.reapply(db, now) == {"report-contact": 0, "statement": 0, "briefing": 0}
    assert con.execute("SELECT contact FROM wts_reports").fetchone() == ("new@example.org",)
    con.close()
    later = now + timedelta(days=erased.KEEP_DAYS + erased.THREE_MONTHS + 5)
    assert json.loads(erased.record_path(db).read_text().splitlines()[0])["id"] == 1
    erased.note(db, later)
    assert erased.read(db) == []                     # too old for any backup still kept to hold the address
    assert BACKUPS.keep_offsite < erased.KEEP_DAYS   # an erasure is remembered longer than any backup lasts
    with pytest.raises(FileNotFoundError):
        erased.record_path(tmp_path / "nowhere" / "state.db").read_text()
    assert erased.note(tmp_path / "nowhere" / "state.db", now) == 0


def test_the_module_is_the_one_every_site_on_the_server_keeps():
    """src/councils/erased.py is Where MPs Stand's module, copied: its logic is not changed here, so that it can move
    into wts-core as it is. Only the words that name this site's commands and its decision differ."""
    text = erased.__doc__ or ""
    assert "`councils tidy`" in text and "`councils reapply-erased`" in text and "docs/DECISIONS.md, 59" in text
    assert erased.KEEP_DAYS == 70 and erased.THREE_MONTHS == 93 and erased.RECORD == "erased.jsonl"
