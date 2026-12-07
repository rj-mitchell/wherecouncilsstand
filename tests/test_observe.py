"""The record of each briefing, the structured log, and the commands that read them (`councils stats`,
`councils weekly-report`, `councils tidy`): docs/OPERATIONS.md, "Briefing statistics"."""

import json
import logging
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_api import events, rows, site_with
from test_pipeline import BARNSLEY, GUILDFORD, TODAY, FakeClient, as_model, settings  # noqa: F401 - the fixture
from typer.testing import CliRunner
from wts_core.adapters.hashing import HashingEmbedder
from wts_core.observe import LOGGER
from wts_core.testing import FixedClock

from councils import cli, store
from councils.api.app import create_app, start_logging
from councils.api.data import Data
from councils.config import INSTRUCTIONS_VERSION
from councils.engine import Engine
from councils.rag.pipeline import Pipeline

ROOT = Path(__file__).resolve().parent.parent
BINS = "What have councils decided about bin collections?"
RECYCLING = "What have councils said about the recycling strategy?"
LOCAL = '[embedding]\nbackend = "hashing"\ndim = 64\n'      # the made-up record's embedder, for the commands


def record(site) -> list[dict]:
    with site.db.connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM wts_briefing_log ORDER BY rowid")]


@pytest.fixture
def asked(settings, monkeypatch):  # noqa: F811
    """The site after four questions (a briefing, the same again, a refusal, and a report of the first), with the
    structured log on: the site's parts, its settings and the first briefing's id. The owner's commands read the
    same data folder."""
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(settings.data_dir))
    (settings.data_dir / "settings.local.toml").write_text(LOCAL)
    handler = start_logging(settings)
    try:
        c, _, site, cfg = site_with(settings)
        bid = events(c.post("/api/ask", json={"question": BINS}))[-1]["briefing_id"]
        c.post("/api/ask", json={"question": BINS})
        refusing, *_ = site_with(settings, FakeClient(refuse=True))
        refusing.post("/api/ask", json={"question": RECYCLING})
        c.post("/api/report", json={"kind": "error", "message": "The date in this briefing is wrong.",
                                    "page": f"https://wherecouncilsstand.com/b/{bid}"})
    finally:
        logging.getLogger(LOGGER).removeHandler(handler)
        handler.close()
    return site, cfg, bid


def test_each_briefing_leaves_one_record_and_none_holds_a_visitors_code(asked):
    site, cfg, bid = asked
    first, again, refused = record(site)
    assert [r["outcome"] for r in (first, again, refused)] == ["completed", "cached", "error"]
    assert first["question"] == again["question"] == BINS and refused["question"] == RECYCLING
    assert first["briefing_id"] == again["briefing_id"] == bid and refused["briefing_id"] is None
    assert refused["error_type"] == "ModelDeclined"
    assert (first["model"], first["parse_model"], first["instructions"]) == ("claude-sonnet-5-5",
                                                                             "claude-haiku-5-5", INSTRUCTIONS_VERSION)
    assert (first["input_tokens"], first["output_tokens"], first["cost_usd"]) == (1000, 200, 0.004)
    assert (again["input_tokens"], again["cost_usd"]) == (0, 0.0)             # a replay costs nothing
    assert (first["citations_total"], first["unsupported"], first["loaded_words"]) == (1, 1, 1)
    assert json.loads(first["spread"]) == {"Councils controlled by Labour": 1,
                                           "Councils controlled by the Liberal Democrats": 1}
    # what the reader did next: the report of the briefing is marked on the record of the request that wrote it
    assert (first["reported"], again["reported"], first["corrected"]) == (1, 0, 0)
    # the settings each was written under, kept once
    (config,) = rows(site, "SELECT config_id, settings FROM wts_configs")
    assert {r["config_id"] for r in (first, again, refused)} == {config[0]}
    kept = json.loads(config[1])
    assert kept["model"] == "claude-sonnet-5-5" and kept["ranking"] == dict(cfg.ranking)
    assert set(kept) == {"answer", "embedding", "ranking", "instructions", "model", "parse_model",
                         "package_version", "site_version"}
    # no column for who asked, and the day's codes (kept with the spending, to count a visitor's briefings) are
    # in no row of the record
    codes = {v for (v,) in rows(site, "SELECT visitor FROM wts_spending WHERE visitor != ''")}
    assert codes and not any(code in json.dumps(r) for code in codes for r in record(site))
    assert not {"visitor", "address", "ip"} & set(first)


def test_the_record_keeps_a_question_only_where_a_briefing_was_written_replayed_or_failed(settings):  # noqa: F811
    """wts-core 0.2.1 (the independent reviews' finding): a request that got no briefing (sources only, or over a
    limit) was stored nowhere before the record, so its row is kept for the figures with no question in it."""
    c, _, site, _ = site_with(settings, per_visitor_daily_questions=1)
    c.post("/api/ask", json={"question": "What have councils said about libraries, sources only?",
                             "sources_only": True})
    c.post("/api/ask", json={"question": BINS})
    c.post("/api/ask", json={"question": RECYCLING})                 # over the day's limit of one: sources only
    c.post("/api/ask", json={"question": "What about zebra crossings on the moon in 1999?",
                             "plan": {"filters": {"date_from": "1999-01-01", "date_to": "1999-12-31"}}})
    kept = [(r["outcome"], r["question"]) for r in record(site)]
    assert kept == [("sources_only", ""), ("completed", BINS), ("paused_limit", ""), ("paused_limit", "")]
    assert all(question == "" for outcome, question in kept if outcome not in ("completed", "cached", "no_records",
                                                                                "error"))


def test_the_structured_log_names_stages_and_never_the_question(asked):
    site, cfg, _ = asked
    files = sorted(cfg.logs_dir.glob("*"))
    assert [f.name for f in files] == ["briefings.jsonl"]
    lines = [json.loads(line) for line in files[0].read_text().splitlines()]
    ids = [r["id"] for r in record(site)]
    assert {line["briefing"] for line in lines} == set(ids)
    assert all(set(line) == {"at", "level", "site", "event", "briefing", "stage", "ms", "error_type"}
               and line["site"] == "councils" for line in lines)
    by_id = {i: [(e["event"], e["stage"]) for e in lines if e["briefing"] == i] for i in ids}
    assert by_id[ids[0]] == [("briefing.stage", s) for s in ("parsed", "searched", "ranked", "sources_sent",
                                                             "first_token", "written", "checked")] \
        + [("briefing.completed", None)]
    assert by_id[ids[1]][-1] == ("briefing.cached", None)
    assert lines[-1]["event"] == "briefing.error" and lines[-1]["error_type"] == "ModelDeclined"
    text = files[0].read_text().lower()
    assert "bin collections" not in text and "recycling" not in text and "testclient" not in text


def test_a_briefing_withdrawn_or_corrected_by_the_owner_is_marked_on_its_record(asked):
    site, _, bid = asked
    run = CliRunner().invoke
    (report,) = [r["id"] for r in site.replies.reports()]
    out = run(cli.app, ["reports", "close", str(report), "--public-note", "The date was wrong: it is put right."])
    assert out.exit_code == 0, out.output
    assert [r["corrected"] for r in record(site)] == [1, 0, 0]      # on the request that wrote that briefing


def test_stats_gives_the_figures_as_a_page_and_as_json(asked, monkeypatch):
    monkeypatch.setattr(cli, "CLOCK", FixedClock(datetime.now(UTC) + timedelta(minutes=1)))   # a minute later
    run = CliRunner().invoke
    page = run(cli.app, ["stats", "--since", "24h"])
    assert page.exit_code == 0, page.output
    assert page.output.startswith("# Where Councils Stand: how the briefings went")
    assert "No alert thresholds are set yet" in page.output
    found = json.loads(run(cli.app, ["stats", "--since", "24h", "--json"]).output)
    assert set(found) == {"stats", "tripped", "counts"} and found["tripped"] == []
    assert found["stats"]["period"]["questions"] == 3
    assert {k: v for k, v in found["stats"]["period"]["by_outcome"].items() if v} == {"completed": 1, "cached": 1,
                                                                                      "error": 1}
    # nothing is over a threshold while none is set: --check prints nothing and ends well
    check = run(cli.app, ["stats", "--check"])
    assert (check.exit_code, check.output) == (0, "")


def test_the_weekly_report_is_saved_proposes_thresholds_and_fails_once_one_is_crossed(asked, monkeypatch):
    _, cfg, _ = asked
    monkeypatch.setattr(cli, "CLOCK", FixedClock(datetime.now(UTC) + timedelta(days=7)))   # the week just gone
    run = CliRunner().invoke
    first = run(cli.app, ["weekly-report"])
    assert first.exit_code == 0, first.output
    page, data = (Path(line) for line in first.output.splitlines()[:2])
    assert page.parent == data.parent == cfg.reports_dir and page.suffix == ".md" and data.suffix == ".json"
    assert "No alert thresholds are set yet." in first.output and "error_rate" in first.output
    # the owner sets one, lower than the week's figure: the report is still saved, and the command fails, which
    # is what makes the timer's unit send the alert email
    (cfg.data_dir / "settings.local.toml").write_text(LOCAL + "[alerts]\nerror_rate = 0.01\n")
    second = run(cli.app, ["weekly-report"])
    assert second.exit_code == 1 and "error" in second.output.lower()
    assert page.exists() and data.exists()
    # the site's own part, the coverage, is added to a report that fails for a threshold too, once
    assert page.read_text().count("## Coverage") == 1 and json.loads(data.read_text())["coverage"]["ratings"]
    assert second.output.splitlines()[-1].startswith("Coverage: ")
    # a name the package does not know stops the report before anything is written, rather than being ignored
    (cfg.data_dir / "settings.local.toml").write_text(LOCAL + "[alerts]\nerorr_rate = 0.01\n")
    before = page.read_text()
    stopped = run(cli.app, ["weekly-report"])
    assert stopped.exit_code == 1 and "Coverage" not in stopped.output and page.read_text() == before


def test_the_weekly_report_counts_coverage_and_names_the_ratings_that_changed(asked, monkeypatch):
    """The site's own part of the report (src/councils/weekly.py): the bodies read fully, partly and not yet, from
    the directory the councils page shows, and the bodies whose rating changed since the report before."""
    _, cfg, _ = asked
    run = CliRunner().invoke
    now = datetime.now(UTC)
    monkeypatch.setattr(cli, "CLOCK", FixedClock(now + timedelta(days=7)))
    first = run(cli.app, ["weekly-report"])
    assert first.exit_code == 0, first.output
    page, data = (Path(line) for line in first.output.splitlines()[:2])
    found = json.loads(data.read_text())["coverage"]
    # the made-up record: Barnsley and Guildford are loaded, each with a gap (no meeting since March 2025), and no
    # strategic authority is
    directory = Data(cfg).directory()
    totals = directory["totals"]
    # with the strategic authorities: Wales's joint committees and the authorities agreed but not yet created
    councils = totals["councils"]
    authorities = sum(1 for r in directory["councils"] if r["type"] == "strategic_authority")
    assert authorities == totals["authorities"] + totals["joint_committees"] + 2
    assert found["counts"] == {"all": {"full": 0, "partial": 2, "not_yet": councils + authorities - 2},
                               "councils": {"full": 0, "partial": 2, "not_yet": councils - 2},
                               "authorities": {"full": 0, "partial": 0, "not_yet": authorities}}
    # the councils page's own count (which leaves out a rating no council has)
    assert {k: n for k, n in found["counts"]["councils"].items() if n} == totals["coverage"]
    assert found["at"] == (now + timedelta(days=7)).date().isoformat()
    assert (found["compared_with"], found["changed"]) == (None, [])     # nothing to compare the first with
    assert len(found["ratings"]) == councils + authorities and found["ratings"][GUILDFORD] == "partial"
    text = page.read_text()
    assert f"| Every body listed | 0 | 2 | {councils + authorities - 2:,} |" in text
    assert f"| Councils | 0 | 2 | {councils - 2:,} |" in text and f"| Strategic authorities and joint committees | 0 | 0 | {authorities} |" in text
    assert "No earlier report recorded the ratings" in text
    assert text.startswith("# Where Councils Stand: how the briefings went")          # the package's page, kept
    assert first.output.splitlines()[-1] == (f"Coverage: 0 bodies read fully, 2 partly, {councils + authorities - 2:,} "
                                             "not yet; no earlier report to compare with.")
    assert page.stat().st_mode & 0o777 == data.stat().st_mode & 0o777 == 0o600         # for the owner, as before

    # a week on, Guildford's record has gone from the store: its rating has changed, and the report says so
    store.parquet.path(cfg.parquet_dir, "meetings", GUILDFORD).unlink()
    monkeypatch.setattr(cli, "CLOCK", FixedClock(now + timedelta(days=14)))
    second = run(cli.app, ["weekly-report"])
    assert second.exit_code == 0, second.output
    page2, data2 = (Path(line) for line in second.output.splitlines()[:2])
    assert page2 != page
    later = json.loads(data2.read_text())["coverage"]
    assert later["compared_with"] == page.stem and later["counts"]["councils"]["partial"] == 1
    assert later["changed"] == [{"gss": GUILDFORD, "name": "Guildford Borough Council", "authority": False,
                                 "was": "partial", "now": "not_yet",
                                 "reasons": ["Its meetings site answers, but it hasn’t been loaded yet or failed to load."]}]
    text2 = page2.read_text()
    assert f"### Ratings changed since the report for {page.stem}" in text2
    assert ("- Guildford Borough Council (E07000209): partial to not yet. Its meetings site answers, but it hasn’t "
            "been loaded yet or failed to load.") in text2
    assert second.output.splitlines()[-1].endswith(f"; 1 ratings changed since {page.stem}.")
    # the same week written again compares with the same earlier report, not with itself
    again = run(cli.app, ["weekly-report"])
    assert json.loads(data2.read_text())["coverage"] == later and again.output == second.output
    assert page2.read_text() == text2

    # an earlier week written again keeps the coverage it had: today's ratings are not that week's
    earlier = run(cli.app, ["weekly-report", "--week", page.stem])
    assert earlier.exit_code == 0, earlier.output
    assert json.loads(data.read_text())["coverage"] == found and page.read_text() == text
    # and a week whose report never had it says so, rather than give today's
    never = run(cli.app, ["weekly-report", "--week", "2026-W01"])
    assert never.exit_code == 0 and never.output.splitlines()[-1] == "Coverage: not recorded for this week."
    old = cfg.reports_dir / "2026-W01.md"
    assert "Coverage was not recorded when this week's report was first written" in old.read_text()
    assert json.loads(old.with_suffix(".json").read_text())["coverage"] is None


def test_tidy_deletes_what_the_privacy_page_says_is_deleted(asked, monkeypatch):
    site, cfg, _ = asked
    run = CliRunner().invoke
    old_copy = cfg.data_dir / "state.pre-wts-core.2020-01-01.db"
    old_copy.write_bytes(b"x")
    quiet = run(cli.app, ["tidy"])
    assert quiet.exit_code == 0, quiet.output
    assert rows(site, "SELECT count(*) FROM wts_spending WHERE visitor != ''") != [(0,)]   # today's stay
    assert len(record(site)) == 3

    # fourteen months on: the day's visitors' codes are forgotten, the record is past its thirteen months, and
    # the copy of the database made before the one-off import is older than any backup
    later = FixedClock(datetime.now(UTC) + timedelta(days=430))
    monkeypatch.setattr(cli, "CLOCK", later)
    out = run(cli.app, ["tidy"])
    assert out.exit_code == 0, out.output
    assert rows(site, "SELECT count(*) FROM wts_spending WHERE visitor != ''") == [(0,)]
    assert rows(site, "SELECT count(*) FROM wts_spending") != [(0,)]          # the spending itself is kept
    assert record(site) == []
    assert not old_copy.exists()
    # (what the same command does to the tables the site kept before the shared package: tests/test_import.py)


def test_propose_questions_never_proposes_a_briefing_hidden_withdrawn_or_under_an_open_report(settings, monkeypatch):  # noqa: F811
    """wts-core 0.3.0, `councils propose-questions`:
    the site says which saved briefings' questions are never proposed as test questions (``cli._never_proposed``),
    as its briefing page decides what to show. Four briefings, each written and each flagged by the checks (the
    stand-in model adds a loaded word and a sentence with no citation), so each is a candidate: one is left alone,
    one is hidden by its own address, one is withdrawn, and one has a report about it that is still open. Only the
    first is proposed. And a briefing that cites a council's minutes is not proposed while that council's page is
    hidden, and is again once it is shown."""
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(settings.data_dir))
    (settings.data_dir / "settings.local.toml").write_text(LOCAL)
    c, _, site, _ = site_with(settings, per_visitor_daily_questions=20)
    ids = {}
    for name in ("left alone", "hidden", "withdrawn", "reported"):
        final = events(c.post("/api/ask", json={"question": f"{BINS[:-1]}, {name}?"}))[-1]
        assert final["type"] == "final", final
        ids[name] = final["briefing_id"]
    run = CliRunner().invoke
    assert run(cli.app, ["hide", f"/b/{ids['hidden']}", "--note", "A concern about it is being decided."]).exit_code == 0
    assert run(cli.app, ["withdraw", "--reason", "It gave the wrong year.", "--", ids["withdrawn"]]).exit_code == 0
    assert c.post("/api/report", json={"kind": "error", "message": "The year in this briefing is wrong.",
                                       "page": f"/b/{ids['reported']}"}).status_code == 200

    # the site's own answer, for each, without leaning on the record's marks (withdrawn, corrected, reported)
    assert {name: cli._never_proposed(bid) for name, bid in ids.items()} == {
        "left alone": False, "hidden": True, "withdrawn": True, "reported": True}
    assert cli._never_proposed("noSuchBrief") is True

    def proposed(to: Path) -> str:
        out = run(cli.app, ["propose-questions", "--since", "24h", "--to", str(to)])
        assert out.exit_code == 0, out.output
        return Path(out.output.splitlines()[0]).read_text()

    text = proposed(settings.data_dir / "first")
    assert f"saved as {ids['left alone']}" in text and "left alone?" in text
    for name in ("hidden", "withdrawn", "reported"):
        assert ids[name] not in text and f"{name}?" not in text, name

    # hidden because of what it cites: the briefing was written from Barnsley's minutes
    assert run(cli.app, ["hide", f"/councils/{BARNSLEY}", "--note", "A concern is being decided."]).exit_code == 0
    assert cli._never_proposed(ids["left alone"]) is True
    assert ids["left alone"] not in proposed(settings.data_dir / "while-hidden")
    assert run(cli.app, ["unhide", f"/councils/{BARNSLEY}"]).exit_code == 0
    assert cli._never_proposed(ids["left alone"]) is False
    # and a report once closed no longer keeps the site from proposing it (the record still does: it was reported)
    (report,) = [r["id"] for r in site.replies.reports()]
    assert run(cli.app, ["reports", "close", str(report)]).exit_code == 0
    assert cli._never_proposed(ids["reported"]) is False
    assert ids["reported"] not in proposed(settings.data_dir / "after-closing")


def only_numbers(value) -> bool:
    """Whether a part of the check's answer holds numbers, yes or no and nothing else, however it is nested."""
    if isinstance(value, dict):
        return all(only_numbers(v) for v in value.values())
    if isinstance(value, list):
        return all(only_numbers(v) for v in value)
    return value is None or isinstance(value, (bool, int, float))


def test_the_familys_check_gets_the_newest_weekly_reports_totals_and_no_question(asked, monkeypatch):
    """wts-core 0.3.0: the check's answer carries the totals of the newest weekly report the site has saved
    (``latest_week_figures``): the week's name and numbers. The weekly report itself, on the server, quotes
    readers' questions (those that found no records, the themes); none of that is in the check's answer."""
    site, cfg, _ = asked
    monkeypatch.setenv("COUNCILS_CHECK_TOKEN", "the-family-token")
    with_token = {"Authorization": "Bearer the-family-token"}
    later = FixedClock(datetime.now(UTC) + timedelta(days=7))               # the week just gone
    monkeypatch.setattr(cli, "CLOCK", later)
    c = TestClient(create_app(cfg, clock=later))
    assert c.get("/api/check", headers=with_token).json()["weekly"] == {"week": None, "figures": {}}

    saved = CliRunner().invoke(cli.app, ["weekly-report"])
    assert saved.exit_code == 0, saved.output
    page = Path(saved.output.splitlines()[0])
    answer = c.get("/api/check", headers=with_token)
    weekly = answer.json()["weekly"]
    assert set(weekly) == {"week", "figures"} and weekly["week"] == page.stem
    assert re.fullmatch(r"\d{4}-W\d{2}", weekly["week"])
    assert weekly["figures"]["questions"] == 3
    assert {k: v for k, v in weekly["figures"]["by_outcome"].items() if v} == {"completed": 1, "cached": 1, "error": 1}
    assert only_numbers(weekly["figures"])
    text = answer.text.lower()
    assert "bin collections" not in text and "recycling" not in text and "the-family-token" not in text


def test_every_command_the_timers_run_is_one_the_site_has():
    """deploy/*.service run `councils <command>` in the container: each must exist, with the options given."""
    run = CliRunner().invoke
    seen = set()
    for unit in sorted((ROOT / "deploy").glob("*.service")):
        for command in re.findall(r" app councils (.+)$", unit.read_text(), re.M):
            name, *rest = command.split()
            seen.add(name)
            help_text = run(cli.app, [name, "--help"])
            assert help_text.exit_code == 0, f"{unit.name}: no command `councils {name}`"
            for option in [word for word in rest if word.startswith("--")]:
                assert option in help_text.output, f"{unit.name}: `councils {name}` has no {option}"
    assert seen == {"update", "backup", "backup-check", "weekly-report", "tidy", "topics"}
    # (that deploy/update.sh installs every unit, and when: tests/test_deploy.py)


def test_the_familys_check_gets_counts_and_ages_and_nothing_a_reader_wrote(settings, monkeypatch):  # noqa: F811
    """GET /api/check (wts-core docs/adr/0010): not there until the site has the family's token; then only for
    whoever presents it. A question asked with the token is written afresh, and kept apart from readers'."""
    c, _, site, _ = site_with(settings)
    assert c.get("/api/check").status_code == 404 and c.get("/api/check").json() == {"detail": "Not Found"}
    assert c.get("/api/check", headers={"Authorization": "Bearer anything"}).status_code == 404

    monkeypatch.setenv("COUNCILS_CHECK_TOKEN", "the-family-token")
    clock = FixedClock(datetime.now(UTC))
    fake = FakeClient()
    app = create_app(settings, pipeline=Pipeline(settings, Engine(settings, HashingEmbedder(64), TODAY),
                                                 model=as_model(fake), today=TODAY), clock=clock)
    c, site = TestClient(app), app.state.councils
    assert c.get("/api/check").status_code == 401
    assert c.get("/api/check", headers={"Authorization": "Bearer wrong"}).json() == {}
    with_token = {"Authorization": "Bearer the-family-token"}
    c.post("/api/ask", json={"question": BINS})
    c.post("/api/report", json={"kind": "error", "message": "The date in this briefing is wrong.", "page": "",
                                "contact": "reader@example.org"})
    # the check's own question: never from the cache (it would prove nothing on six nights in seven)
    for _ in range(2):
        final = events(c.post("/api/ask", json={"question": BINS}, headers=with_token))[-1]
        assert final["type"] == "final" and not final.get("cached")
    assert len(fake.calls) == 3
    assert [r["kind"] for r in record(site)] == ["reader", "check", "check"]

    clock.advance(minutes=5)
    answer = c.get("/api/check", headers=with_token)
    assert answer.status_code == 200
    body = answer.json()
    # wts-core 0.3.0, `cli.latest_week_figures(db)` and `check_route(..., weekly=…)`: the answer has one
    # more key, the newest weekly report's totals, from which the charity's nightly check writes the family's
    # weekly summary without reaching the server. No weekly report has been saved here yet.
    assert set(body) == {"site", "at", "versions", "waiting", "backups", "figures", "weekly"}
    assert body["site"] == "councils" and body["weekly"] == {"week": None, "figures": {}}
    # and one more count since the privacy plan of December 2026 (docs/DECISIONS.md, 59): how many of the open
    # reports are complaints about how information is handled, which the law says are acknowledged within 30 days.
    # The reader's report above is not one.
    assert body["waiting"] == {"reports": 1, "statements": 0, "hidden": 0, "oldest_working_days": 0,
                               "complaints": 0}
    assert set(body["backups"]) == {"newest_hours", "offsite_hours", "offsite_ok"}
    assert body["figures"]["briefings"] == 1 and body["figures"]["checks"] == 2 and body["figures"]["errors"] == 0
    assert "bin collections" not in answer.text and "reader@example.org" not in answer.text
    assert "the-family-token" not in answer.text

    # A complaint about how the site handles someone's information is a report of a kind of its own
    # ("data-protection"), counted apart while it is open, and again as a count only: never a word of it
    sent = c.post("/api/report", json={"kind": "data-protection", "contact": "complainer@example.org",
                                       "message": "You kept my canary-complaint address after closing my report."})
    assert sent.status_code == 200
    answer = c.get("/api/check", headers=with_token)
    assert (answer.json()["waiting"]["reports"], answer.json()["waiting"]["complaints"]) == (2, 1)
    assert "canary-complaint" not in answer.text and "complainer@example.org" not in answer.text
    (complaint,) = [r for r in site.replies.reports() if r["kind"] == "data-protection"]
    assert complaint["contact"] == "complainer@example.org"       # stored, with the address to acknowledge it at
    site.replies.close(complaint["id"], outcome="resolved", note="Acknowledged and answered.")
    waiting = c.get("/api/check", headers=with_token).json()["waiting"]
    assert (waiting["reports"], waiting["complaints"]) == (1, 0)      # open ones only
    # a kind there is not is still refused, the sister sites' older words for other things among them
    for kind in ("complaint", "privacy", "privacy-complaint"):
        assert c.post("/api/report", json={"kind": kind, "message": "No such kind is taken."}).status_code == 422


def test_the_report_form_offers_the_complaint_about_how_information_is_handled():
    """The family glossary's "The Corrections page": the choice, after "Remove a private person's details" and
    before "Something else", with the hint shown when it is chosen (web/src/components/ReportForm.tsx, whose own
    test, web/src/__tests__/statements.test.tsx, renders it and sends one)."""
    from pathlib import Path

    form = (Path(__file__).parents[1] / "web" / "src" / "components" / "ReportForm.tsx").read_text(encoding="utf-8")
    assert re.findall(r'<option value="([a-z-]+)">', form) == ["error", "unfair", "statement", "takedown",
                                                                "data-protection", "other"]
    assert '<option value="data-protection">A complaint about how we handle your information</option>' in form
    assert ('"data-protection":\n    "Tell us what happened. We acknowledge every complaint within 30 days, keep you '
            'told of progress and tell you the outcome.",') in form
    assert '{HINT[kind]}' in form                                     # the hint of whichever choice is made
