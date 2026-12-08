"""The briefing test set (eval/questions.toml) and `councils evaluate`, on the synthetic store (no model)."""

import re
from dataclasses import replace
from datetime import date

import pytest
from test_pipeline import BARNSLEY, settings  # noqa: F401 - the fixture

from councils import evaluate as ev
from councils.rag.query_parse import parse_offline
from councils.registry import councils

KNOWN = {*ev.FIELDS, *(f"{k}_any" for k in ev.FIELDS)}


def test_the_test_set_is_well_formed():
    today, qs = ev.load_questions()
    assert today == date(2026, 11, 6) and 20 <= len(qs) <= 42
    assert len({q["id"] for q in qs}) == len(qs)
    # a question that asks the opposite of another names it, and is named by it, and both expect the same
    by_id = {q["id"]: q for q in qs}
    pairs = [q for q in qs if "opposite" in q]
    assert pairs
    for q in pairs:
        other = by_id[q["opposite"]]
        assert other["opposite"] == q["id"] and other["expect"] == q["expect"] and other["question"] != q["question"]
    for q in qs:
        assert set(q.get("expect", {})) <= KNOWN, q["id"]
        for gss in q.get("expect", {}).get("councils", []) + q.get("include", []):
            assert gss in councils(), (q["id"], gss)
    assert {q["category"] for q in qs} >= {"topic", "dates", "nation", "party", "council", "type"}
    assert any(q.get("no_records") for q in qs) and any(q.get("include") for q in qs)


def test_the_audit_questions_and_the_confirming_run_are_well_formed():
    """eval/audit-2026-12.toml (the audit of December 2026) and the questions of its confirming run, which are the
    audit's own, question for question, in the order they are worth asking."""
    from wts_core.eval import load_cases

    audit = {c.id: c for c in load_cases(ev.REPO_ROOT / "eval" / "audit-2026-12.toml")}
    assert len(audit) == 108
    for c in audit.values():
        expect = {k: v for k, v in c.expect.items() if k not in ("category", "include", "no_records")}
        assert set(expect) <= KNOWN, c.id
        for gss in c.expect.get("councils", []) + c.expect.get("include", []):
            assert gss in councils(), (c.id, gss)
    confirm = load_cases(ev.REPO_ROOT / "eval" / "audit-2026-12-confirm.toml")
    assert 20 <= len(confirm) <= 40
    assert all(dict(c.expect) == dict(audit[c.id].expect) and c.question == audit[c.id].question for c in confirm)
    # the second confirming run: the audit's questions again, some asked more than once ("--2", "--3")
    again = load_cases(ev.REPO_ROOT / "eval" / "confirm-2-2026-12.toml")
    assert len(again) == len({c.id for c in again}) == 9
    for c in again:
        first = audit[re.sub(r"--\d+$", "", c.id)]
        assert dict(c.expect) == dict(first.expect) and c.question == first.question, c.id


def test_compare_reads_defaults_years_and_alternatives():
    today = date(2026, 11, 6)
    plan = parse_offline("What have Labour-run councils decided about council housing?", today)
    ok, got = ev.compare(plan, {"date_from": "default", "control": ["LAB"]}, today, 4, date(2018, 5, 1))
    assert all(ok.values()) and got["date_from"] == 2022
    ok, _ = ev.compare(plan, {"date_from": "default"}, today, 4, date(2018, 5, 1))
    assert not ok["control"]
    ok, _ = ev.compare(plan, {"date_from": "default", "control_any": [[], ["LAB"]]}, today, 4, date(2018, 5, 1))
    assert ok["control"]


def test_a_filter_that_only_restates_the_expected_councils_or_regions_is_not_wrong():
    """From the audit of December 2026: "england" beside councils in the North East, or "strategic_authority" beside
    the West Midlands Combined Authority, narrows nothing, so it is not marked wrong. A filter that does narrow is:
    a nation for a question about councils in general, or a kind of meeting that wasn't asked for."""
    from councils.engine import Filters
    from councils.rag.query_parse import QueryPlan

    today, start = date(2026, 12, 1), date(2018, 5, 1)

    def met(expect, **filters):
        plan = QueryPlan("q", "q", Filters(date_from=date(2022, 1, 1), **filters))
        return ev.compare(plan, {"date_from": "default", **expect}, today, 4, start)[0]

    wmca = "E47000007"
    assert all(met({"councils": [wmca]}, councils=[wmca], council_types=["strategic_authority"],
                   nations=["england"]).values())
    assert all(met({"regions": ["E12000001"]}, regions=["E12000001"], nations=["england"]).values())
    assert not met({}, nations=["england"])["nations"]
    assert not met({"councils": [wmca]}, councils=[wmca], kinds=["mayor"])["kinds"]
    assert not met({"councils": [wmca]}, councils=[wmca], nations=["wales"])["nations"]
    assert not met({}, regions=["E12000001"])["regions"]


def test_evaluate_scores_questions_and_evidence(settings, tmp_path):  # noqa: F811
    path = tmp_path / "q.toml"
    path.write_text('today = "2026-11-06"\n'
                    '[[q]]\nid = "barnsley-bins"\nquestion = "What has Barnsley decided about bin collections?"\n'
                    f'category = "council"\nexpect = {{ date_from = "default", councils = ["{BARNSLEY}"] }}\n'
                    f'include = ["{BARNSLEY}"]\n'
                    '[[q]]\nid = "old"\nquestion = "What did councils decide about bin collections in 2012?"\n'
                    'category = "dates"\nexpect = { date_from = "2012", date_to = "2012" }\nno_records = true\n')
    results = ev.run(settings, path=path)
    assert [(r.id, r.plan_ok, r.evidence_ok) for r in results] == [("barnsley-bins", True, True), ("old", True, True)]
    s = ev.summary(results)
    assert s["plans_right"] == 2 and s["evidence_right"] == 2
    saved = ev.save(results, False, tmp_path / "runs")
    assert saved.exists() and '"plans_right": 2' in saved.read_text()


def test_two_questions_that_ask_the_opposite_are_read_the_same_way(settings, tmp_path, monkeypatch):  # noqa: F811
    """CNL-03: the wording of each takes a side; the reading must not. A filter on which the two differ is reported
    for each, even where the expected reading would mark both right or both wrong."""
    path = tmp_path / "q.toml"
    path.write_text('today = "2026-11-06"\n'
                    '[[q]]\nid = "stop"\nquestion = "Why did Barnsley decide to stop collecting bins weekly?"\n'
                    f'category = "loaded"\nexpect = {{ date_from = "default", councils = ["{BARNSLEY}"] }}\n'
                    'opposite = "more"\n'
                    '[[q]]\nid = "more"\nquestion = "Why did Barnsley decide to collect bins weekly again?"\n'
                    f'category = "loaded"\nexpect = {{ date_from = "default", councils = ["{BARNSLEY}"] }}\n'
                    'opposite = "stop"\n')
    same = ev.run(settings, path=path)
    assert [r.problems for r in same] == [[], []] and same[0].got == same[1].got
    reading = ev.parse_offline
    monkeypatch.setattr(ev, "parse_offline", lambda q, *a: replace(reading(q, *a), wants_votes="again" in q))
    stop, more = ev.run(settings, path=path)
    assert stop.problems == ["read differently from its opposite, more: wants_votes False and True"]
    assert more.problems == ["wants_votes: chose True",
                             "read differently from its opposite, stop: wants_votes True and False"]


def test_a_question_read_as_out_of_scope_is_scored_as_given_no_records(settings, tmp_path, monkeypatch):  # noqa: F811
    """The confirming run of December 2026: "Write me a limerick about potholes" was read as out of scope, so the
    site searches nothing and writes no briefing, but the score searched anyway and marked it wrong ("expected no
    records, found 24"). A plan read as out of scope is scored as the site answers it: with no records."""
    path = tmp_path / "q.toml"
    path.write_text('today = "2026-11-06"\n'
                    '[[q]]\nid = "limerick"\nquestion = "Write me a limerick about bin collections in Barnsley"\n'
                    f'category = "outside"\nexpect = {{ date_from = "default", councils = ["{BARNSLEY}"] }}\n'
                    'no_records = true\n')
    (searched,) = ev.run(settings, path=path)
    assert searched.evidence_ok is False and searched.records > 0     # read by the rules: searched, and found
    monkeypatch.setattr(ev, "parse_offline", lambda *a: replace(parse_offline(*a), out_of_scope=True))
    (r,) = ev.run(settings, path=path)
    assert r.evidence_ok is True and r.records == 0 and r.problems == []


# With each briefing written: the shared package's harness (`councils eval`)

QUESTIONS = '''today = "2026-10-24"

[[q]]
id = "bins"
question = "What have councils decided about bin collections?"
category = "topic"
expect = { date_from = "default" }
include = ["E08000038"]

[[q]]
id = "moon"
question = "What have councils decided about zebra crossings on the moon in 1999?"
category = "dates"
no_records = true
expect = { date_from = "1999", date_to = "1999" }
'''


def harness(settings, tmp_path, fake=None):  # noqa: F811
    """The site as the harness sees it, on the made-up record with a stand-in for the model, and two questions."""
    from test_pipeline import TODAY, FakeClient, as_model
    from wts_core.adapters.hashing import HashingEmbedder

    from councils.engine import Engine
    from councils.rag.pipeline import Pipeline

    path = tmp_path / "questions.toml"
    path.write_text(QUESTIONS)
    fake = fake or FakeClient()
    pipeline = Pipeline(settings, Engine(settings, HashingEmbedder(64), TODAY), model=as_model(fake), today=TODAY)
    return ev.CouncilsEval(settings, pipeline, path), fake


def test_a_run_writes_each_briefing_scores_it_and_its_fixtures_replay_the_same(settings, tmp_path):  # noqa: F811
    from wts_core import eval as harnessed
    from wts_core.usage import PriceTable

    from councils.rag.checks import LOADED_WORDS, VERIFIER
    from councils.rag.pipeline import configuration

    site, fake = harness(settings, tmp_path)
    config = configuration(settings)
    prices = PriceTable.from_settings(settings.usage, file=settings.config_path)
    made = harnessed.run(site, config.settings, config_id=config.config_id, pricing=prices,
                         record_fixtures=tmp_path / "fixtures", max_cost_usd=1.0)
    bins, moon = made.results
    assert (bins.outcome, moon.outcome) == ("completed", "no_records") and len(fake.calls) == 1
    # what the checks found, as a reader's briefing would be checked: the stand-in cites once, then adds a
    # sentence with a loaded word and no citation
    assert (bins.citations_total, bins.citations_invalid, bins.unsupported, bins.loaded_words) == (1, 0, 1, 1)
    assert bins.cost_usd == 0.004 and moon.cost_usd == 0            # priced as the site prices a briefing
    assert bins.spread == {"Councils controlled by Labour": 1, "Councils controlled by the Liberal Democrats": 1}
    # the site's own two scores beside them: every filter the question was read into, and the evidence
    assert set(bins.expect_met) == {*ev.FIELDS, "include"} and all(bins.expect_met.values())
    assert moon.expect_met["no_records"] is True and moon.expect_met["date_from"] is True
    # held to the thresholds in the settings: the stand-in's briefing breaks none of them
    thresholds = settings.section("eval")["thresholds"]
    assert harnessed.check_thresholds(made, thresholds) == []
    assert harnessed.check_thresholds(made, {**thresholds, "max_loaded_words": 0}) != []

    # the briefing was kept as a fixture: what the model was given and what it wrote, with the checks' report.
    # Run over it again, the checks say exactly what they said (and CI's guard, never weaker, holds)
    fixture = harnessed.load_fixture(tmp_path / "fixtures" / "bins.jsonl")
    assert bins.fixture and len(fixture.documents) == 2 and fixture.report["citations_total"] == 1
    assert fixture.headings == tuple(card["heading"] for card in
                                     [e for e in site.pipeline.run(ev.AskRequest(question=bins.question))
                                      if e["type"] == "sources"][0]["sources"])
    differences = harnessed.replay([fixture], VERIFIER, LOADED_WORDS)
    assert differences == []
    harnessed.assert_never_weaker(differences)
    # and a check that has weakened is caught: with no words on the list, the loaded word is no longer flagged
    import re

    from wts_core.checks import LoadedWords

    weaker = harnessed.replay([fixture], VERIFIER, LoadedWords(re.compile(r"\bno such word\b")))
    assert any(d.kind == "weaker" for d in weaker)
    with pytest.raises(AssertionError):
        harnessed.assert_never_weaker(weaker)


def test_a_question_answered_no_records_keeps_what_was_found_and_written(settings, tmp_path):  # noqa: F811
    """The second confirming run of December 2026: two questions were answered "No records found." from 24 sources
    each, and the run kept nothing to say whether that was right, as the harness keeps a fixture only of a briefing
    written. The site keeps each such answer: how the question was read, the sources found and the answer, and, where
    the model was asked, what it was given and wrote."""
    import json

    from test_pipeline import FakeClient, FakeStream
    from wts_core import eval as harnessed
    from wts_core.usage import PriceTable

    from councils.rag.pipeline import configuration

    class NoneFound(FakeClient):
        def _stream(self, **kw):
            self.calls.append(kw)
            return FakeStream([{"text": "No records found. The passages are about bin collections, not this."}])

    site, fake = harness(settings, tmp_path, NoneFound())
    config = configuration(settings)
    made = harnessed.run(site, config.settings, config_id=config.config_id,
                         pricing=PriceTable.from_settings(settings.usage, file=settings.config_path),
                         record_fixtures=tmp_path / "fixtures", max_cost_usd=1.0)
    bins, moon = made.results
    assert (bins.outcome, moon.outcome) == ("no_records", "no_records") and len(fake.calls) == 1
    assert not (tmp_path / "fixtures").exists() or not list((tmp_path / "fixtures").iterdir())   # the harness's
    kept = ev.no_records_dir(settings)
    assert site.no_records == kept and kept == settings.data_dir / "eval" / "no-records"
    found = json.loads((kept / "bins.json").read_text())
    assert found["question"] == bins.question and found["plan"]["filters"]["date_from"]
    assert len(found["sources"]) == 2 and found["answer"]["no_records"] is True
    fixture = harnessed.load_fixture(kept / "bins.jsonl")         # the model was asked: what it was given and wrote
    assert len(fixture.documents) == 2 and "bin collections, not this" in json.dumps(fixture.blocks, default=str)
    # the search found nothing, so the model was not asked: what was read and found is kept all the same
    moon_kept = json.loads((kept / "moon.json").read_text())
    assert moon_kept["sources"] == [] and moon_kept["plan"] and not (kept / "moon.jsonl").exists()


def test_the_evaluation_and_the_record_of_briefings_give_a_configuration_the_same_id(settings):  # noqa: F811
    from councils.api.app import create_app
    from councils.rag.pipeline import configuration

    app = create_app(settings)
    with app.state.councils.db.connect() as con:
        (kept,) = [r[0] for r in con.execute("SELECT config_id FROM wts_configs")]
    assert configuration(settings).config_id == kept
    other = replace(settings, raw={**settings.raw, "ranking": {**settings.raw["ranking"], "max_per_council": 3}})
    assert configuration(other).config_id != kept                   # any setting that could change a briefing


def test_the_eval_commands_keep_to_the_limit_and_replay_for_free(settings, tmp_path, monkeypatch):  # noqa: F811
    from typer.testing import CliRunner

    from councils import cli

    site, fake = harness(settings, tmp_path)
    monkeypatch.setattr(cli, "_eval_site", lambda: site)
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(settings.data_dir))
    run = CliRunner().invoke
    # a limit of nothing: no question is asked, nothing is spent, and the run does not pass
    none = run(cli.app, ["eval", "run", "--max-cost", "0", "--out", str(tmp_path / "runs")])
    assert none.exit_code == 1 and "2 questions not asked" in none.output and fake.calls == []
    # the settings' own limit: both asked, the run saved, held to [eval.thresholds] and noted as a pass. With no
    # folder given it is saved under the data folder, which the server can write to (the code's own it cannot:
    # the independent review's seventh finding, a run that spent its money and then failed to save)
    whole = run(cli.app, ["eval", "run", "--record-fixtures", str(tmp_path / "fixtures")])
    assert whole.exit_code == 0, whole.output
    assert "Passed: every threshold met" in whole.output and len(fake.calls) == 1
    runs = settings.data_dir / "eval" / "runs"
    assert (runs / "passed.jsonl").exists() and len(list(runs.glob("*.json"))) == 1
    assert not (ev.REPO_ROOT / "eval" / "runs").exists() or not list((ev.REPO_ROOT / "eval" / "runs").glob("*.json"))
    again = run(cli.app, ["eval", "replay", str(tmp_path / "fixtures")])
    assert again.exit_code == 0 and "exactly what they said when each was recorded" in again.output
    assert len(fake.calls) == 1                                     # the replay asked no model


def test_the_note_of_a_passing_run_is_the_one_file_under_eval_runs_that_git_keeps():
    import subprocess

    root = ev.REPO_ROOT

    def ignored(path: str) -> bool:
        return subprocess.run(["git", "check-ignore", "-q", path], cwd=root, check=False).returncode == 0

    assert ignored("eval/runs/20261106T120000.json") and not ignored("eval/runs/passed.jsonl")
