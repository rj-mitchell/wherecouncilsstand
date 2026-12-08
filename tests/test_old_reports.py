"""What was written in a closed report is deleted six years after it is closed (src/councils/old_reports.py; the
charity's retention schedule; the owner, 6 December 2026; docs/DECISIONS.md, 60)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from test_erased import site  # noqa: F401 - the fixture: the made-up record, and a clock the test moves
from test_pipeline import BARNSLEY, settings  # noqa: F401 - the fixture it is made on
from typer.testing import CliRunner

from councils import cli, old_reports
from councils.api.app import create_app
from councils.state import open_state


def rows(db, sql, *args):
    con = sqlite3.connect(db.path)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.close()


def test_a_closed_reports_words_go_after_six_years_and_what_the_corrections_log_shows_stays(site):  # noqa: F811
    settings, db, archive, replies, clock = site  # noqa: F811
    archive.save("Bins?", {}, [{"type": "final", "answer": {"markdown": "A briefing."}}], id="saved01")
    listed = replies.report(kind="error", page="https://wherecouncilsstand.com/b/saved01", briefing_id="saved01",
                            message="The date in the second point is wrong.", contact="reader@example.org")
    quiet = replies.report(kind="unfair", page=f"/councils/{BARNSLEY}", contact=None,
                           message="This one is closed without a public note.")
    still_open = replies.report(kind="other", page=f"/councils/{BARNSLEY}", contact="open@example.org",
                                message="This one stays open however long it waits.")
    replies.close(listed, outcome="resolved", note="Checked against the minutes and put right.",
                  public_note="A date in one briefing was wrong; it was written again.")
    replies.close(quiet, outcome="dismissed", note="The page matches the minutes.")

    def corrections_log():
        app = create_app(settings, state=open_state(settings, clock), clock=clock)
        return TestClient(app).get("/api/corrections").json()

    log_before = corrections_log()
    assert [entry["note"] for entry in log_before["corrections"]] == [
        "A date in one briefing was wrong; it was written again."]

    def tidy():
        result = CliRunner().invoke(cli.app, ["tidy"])
        assert result.exit_code == 0, result.output
        return result.stdout

    clock.advance(days=6 * 365)                      # a day or two short of six years: nothing goes
    assert "Reports: 0 closed more than 6 years ago had what was written in them deleted." in tidy()
    assert rows(db, "SELECT message, resolution, briefing_id FROM wts_reports WHERE id = ?", listed) == [
        {"message": "The date in the second point is wrong.",
         "resolution": "Checked against the minutes and put right.", "briefing_id": "saved01"}]
    clock.advance(days=3)                            # six years and a day
    said = tidy().splitlines()
    assert "Reports: 2 closed more than 6 years ago had what was written in them deleted." in said
    # before the record of erasures' step, which follows it
    assert said.index("Reports: 2 closed more than 6 years ago had what was written in them deleted.") + 1 == next(
        n for n, line in enumerate(said) if "no restore to make good" in line)
    kept = {r["id"]: r for r in rows(db, "SELECT * FROM wts_reports")}
    for rid, kind in ((listed, "error"), (quiet, "unfair")):
        assert (kept[rid]["message"], kept[rid]["resolution"], kept[rid]["page"], kept[rid]["briefing_id"],
                kept[rid]["contact"]) == ("", None, None, None, None)
        assert kept[rid]["kind"] == kind and kept[rid]["closed_at"] and kept[rid]["at"].startswith("2026-12-01")
    assert kept[listed]["public_note"] == "A date in one briefing was wrong; it was written again."
    assert (kept[listed]["status"], kept[quiet]["status"]) == ("resolved", "dismissed")
    # the open report is as it was, apart from the contact a report nobody decided loses after three months
    assert kept[still_open]["message"] == "This one stays open however long it waits."
    assert kept[still_open]["page"] == f"/councils/{BARNSLEY}" and kept[still_open]["closed_at"] is None
    assert corrections_log() == log_before           # the public log is made of what stays
    assert "Reports: 0 closed more than 6 years ago" in tidy()        # and it is done once


def test_the_notices_say_six_years_and_a_database_with_no_reports_is_left_alone(tmp_path):
    web = Path(__file__).parents[1] / "web"
    for notice in ("privacy.html", "privacy-measurement.html"):
        words = " ".join((web / notice).read_text(encoding="utf-8").split())
        assert ("The address is used only to reply, and is deleted when the report is dealt with. What you wrote is "
                "deleted six years after the report is closed.") in words, notice
        assert "Last updated 8 December 2026" in words, notice     # the postcode box (decision 70)
    assert "what was written in a report closed more than six years ago" in " ".join(
        (web.parent / "docs" / "OPERATIONS.md").read_text(encoding="utf-8").split())
    assert old_reports.REPORT_YEARS == 6 and "docs/DECISIONS.md, 60" in (old_reports.__doc__ or "")
    leap = datetime(2032, 2, 29, 12, tzinfo=UTC)
    assert old_reports._years_before(leap, 6) == "2026-02-28"
    assert old_reports.forget_old_reports(tmp_path / "nothing.db", leap) == 0
    sqlite3.connect(tmp_path / "empty.db").close()
    assert old_reports.forget_old_reports(tmp_path / "empty.db", leap) == 0
