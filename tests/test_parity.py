"""The site on the shared package (wts-core) gives what its own code gave before.

tests/golden/ holds what the site's code gave on 14 November 2026, before the switch, for the scenarios in
tests/golden/shared.py. Each test here plays the same scenario to the site as it is now and compares. Where the
two differ on purpose, the difference is asserted and said why: nothing is skipped.
"""

from __future__ import annotations

import copy
import dataclasses
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "golden"))

import pytest  # noqa: E402
import seo  # noqa: E402
import shared  # noqa: E402

from councils import config  # noqa: E402
from councils.config import REPO_ROOT  # noqa: E402

# The writing model is Claude Sonnet 5.5. It was Sonnet 5.6 for a day (docs/DECISIONS.md, 91 and 92), and the price
# table added for that stays in the settings. The recordings were made
# with Sonnet 5.5, when its cached reading was entered at $0.20 a million tokens, not the $0.10 it costs. They stay as
# they were recorded: every test here reads the settings through ``load_settings`` below, which checks what the file
# says now and gives the model and the price of then, so that nothing else can have changed unseen.
MODEL_ADDED, MODEL_THEN = "claude-sonnet-5-6", "claude-sonnet-5-5"
PRICES_NOW = {"price_input_per_mtok": 2.0, "price_output_per_mtok": 10.0, "price_cache_read_per_mtok": 0.1}


def models_then(raw: dict) -> dict:
    """A settings file's contents with the writing model, and the prices of its tables, as they were recorded."""
    raw = copy.deepcopy(raw)
    if raw.get("answer", {}).get("model") == MODEL_ADDED:
        raw["answer"]["model"] = MODEL_THEN
    models = raw.get("usage", {}).get("models", {})
    if MODEL_ADDED in models:
        assert models.pop(MODEL_ADDED) == PRICES_NOW == models[MODEL_THEN]
        models[MODEL_THEN] = {**PRICES_NOW, "price_cache_read_per_mtok": 0.2}
    return raw


def load_settings(*args, **overrides):
    now = config.load_settings(*args, **overrides)
    return dataclasses.replace(now, raw=models_then(now.raw))


def stored(value, tmp: Path):
    """As the recorder wrote it: the scenario's own folder as "<tmp>", the repository as "<root>"."""
    return shared.plain(value, (tmp, "<tmp>"), (REPO_ROOT, "<root>"))


# Settings: no difference but the measurement switch, [ads] (below)


@pytest.mark.parametrize("case", shared.read("settings.json"), ids=lambda case: case["name"])
def test_settings_resolve_as_before(case, tmp_path):
    tmp = tmp_path.resolve()
    env = {k: v.replace("<tmp>", str(tmp)) for k, v in case["env"].items()}
    if case.get("local"):
        (tmp / "with-local").mkdir(exist_ok=True)
        (tmp / "with-local" / "settings.local.toml").write_text(case["local"])
    argument = None
    if case["config"] != "real":
        path = tmp / "sample.toml"
        path.write_text(case["config"].format(data_dir=case["data_dir"].replace("<tmp>", str(tmp))))
        if case.get("as_argument"):
            argument = path
        else:
            env["COUNCILS_CONFIG"] = str(path)
    s = load_settings(argument, env, **case.get("overrides", {}))
    now = stored(shared.settings_given(s), tmp)
    # The one section added on purpose: the measurement switch, [ads], on 21 November 2026 (docs/DECISIONS.md, 36),
    # after the recording. It ships off with no tag; a file without it reads as an empty table, since the server may
    # set it from deploy/.env (COUNCILS_ADS_MEASUREMENT, COUNCILS_ADS_TAG).
    assert now["raw"].pop("ads") == ({"measurement": False, "tag": ""} if case["config"] == "real" else {})
    # And [documents], added on 29 November 2026 (docs/DECISIONS.md, 40): minutes published only as scanned images
    # are read by OCR, with a limit on a document's pages, another on the pages read in one run, and the languages
    # to read with. A file without it has no such section, and the code's own defaults are the same.
    assert now["raw"].pop("documents", {}) == (
        {"ocr": True, "ocr_max_pages": 80, "ocr_max_pages_a_run": 1500, "ocr_languages": "eng"}
        if case["config"] == "real" else {})
    if case["config"] == "real":
        if "[usage.models." in case.get("local", ""):
            a_local_table_of_prices_adds_to_the_sites(now, case["gives"])
        added_to_the_settings_file(now, case["gives"])
    assert now == case["gives"]


def a_local_table_of_prices_adds_to_the_sites(now: dict, golden: dict) -> None:
    """wts-core 0.2.1: a server can price one model in its own settings. The server's local file is
    laid over the site's two levels deep, so a local ``[usage.models."…"]`` adds that model to the site's table of
    prices, where it replaced the whole table (and, with strict prices, stopped the site from starting: the
    independent review's second finding). The recorded case has such a table: what it gave was the local model
    alone; now it is the site's models with the local one among them. Everything else resolves as it did."""
    import tomllib

    from councils.config import REPO_ROOT

    site = models_then(tomllib.loads((REPO_ROOT / "config" / "settings.toml").read_text()))["usage"]["models"]
    for usage, was in ((now["usage"], golden["usage"]), (now["raw"]["usage"], golden["raw"]["usage"])):
        local = was["models"]
        assert local and not set(local) & set(site)
        assert usage["models"] == {**site, **local}
        usage["models"] = dict(local)


# Sections config/settings.toml has gained with the shared package, each for something the site did not do before:
# the structured log's limits, the alert thresholds (empty until the owner sets them), and the evaluation harness's.
NEW_SECTIONS = ("logs", "alerts", "eval", "topics")


def added_to_the_settings_file(now: dict, golden: dict) -> None:
    """Take out of what the real settings file gives now what it has gained since the goldens were recorded, each
    addition checked: everything else in the file must resolve as it did."""
    # an unknown model: the site's settings have an entry of their own for every model they name. The
    # briefing model had none and took the base prices; its own entry has the same three figures.
    for usage in (now["usage"], now["raw"]["usage"]):
        base = {k: usage[k] for k in ("price_input_per_mtok", "price_output_per_mtok", "price_cache_read_per_mtok")}
        if "claude-sonnet-5-5" in usage["models"] and "claude-sonnet-5-5" not in golden["usage"]["models"]:
            assert usage["models"].pop("claude-sonnet-5-5") == base == {
                "price_input_per_mtok": 2.0, "price_output_per_mtok": 10.0, "price_cache_read_per_mtok": 0.2}
    # what a run of the test set may spend ([eval], new with the shared package, so the goldens hold none of it) is
    # $3, not the $2 it was written in at: the owner raised it on 19 November 2026, after the whole set on the real
    # archive cost $2.12 (docs/EVALUATION.md)
    assert now["raw"]["eval"]["max_cost_usd"] == 3.0
    for section in NEW_SECTIONS:
        assert section not in golden["raw"]
        now["raw"].pop(section, None)
    # prompt caching is a setting ([answer] cache_instructions, on as before); and how alike two
    # questions must be to be one theme in the weekly report, which is new with the record of briefings
    for section, key, value in (("answer", "cache_instructions", "short"), ("embedding", "theme_similarity", 0.8)):
        for given in (now[section], now["raw"][section]):
            assert key not in golden[section] and given.pop(key) == value
    # a visitor's daily allowance of new briefings went from 30 to 8 in November 2026, after an audit found one
    # visitor could spend 1.5 times the daily cap; a local file or an override that sets it still wins
    for given, was in ((now["usage"], golden["usage"]), (now["raw"]["usage"], golden["raw"]["usage"])):
        if was.get("per_visitor_daily_questions") == 30:
            assert given["per_visitor_daily_questions"] == 8
            given["per_visitor_daily_questions"] = 30
    # and a briefing in progress is reserved at $0.25, not $0.15, which was below what 16,000 tokens of output
    # alone can cost ($0.16): eight written at once could pass the caps
    for given, was in ((now["usage"], golden["usage"]), (now["raw"]["usage"], golden["raw"]["usage"])):
        if was.get("briefing_estimate_usd") == 0.15:
            assert given["briefing_estimate_usd"] == 0.25
            given["briefing_estimate_usd"] = 0.15
    # and the site's daily spending cap is $25, not $3: the owner raised it on 19 November 2026 (the monthly cap is
    # as it was); a local file or an override that sets it still wins
    for given, was in ((now["usage"], golden["usage"]), (now["raw"]["usage"], golden["raw"]["usage"])):
        if was.get("daily_spend_cap_usd") == 3.0:
            assert given["daily_spend_cap_usd"] == 25.0
            given["daily_spend_cap_usd"] = 3.0
        # and the monthly cap from $50 to $100, the same day
        if was.get("monthly_spend_cap_usd") == 50.0:
            assert given["monthly_spend_cap_usd"] == 100.0
            given["monthly_spend_cap_usd"] = 50.0
    # and the question reader gives each question medium effort, not low, after a run of Where MPs Stand's test set
    # read 9 in 10 questions' filters right at low (a reading costs a fiftieth of a penny)
    for given, was in ((now["answer"], golden["answer"]), (now["raw"]["answer"], golden["raw"]["answer"])):
        if was.get("query_parse_effort") == "low":
            assert given["query_parse_effort"] == "medium"
            given["query_parse_effort"] = "low"
    # and a summary briefing is written at low effort, not medium, from 1 December 2026, after the test runs of 30
    # November wrote briefings as well grounded or better, and quicker, at low (docs/EVALUATION.md)
    for given, was in ((now["answer"], golden["answer"]), (now["raw"]["answer"], golden["raw"]["answer"])):
        if was.get("summary_effort") == "medium":
            assert given["summary_effort"] == "low"
            given["summary_effort"] = "medium"


def test_the_settings_are_read_from_the_real_environment_too(monkeypatch, tmp_path):
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path / "data"))
    s = load_settings()
    assert s.data_dir == tmp_path / "data" and s.state_db == tmp_path / "data" / "state.db"
    assert (s.site.env_prefix, s.site.package, s.site.name) == ("COUNCILS", "councils", "Where Councils Stand")


# The checks on briefings
# This site passes its longer list of honorifics, the strict form of the "note about the evidence" rule and its own
# loaded words (councils/rag/checks.py). Every recorded report must be given again, exactly.


def checked(blocks: list[dict], which: str) -> dict:
    """Every check, as the site's pipeline now runs them (rag/pipeline.py)."""
    from wts_core.checks import check_briefing

    from councils.rag.checks import LOADED_WORDS, VERIFIER
    from councils.rag.sources import Source

    return check_briefing(blocks, shared.sources_of(which, Source), VERIFIER, LOADED_WORDS)


def shown_again(answer: dict | None) -> dict | None:
    """A saved or cached answer as the site shows it again."""
    from councils.rag.checks import rechecked

    return rechecked([{"type": "plan"}, {"type": "final", "answer": answer}])[-1]["answer"]


def as_before(answer: dict) -> dict:
    """The checks' to_dict() writes the keys it wrote before and then "rules": the one key a report has that it had not,
    the number of the checking rules that wrote it, written last. It was 1; it is 2 since wts-core 0.3.2 (below). With
    it taken off, the report must be what the site's own verifier gave, but for what version 2 flags on purpose."""
    assert list(answer)[-1] == "rules" and answer["rules"] == 4
    return {k: v for k, v in answer.items() if k != "rules"}


# wts-core 0.3.2: version 2 of the checking rules is stricter than the site's own verifier (and version 1) in two
# places, and nowhere weaker. A short uncited line that is a sentence of its own ("Costs rose.") or runs to four words
# or more without leading on to anything is a claim, where any line of 60 characters or fewer with no year, pound sign
# or percentage passed as a join; and the looser signs of a note about the evidence ("About the evidence:", "Notes:",
# "gaps", "the evidence is") make a note only in a line about the records themselves. So some passages that were
# "connective" are now "unsupported", and nothing else may change: each report is compared with the recorded one
# character for character, with the passages version 2 flags named and set back.


def by_character(answer: dict) -> str:
    """Each character's status, as one letter: what two reports are compared on, however their segments merge."""
    return "".join(s["status"][0] * len(s["text"]) for s in answer["segments"])


def starts(answer: dict) -> set[int]:
    """Where each segment starts, as a character of the whole text."""
    out, at = set(), 0
    for s in answer["segments"]:
        out.add(at)
        at += len(s["text"])
    return out


def newly_flagged(now: dict, was: dict, by_line: bool = True) -> list[tuple[int, int, str]]:
    """The passages a report marks "unsupported" that the recorded one marked "connective", each cut wherever either
    report starts a segment and, with ``by_line``, at the end of each line (the checks judge each line of a new
    briefing; a saved one is judged again segment by segment). No other change of status is allowed."""
    text = "".join(s["text"] for s in now["segments"])
    assert text == "".join(s["text"] for s in was["segments"])
    before, after = by_character(was), by_character(now)
    assert {(a, b) for a, b in zip(before, after, strict=True) if a != b} <= {("c", "u")}
    cuts = starts(now) | starts(was) | ({i + 1 for i, ch in enumerate(text) if ch == "\n"} if by_line else set())
    passages, i = [], 0
    while i < len(text):
        if before[i] == after[i]:
            i += 1
            continue
        j = i + 1
        while j < len(text) and j not in cuts and before[j] != after[j]:
            j += 1
        passages.append((i, j, text[i:j]))
        i = j
    return passages


def in_pieces(answer: dict, cuts: set[int]) -> list[dict]:
    """A report's segments cut at each of ``cuts``: each piece with its status, sources and citations, and the
    loaded words and misquotations within it, measured from the piece's start."""
    pieces, at = [], 0
    for s in answer["segments"]:
        end = at + len(s["text"])
        edges = sorted({at, end} | {c for c in cuts if at < c < end})
        for a, b in itertools.pairwise(edges):
            piece = {**s, "text": s["text"][a - at:b - at]}
            for key in ("loaded", "misquotes"):
                if key in s:
                    piece[key] = [{**m, "start": max(m["start"] + at, a) - a, "end": min(m["end"] + at, b) - a}
                                  for m in s[key] if m["start"] + at < b and a < m["end"] + at]
            pieces.append(piece)
        at = end
    return pieces


def ratio_of(answer: dict) -> float:
    """The grounded ratio of a report's segments as they stand, as a saved briefing judged again is given it."""
    cited = sum(len(s["text"]) for s in answer["segments"] if s["status"] == "cited")
    unsupported = sum(len(s["text"]) for s in answer["segments"] if s["status"] in ("unsupported", "invalid"))
    return round(1.0 if not cited + unsupported else cited / (cited + unsupported), 3)


def the_same_but_for_what_version_2_flags(now: dict, was: dict, name: str, *, by_line: bool = True,
                                          ratios: tuple[float, ...] = ()) -> list[str]:
    """``now`` (under version 2, its stamp taken off) against ``was`` (the site's own verifier): every character's
    text, status, sources, citations, loaded words and misquotations the same once the newly flagged passages are set
    back to "connective"; a segment starts or ends elsewhere only at the edge of one of them; every figure the same,
    but for the count of unsupported segments and the grounded ratio. Those two follow from the segments: the ratio is
    lower, or (``ratios``) one of those given. Returns the passages' text."""
    passages = newly_flagged(now, was, by_line)
    edges = {edge for a, b, _ in passages for edge in (a, b)}
    assert starts(now) ^ starts(was) <= edges, name
    cuts = starts(now) | starts(was) | edges
    pieces, at = in_pieces(now, cuts), 0
    for piece in pieces:
        if any(a <= at < b for a, b, _ in passages):
            assert piece["status"] == "unsupported", name
            piece["status"] = "connective"
        at += len(piece["text"])
    assert pieces == in_pieces(was, cuts), name
    if passages:
        assert now["unsupported_segments"] == sum(1 for s in now["segments"] if s["status"] == "unsupported"), name
        assert now["grounded_ratio"] in ratios or now["grounded_ratio"] <= was["grounded_ratio"], name
    else:
        assert (now["unsupported_segments"], now["grounded_ratio"]) == \
            (was["unsupported_segments"], was["grounded_ratio"]), name

    def figures(answer: dict) -> dict:
        return {k: v for k, v in answer.items() if k not in ("segments", "unsupported_segments", "grounded_ratio")}

    assert figures(now) == figures(was), name
    return [text for _, _, text in passages]


def the_same_checks(blocks: list[dict], which: str, golden: dict, name: str) -> tuple[list[str], list[str]]:
    """The briefing's report now against the recorded one. Returns the passages version 2 newly flags in it, and
    those it no longer clears when the briefing, as older checks might have saved it, is shown again."""
    now = checked(blocks, which)
    flagged = the_same_but_for_what_version_2_flags(as_before(now), golden["answer"], name)
    # answers from before the package carry no stamp, so they are judged again each time they are shown, as the
    # site's own recheck_flags did: the recorded answer, shown again as it was written and as older checks might
    # have left it. Judging again only ever clears a mark; under version 2 it clears no line that version 2 would
    # flag, so a passage marked by older checks that holds one stays marked (a saved briefing is judged again
    # segment by segment, and one that clears nothing is given back as it was, its ratio and all)
    assert shown_again(golden["answer"]) == golden["shown_again"], name
    older = shared.as_older_checks_left_it(golden["answer"])
    again = shown_again(older)
    kept = the_same_but_for_what_version_2_flags(again, golden["older"], name, by_line=False,
                                                 ratios=(ratio_of(again), older["grounded_ratio"]))
    # answers written on the package are stamped and left alone: its marks on unsupported text
    # are as they were written, where the site's own code judged a just-written answer again when it was shown
    assert shown_again(now) == now, name
    return flagged, kept


# What version 2 flags in the named briefings, passage by passage, and why each is a claim
NOW_FLAGGED: dict[str, dict[str, str]] = {
    "a claim with no citation, long and short": {
        " Costs rose.": "a short sentence of its own",
        " Most councils agree.\n": "a short sentence of its own",
        "Spending fell by a fifth in real terms over the period.\n": "a sentence of 55 characters",
    },
    "notes about the evidence, by the strict rule": {
        # this site's strict rule takes neither for a note (rag/checks.py: "The votes were not supplied" is a point
        # to check here); they passed only for being short
        "The votes on the second reading were not supplied.\n": "no note by this site's rule, and a sentence",
        "No vote data was supplied for this meeting.\n": "no note by this site's rule, and a sentence",
        "She argued that nothing was found by the auditors.\n": "names someone as saying it, so no note",
        "The data are not retrieved from the council's own site.\n": "a sentence about the data, not the records",
    },
    "quotations found, cut, altered and made up": {
        ' A quotation that never closes: "the motion was': "words in quotation marks, cited nowhere, leading on to "
                                                           "nothing",
    },
}


@pytest.mark.parametrize("name", list(shared.BRIEFINGS))
def test_the_checks_report_each_named_briefing_as_before(name):
    briefing = shared.BRIEFINGS[name]
    flagged, kept = the_same_checks(briefing["blocks"], briefing["sources"], shared.read("checks.json")["named"][name],
                                    name)
    assert flagged == list(NOW_FLAGGED.get(name, {})) and kept == [], name


# What version 2 flags in the generated briefings, which are made of shared._UNCITED's pieces put together: every
# passage it flags holds a sentence of its own among those pieces, or a lead-in after which nothing is cited (a person
# said to say something the briefing does not cite). A line with no words of its own (a heading after a bullet, a
# bare full stop or list number after an opener the checks drop, a label with only a date after it) is never
# flagged: wts-core 0.3.2 was fixed before its release, after this site's tests found it flagging them.
SENTENCES_AMONG_THE_PIECES = (
    "Costs rose.", "Three councils.", "It was a fiasco.", "The Leader admitted it.", "He claimed that it worked.",
    "The roll-out was chaotic and botched.", "Gas was supplied to two million homes.", "The votes were not supplied.",
    "The programme was organised by the council's labour group.", 'It was "lost".',
    'One member called it "a complete waste of money".', "Members spoke of “a fair contribution”.",
    "The opposition disagreed", "The scheme was cut by 40%!", "Spending rose by £2 million in 2024",
    # a looser sign of a note ("About the evidence:") in a line that does not speak of the records
    "About the evidence: two councils are covered.",
)
LEAD_INS_TO_NOTHING = ("The Leader, Cllr. Jones, said", "Mr. Smith told the meeting that", "Cllr Kitching said",
                       "The Revd. Canon Smith said", "The Hon. Alderman Brown said")
def why_flagged(passage: str) -> str:
    for said in (*SENTENCES_AMONG_THE_PIECES, *LEAD_INS_TO_NOTHING):
        if said in passage:
            return said
    raise AssertionError(f"flagged, and not a claim: {passage!r}")


def test_the_checks_report_150_generated_briefings_as_before():
    import json

    lines = (shared.GOLDEN / "checks-generated.jsonl").read_text(encoding="utf-8").splitlines()
    briefings = shared.generated_briefings()
    assert len(lines) == len(briefings) == 150
    reasons: dict[str, int] = {}
    kept_reasons: dict[str, int] = {}
    for n, (blocks, line) in enumerate(zip(briefings, lines, strict=True)):
        flagged, kept = the_same_checks(blocks, "all", json.loads(line), f"generated briefing {n}")
        for passage in flagged:
            reasons[why_flagged(passage)] = reasons.get(why_flagged(passage), 0) + 1
        for passage in kept:
            kept_reasons[why_flagged(passage)] = kept_reasons.get(why_flagged(passage), 0) + 1
    # every entry above is used, and version 2 does flag more: 147 passages, each a claim
    assert set(reasons) == {*SENTENCES_AMONG_THE_PIECES, *LEAD_INS_TO_NOTHING}
    assert sum(reasons.values()) == 147
    # shown again as older checks might have saved them, 19 passages stay marked that version 1 cleared, each for a
    # looser sign of a note in a line not about the records: each holds a claim
    assert set(kept_reasons) <= set(SENTENCES_AMONG_THE_PIECES)
    assert sum(kept_reasons.values()) == 14


def test_saved_answers_are_judged_again_as_before():
    golden = shared.read("checks.json")["saved"]
    assert list(golden) == sorted(shared.SAVED_ANSWERS)
    for name, answer in shared.SAVED_ANSWERS.items():
        assert shown_again(answer) == golden[name], name
    # one of the recorded briefings was changed by being shown again straight after it was written: the old
    # judging again could never repeat exactly what the first judging did, which is why answers are now stamped
    named = shared.read("checks.json")["named"]
    assert [name for name, g in named.items() if g["shown_again"] != g["answer"]] == [
        "headings, labels, bullets, dates and joins"]


def test_the_models_own_words_are_made_british_as_before():
    from wts_core.checks import to_british

    assert {text: to_british(text) for text in shared.BRITISH_TEXTS} == shared.read("checks.json")["british"]


# Backups and their off-site copies (the name, what it holds and what is kept, unchanged)


def environment(monkeypatch, data_dir: Path, **more: str) -> None:
    import os

    for key in [k for k in os.environ if k.startswith("COUNCILS_")]:
        monkeypatch.delenv(key)
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(data_dir))
    for key, value in more.items():
        monkeypatch.setenv(key, value)


def command(args: list[str], tmp: Path) -> dict:
    """One of the owner's commands: what it printed, where, and how it ended (as the recorder kept it)."""
    from typer.testing import CliRunner

    from councils.cli import app

    return shared.command_run(CliRunner().invoke(app, args), tmp)


def test_backups_are_named_hold_and_keep_what_they_did_and_the_commands_print_the_same_lines(tmp_path, monkeypatch):
    import sqlite3

    from wts_core import ops

    from councils.state import BACKUPS

    tmp, clock = tmp_path.resolve(), shared.Clock()
    monkeypatch.setattr("councils.cli.CLOCK", clock)

    def make_backup(db: Path, to: Path, keep: int, day: str) -> Path | None:
        return ops.make_backup(db, to, BACKUPS, keep=keep, clock=shared.Clock(f"{day}T04:10:00+00:00"))

    golden = shared.read("backups.json")
    now = stored(shared.backups_scenario(
        tmp, make_backup=make_backup, run=lambda args: command(args, tmp), clock=clock,
        environment=lambda data_dir, **more: environment(monkeypatch, data_dir, **more)), tmp)
    if golden["sqlite"] != sqlite3.sqlite_version:
        # the database inside a backup is SQLite's own copy, which carries the library's version, and the words of
        # its integrity check are the library's: both are compared only where the library is the one the goldens
        # were recorded with
        for made in (*golden["made"], *now["made"]):
            del made["inside"]["sha256"]
        for recorded in (golden, now):
            recorded["damaged"]["error"] = recorded["damaged"]["error"].split(":")[0]
            for run in recorded["commands"]:
                if run["case"] == "a copy that fails its check":
                    run["error"] = run["error"].split(": ***")[0]
        golden["sqlite"] = now["sqlite"]
    assert now == golden


def test_off_site_copies_are_sent_pruned_and_recorded_as_before(tmp_path):
    import json

    from wts_core import ops
    from wts_core.adapters import b2

    from councils.config import SITE
    from councils.state import BACKUPS

    clock = shared.Clock("2026-10-12T04:10:00+00:00")
    now = shared.offsite_scenario(
        tmp_path, error=ops.OffsiteError,
        send=lambda archive, keep, env, client: ops.send_offsite(archive, b2.configured(SITE, env, client=client),
                                                                 BACKUPS, keep=keep, clock=clock),
        check=lambda env, client: ops.check_offsite(b2.configured(SITE, env, client=client), BACKUPS,
                                                    how_to_set_up=b2.how_to_set_up(SITE)))
    assert json.loads(json.dumps(now)) == shared.read("offsite.json")
    assert BACKUPS.keep_offsite == 60          # how many stay off site when a backup is made by the command


# /api/ask over a scripted pipeline (the parity cases of wts-core docs/adr/0009)

REQUEST = __import__("types").SimpleNamespace(client=__import__("types").SimpleNamespace(host=shared.ADDRESS),
                                              headers={}, cookies={})


def site_settings(folder: Path, limits: dict | None = None, pages: bool = False):
    """The site's real settings, with its data in a folder of the scenario's and the scenario's limits."""
    from dataclasses import replace

    s = load_settings(**{"embedding.backend": "hashing", "embedding.dim": 64})
    raw = {**s.raw, "usage": {**s.raw["usage"], **(limits or {})}}
    if pages:
        raw["paths"] = {**raw.get("paths", {}), "web_dist": str(shared.web_pages(folder / "dist"))}
    folder.mkdir(parents=True, exist_ok=True)
    return replace(s, raw=raw, data_dir=folder)


def new_state(settings, clock):
    """An empty state database with the day's visitor secret fixed, as the recorder's had."""
    from councils.state import open_state

    db = open_state(settings, clock)
    db.set(f"visitor_salt:{clock.now():%Y-%m-%d}", shared.SALT)
    return db


def numbered_ids(monkeypatch) -> None:
    ids = (f"briefing{n:03d}" for n in range(1, 100))
    monkeypatch.setattr("councils.api.app.new_briefing_id", lambda chance: next(ids))


def rows_written(db) -> dict:
    """What the site has written, under the names of the tables it kept before the shared package and with their
    columns, so that it can be compared row for row with what the recorder read from them."""
    with db.connect() as con:
        spending = [list(r) for r in con.execute(
            "SELECT at, kind, model, visitor, input_tokens, output_tokens, cache_read_tokens, cache_write_tokens, "
            "cost_usd FROM wts_spending ORDER BY id")]
        return {
            "spending": spending,
            "cache": [list(r) for r in con.execute("SELECT key, created_at, events FROM wts_answer_cache ORDER BY key")],
            "briefings": [list(r) for r in con.execute(
                "SELECT id, created_at, question, options, events, withdrawn_at, withdrawn_reason FROM wts_briefings "
                "ORDER BY id")],
        }


def as_the_questions_table(spending: list[list]) -> list[list]:
    """Each visitor's briefings for the day as the site's own ``questions`` table held them: a row for each visitor
    with any, counting their rows of kind "answer" (the site kept that count in its questions table; the package
    counts the imported usage rows of kind "answer")."""
    counts: dict[tuple[str, str], int] = {}
    for at, kind, _, visitor, *_ in spending:
        if kind == "answer" and visitor:
            counts[(at[:10], visitor)] = counts.get((at[:10], visitor), 0) + 1
    return [[day, visitor, n] for (day, visitor), n in counts.items()]


@pytest.fixture
def asked(tmp_path, monkeypatch):
    """Builds the site's real app over a scripted pipeline, as the recorder did on the old code."""
    from fastapi.testclient import TestClient

    from councils.api import app as web

    made = [0]

    def build(limits: dict, has_model: bool) -> shared.Side:
        made[0] += 1
        clock = shared.Clock()
        numbered_ids(monkeypatch)
        monkeypatch.setattr(web, "parse_offline", shared.offline_reader)
        # the cache's keys as the golden file has them, made under the instructions of the day ("2"); the change
        # of version since is asserted in test_the_answer_caches_key_is_the_same_for_every_question_and_choice
        monkeypatch.setattr(web, "INSTRUCTIONS_VERSION", "2")
        s = site_settings(tmp_path / f"ask-{made[0]}", limits)
        db = new_state(s, clock)
        pipeline = shared.ScriptedPipeline(clock, s.answer["model"], has_model=has_model)
        app = web.create_app(s, pipeline=pipeline, state=db, clock=clock)
        spending = app.state.councils.parts.spending

        def stream(question: str, **body):
            route = next(r.endpoint for r in app.routes if getattr(r, "path", "") == "/api/ask")
            with monkeypatch.context() as patch:
                patch.setattr(web, "StreamingResponse", lambda content, **kwargs: content)
                return route(web.AskBody(question=question, **body), REQUEST)

        def rows() -> dict:
            written = rows_written(db)
            return {**written, "questions": as_the_questions_table(written["spending"])}

        side = shared.Side(app, TestClient(app), pipeline, clock, rows=rows, stream=stream,
                           briefings_today=lambda visitor: spending.briefings_today(visitor=visitor))
        side.db = db
        return side

    return build


def test_every_case_of_the_briefing_flow_sends_the_same_text_and_writes_the_same_rows(asked):
    """The cases of wts-core's docs/adr/0009: a fresh question, the same again, a follow-up, sources only, each
    limit and cap reached, a place too many, the second check of the caps, the pipeline raising, the model
    declining, no records, no API key, the reader leaving. Byte for byte and row for row."""
    golden = {case["name"]: case for case in shared.read("asks.json")}
    now = {case["name"]: case for case in stored(shared.play_asks(asked), Path("/nowhere"))}
    assert list(now) == list(golden)

    # with answer_cache_hours = 0 the site stored a cache row that could never be read; the desk stores none. The
    # bytes are the same.
    name = "with no hours to keep an answer, every question is written afresh"
    assert len(golden[name]["rows"]["cache"]) == 1 and now[name]["rows"]["cache"] == []
    golden[name]["rows"]["cache"] = []
    # wts-core 0.3.2: a briefing that ends without an answer once its model was called is paid for, so it is charged
    # when it ends, in a spending row of kind "unfinished", where the site charged nothing: here the pipeline raising
    # mid-stream and the reader leaving. The scripted pipeline's model reports nothing of what it used, so each is
    # charged the estimate a briefing in progress is reserved at ([usage] briefing_estimate_usd, $0.25), with no
    # tokens, as the briefing ends (before the question asked next). And it counts towards the visitor's daily limit
    # (briefings_today), where the site's own questions table counted only answers (as_the_questions_table still
    # does, so that table is the same). The bytes sent are the same.
    for name in ("the pipeline raising mid-stream", "the reader leaving while the briefing is written"):
        was, got = golden[name], now[name]
        first, then, answer = was["rows"]["spending"]
        assert [r[1] for r in was["rows"]["spending"]] == ["parse", "parse", "answer"]
        unfinished = [then[0], "unfinished", answer[2], answer[3], 0, 0, 0, 0, 0.25]
        assert got["rows"]["spending"] == [first, unfinished, then, answer], name
        assert got["briefings_today"] == was["briefings_today"] + 1 == 2, name
        got["rows"]["spending"].remove(unfinished)
        got["briefings_today"] -= 1
    for name, was in golden.items():
        got = now[name]
        assert got["sent"] == was["sent"], name                       # every byte of every answer
        assert got["calls"] == was["calls"], name                     # the model was asked as often, and no more
        assert got["rows"] == was["rows"], name                       # spending, the cache, saved briefings, counts
        assert got["briefings_today"] == was["briefings_today"], name


# The per-minute limit, a visitor's code, cost and the cache's key: no difference


@pytest.fixture
def parts_of(tmp_path):
    """The parts the site's briefing desk is made of (the limiter, the spending record, the caps, the cache), as the
    site itself builds them, on the scenario's clock and limits."""
    from councils.api.app import build

    def make(clock: shared.Clock, limits: dict | None = None, name: str = "parts"):
        s = site_settings(tmp_path / name, limits)
        return build(s, new_state(s, clock), clock=clock)

    return make


def test_the_per_minute_limit_lets_in_and_refuses_as_before(parts_of):
    golden = shared.read("limits.json")["limiter"]
    clock = shared.Clock()
    limiter = parts_of(clock).parts.limiter
    assert limiter.per_minute == golden["per_minute"] == 20
    allowed, at = [], 0.0
    for t, who in golden["script"]:
        clock.advance(t - at)
        at = t
        allowed.append(limiter.allow(who))
    assert allowed == golden["allowed"]


def test_a_visitors_code_is_made_as_before_and_yesterdays_secret_is_deleted(parts_of):
    from wts_core.usage import network_of, visitor_code

    golden = shared.read("limits.json")["visitors"]
    clock = shared.Clock()
    db = parts_of(clock).db
    assert {repr(a): visitor_code(db, a, clock=clock) for a in shared.ADDRESSES} == golden["codes"]
    assert {repr(a): network_of(a) for a in shared.ADDRESSES} == golden["networks"]
    assert golden["codes"][repr(shared.ADDRESS)] == shared.visitor_of(shared.ADDRESS)
    clock.set("2026-11-14T00:00:01+00:00")
    tomorrow = visitor_code(db, shared.ADDRESS, clock=clock)
    with db.connect() as con:
        kept = [r["key"] for r in con.execute("SELECT key FROM wts_kv WHERE key LIKE 'visitor_salt:%' ORDER BY key")]
    assert {"code_differs": tomorrow != golden["codes"][repr(shared.ADDRESS)], "secrets_kept": kept} == \
        golden["the_next_day"]


def test_cost_and_stored_token_counts_are_the_same_for_every_usage_and_model(parts_of):
    from wts_core.ports import Usage
    from wts_core.settings import SettingsError
    from wts_core.usage import PriceTable

    golden = shared.read("limits.json")
    prices = parts_of(shared.Clock()).parts.prices
    now = [{"usage": n, "model": m, "cost_usd": prices.cost(Usage.from_mapping(u), m) if u else 0.0}
           for n, u in enumerate(shared.USAGES) for m in shared.MODELS]
    assert now == golden["cost"] and len(now) == 84
    assert [Usage.from_mapping(u).as_stored() for u in shared.USAGES] == golden["token_counts"]
    # the four prices are required in [usage], with no fallback in code. The site's own code
    # fell back to $2 a million tokens in and $10 out where a price was missing; the real settings file has all
    # four, and a file without them now stops the site, naming them.
    assert golden["cost_with_no_prices_set"] == 12.4
    with pytest.raises(SettingsError, match="price_input_per_mtok, price_output_per_mtok, price_cache_read_per_mtok, "
                                            "cache_write_multiplier"):
        PriceTable.from_settings({})


def test_the_answer_caches_key_is_the_same_for_every_question_and_choice(monkeypatch):
    """So nothing cached is lost at the move: a key the old code made is the key the new code looks for."""
    from councils.api import app as web
    from councils.api.app import AskBody, answer_key
    from councils.config import INSTRUCTIONS_VERSION

    golden = shared.read("limits.json")["cache_keys"]
    # Deliberately changed: the instructions went from "2" (the golden file's) to "3" in November 2026 (rule 11, on
    # people's health, disability, care and family, and follow-ups given earlier questions only), and to "4" on 19
    # November 2026 (decision 27: rule 12, a point is never the party in control's unless its speaker is of that
    # party), and to "5" on 21 November 2026 (decision 34: each citation attached to the claim and its quotation),
    # and to "6" on 30 November 2026 (decision 42: a source that is a decision record is reported as that, not as
    # minutes), and to "7" on 7 December 2026 (decision 64: a citation after the whole clause, names and tallies
    # included; "In brief" decisions and figures only), and to "8" on 8 December 2026 (decision 69: rule 13, a motion
    # only proposes; a question's premise said first; a group's heading fits its quotations), so no answer written
    # under an earlier version is served again. With the version the golden file was made with, the keys are as they
    # were.
    assert golden["instructions_version"] == "2" and INSTRUCTIONS_VERSION == "8"
    monkeypatch.setattr(web, "INSTRUCTIONS_VERSION", golden["instructions_version"])
    now = [{"body": body, "stamp": stamp, "key": answer_key(AskBody(**body), stamp, golden["model"])}
           for body in shared.KEY_BODIES for stamp in shared.KEY_STAMPS]
    assert now == golden["keys"]
    assert all(len(k["key"]) == 32 for k in now) and len({k["key"] for k in now}) == 16
    # the first two questions differ only in case and spacing, and share a key
    assert now[0]["key"] == now[2]["key"] and now[1]["key"] == now[3]["key"]


def test_the_answer_caches_key_changes_with_the_model_the_instructions_and_the_record(monkeypatch):
    """wts-core's docs/adr/0009: the site makes the key, so these three are the site's to keep in it.
    Change any one and an answer written before is not served again."""
    from councils.api import app as web

    body = web.AskBody(question="What have councils decided about bin collections?")
    key = web.answer_key(body, 1731500000.25, "claude-sonnet-5-5")
    assert web.answer_key(body, 1731500000.25, "claude-sonnet-5-5") == key
    assert web.answer_key(body, 1731500000.25, "claude-opus-5-5") != key          # another model
    assert web.answer_key(body, 1731586400.0, "claude-sonnet-5-5") != key         # the record has changed
    monkeypatch.setattr(web, "INSTRUCTIONS_VERSION", str(int(web.INSTRUCTIONS_VERSION) + 1))
    assert web.answer_key(body, 1731500000.25, "claude-sonnet-5-5") != key        # new instructions


# The daily limit, the spending caps, the briefings in progress, the answer cache


def test_the_limit_and_the_caps_decide_the_same_over_scripted_spending(parts_of):
    golden = shared.read("caps.json")
    clock = shared.Clock(golden["start"])
    site = parts_of(clock, golden["limits"])
    spending, caps = site.parts.spending, site.parts.caps
    steps = []
    for step in shared.CAPS_SCRIPT:
        what = step[0]
        if what == "spend":
            _, kind, model, n, visitor = step
            gives = spending.add(kind, model, shared.USAGES[n] if n is not None else None, visitor=visitor)
        elif what in ("check", "paused"):
            refusal = caps.refusal(visitor=step[1], pending_usd=step[2]) if what == "check" else \
                caps.site_paused(step[1])
            gives = refusal.message if refusal else None
        elif what == "count":
            gives = spending.briefings_today(visitor=step[1])
        elif what == "spent":
            gives = [spending.spent_since(f"{clock.now():%Y-%m-%d}"), spending.spent_since(f"{clock.now():%Y-%m}")]
        else:
            clock.set(step[1])
            gives = None
        steps.append({"step": step, "gives": gives})
    assert steps == golden["steps"]


def test_briefings_in_progress_are_counted_and_refused_as_before():
    from wts_core.usage import BriefingsInProgress, busy_refusal

    from councils.api.app import MESSAGES

    golden = shared.read("caps.json")["in_progress"]
    places = BriefingsInProgress(shared.IN_PROGRESS["per_key"], shared.IN_PROGRESS["total"],
                                 shared.IN_PROGRESS["estimate_usd"])
    now = []
    for what, arg in shared.IN_PROGRESS_SCRIPT:
        if what == "start":
            busy = places.start(arg)
            gives = busy_refusal(busy, MESSAGES).message if busy else None
        else:
            gives = places.finish(arg) if what == "finish" else places.pending_usd(arg)
        now.append({"step": [what, arg], "gives": gives})
    assert now == golden


def test_a_cached_answer_is_given_and_dropped_as_before(parts_of):
    import json

    golden = shared.read("caps.json")["cache"]
    clock = shared.Clock()
    site = parts_of(clock)
    cache, now = site.parts.cache, []
    for step in shared.CACHE_SCRIPT:
        if step[0] == "put":
            gives = cache.put(step[1], shared.CACHE_EVENTS, step[2])
        elif step[0] == "get":
            gives = cache.get(step[1], step[2])
        elif step[0] == "advance":
            gives = clock.advance(step[1])
        else:
            with site.db.connect() as con:
                gives = [r["key"] for r in con.execute("SELECT key FROM wts_answer_cache ORDER BY key")]
        now.append({"step": step, "gives": gives})
    now = json.loads(json.dumps(now, default=str))
    # the site's own cache stopped giving an answer a second sooner at the end of its life: an answer exactly as old as it may be kept (an hour to the second, with an hour to keep it; 168
    # hours to the second, with a week) is still given, where the old code had just stopped giving it
    at_the_last_second = [n for n, (was, got) in enumerate(zip(golden, now, strict=True)) if was != got]
    assert [golden[n]["step"] for n in at_the_last_second] == [["get", "k1", 1], ["get", "k1", 168]]
    for n in at_the_last_second:
        assert golden[n]["gives"] is None and now[n]["gives"] == golden[2]["gives"]
        now[n]["gives"] = None
    assert now == golden


# The made-up record: reports and statements, the owner's commands, the pages, the real pipeline


def a_site(folder: Path, clock: shared.Clock, limits: dict | None = None, state=None, model=None):
    """The site on the made-up record: its settings, the model's stand-in and the app, on the scenario's clock."""
    from wts_core.adapters.anthropic import BASE_URL, AnthropicClient
    from wts_core.adapters.hashing import HashingEmbedder

    from councils import store
    from councils.api.app import create_app
    from councils.engine import Engine
    from councils.index.build import Indexer, embed_pending
    from councils.rag.pipeline import Pipeline

    s = site_settings(folder, limits, pages=True)
    if not (s.parquet_dir / "meetings").exists():
        shared.store_record(lambda table, gss, rows: store.parquet.write(s.parquet_dir, table, gss, rows))
        index = Indexer(s)
        index.index_all()
        embed_pending(s, index.index, index.state, HashingEmbedder(64))
    fake = model or shared.FakeClient()
    pipeline = Pipeline(s, Engine(s, HashingEmbedder(64), shared.TODAY), today=shared.TODAY,
                        model=AnthropicClient(None, base_url=BASE_URL, client=fake))
    app = create_app(s, pipeline=pipeline, state=state or new_state(s, clock), clock=clock)
    return s, fake, app


def seed_briefings(app, clock: shared.Clock) -> None:
    """Three saved briefings, as the recorder's: one shown, one withdrawn, one saved with its follow-up questions."""
    archive = app.state.councils.parts.archive
    answer = shared.an_answer()
    events = [{"type": "plan", "plan": {"question": "Bins?"}}, {"type": "text", "text": answer["markdown"]},
              {"type": "final", "answer": answer, "briefing_id": "abc123"}]
    archive.save("What has Barnsley decided about public toilets?", {"mode": "summary", "plan": None,
                                                                    "sources_only": False}, events, id="abc123")
    clock.advance(60)
    archive.save("Which council closed its toilets?", {"mode": "summary"}, [{"type": "final", "answer": None}],
                 id="gone456")
    archive.save("And libraries?", {"mode": "summary", "plan": None, "history": shared.EARLIER,
                                    "sources_only": False}, [{"type": "final", "answer": None}], id="old789")
    clock.advance(60)
    archive.withdraw("gone456", "It misattributed a decision to the wrong council.")


def kept(replies) -> dict:
    """What is kept, as the owner sees it, under the names the site's own tables had (as the recorder wrote it)."""
    def shown_on(s: dict) -> str | None:
        return max(s["published_at"] or "", s["updated_at"] or "")[:10] if s["published_at"] else None

    statements = [{"id": s["id"], "page": s["item"], "council": s["about"], "name": s["name"], "role": s["role"],
                   "text": s["text"], "link": s["link"], "email": s["email"], "status": s["status"],
                   "shown_on": shown_on(s), "reason": s["reason"],
                   "log": [[e["action"], e["note"]] for e in replies.log(s["id"])]}
                  for s in sorted(replies.statements(), key=lambda s: s["id"])]
    reports = [{"id": r["id"], "kind": r["kind"], "page": r["page"], "message": r["message"],
                "contact": r["contact"], "closed": r["closed_at"] is not None}
               for r in sorted(replies.reports(open_only=False), key=lambda r: r["id"])]
    return {"statements": statements, "reports": reports}


def as_the_old_tables_kept_it(now: dict) -> dict:
    """No link is stored as NULL, where this site stored "". The same is true of a statement's address once it is deleted, and of a report's page and contact:
    what was an empty text in the site's own tables is nothing at all in the package's. Each is shown, where it is
    shown, as it was."""
    for s in now["statements"]:
        assert s["link"] != "" and s["email"] != ""
        s["link"], s["email"] = s["link"] or "", s["email"] or ""
    for r in now["reports"]:
        assert r["page"] != "" and r["contact"] != ""
        r["page"], r["contact"] = r["page"] or "", r["contact"] or ""
    return now


def test_every_answer_to_a_report_or_a_statement_is_as_before(tmp_path):
    from fastapi.testclient import TestClient

    golden = shared.read("api.json")
    clock = shared.Clock()
    s, _, app = a_site(tmp_path / "api", clock)
    seed_briefings(app, clock)
    client = TestClient(app)
    answers = {}
    for step in shared.API_STEPS:
        clock.advance(61)
        answer = shared.send(client, step)
        answers[answer["case"]] = answer
    before = {answer["case"]: answer for answer in golden["answers"]}
    assert list(answers) == list(before)

    def said(answer: dict) -> tuple:
        return answer["status"], answer["json"]["detail"]

    # 1. The order of the checks when two things are wrong: the package checks the words, name, role, link,
    #    email, address and item shown, in that order, where this site checked the address first (kept when the
    #    site passes an item). A sender with two faults may be told about a different one first. Here the
    #    address is still read first (the route passes the item it found); the words now come before the name and
    #    the role. Each fault alone gets the same words as before.
    told_first = {
        "two faults: a name of spaces and no words": ("Give your name, as it should be shown.",
                                                      "Write the statement."),
        "two faults: a role of spaces and 151 words": (
            "Give your role, such as Councillor, Barnsley Metropolitan Borough Council.",
            "A statement can be up to 150 words; this one is 151."),
    }
    for case, (was, now) in told_first.items():
        assert said(before.pop(case)) == (422, was) and said(answers.pop(case)) == (422, now)
    # 2. A report of nothing but spaces was kept (the form's own check counts characters, and seven spaces are
    #    seven); the package reads a report with the spaces around it taken off, finds nothing, and refuses it, in
    #    words that are new (the site had no words of its own for the report refusals). One report fewer is kept, so each later one's number is one lower. The words are the family's,
    #    the same on every Where They Stand site; before, they were "Say what is wrong, in a few words."
    case = "a message of spaces"
    assert (before[case]["status"], before.pop(case)["json"]) == (200, {"ok": True, "id": 6})
    assert said(answers.pop(case)) == (422, "Please say what is wrong, in a few words.")
    for case, number in (("a message at its longest", 7), ("a contact at its longest", 8)):
        assert before.pop(case)["json"] == {"ok": True, "id": number}
        assert answers.pop(case)["json"] == {"ok": True, "id": number - 1}
    # Every other answer, word for word: each statement and report taken, each refusal in the site's own words,
    # what the form's own limits turn away, and nothing shown until it is published.
    assert answers == before and len(answers) == 63

    now, then = as_the_old_tables_kept_it(kept(app.state.councils.replies)), golden["kept"]
    # 2, again: the report of spaces is not kept, and the two after it are numbered one lower
    assert [r["message"] for r in then["reports"]][5] == "       "
    del then["reports"][5]
    for r in then["reports"][5:]:
        r["id"] -= 1
    # 3. A report's contact is kept without the spaces typed around it (the package's; nobody is shown it but the
    #    owner, who replies to it)
    assert then["reports"][2]["contact"] == "  c@d.example  " and now["reports"][2]["contact"] == "c@d.example"
    then["reports"][2]["contact"] = "c@d.example"
    assert now["reports"] == then["reports"]
    # 4. Text cleaning now closes runs of blank lines: line endings are made plain and three or more in a row become one blank line.
    #    The words themselves are never changed.
    typed = "Line one <b>bold</b>\r\nline two\r\n\r\n\r\n\r\npara two & more"
    assert then["statements"][5]["text"] == typed
    assert now["statements"][5]["text"] == "Line one <b>bold</b>\nline two\n\npara two & more"
    then["statements"][5]["text"] = now["statements"][5]["text"]
    assert now["statements"] == then["statements"]


@pytest.fixture
def owner(tmp_path, monkeypatch):
    """A site with five statements and four reports sent, the clock in hand, and the owner's command line."""
    from fastapi.testclient import TestClient

    tmp, clock = tmp_path.resolve(), shared.Clock()
    monkeypatch.setattr("councils.cli.CLOCK", clock)
    s, _, app = a_site(tmp / "owner", clock)
    environment(monkeypatch, s.data_dir)
    seed_briefings(app, clock)
    client = TestClient(app)
    for step in shared.OWNER_SENT:
        clock.advance(61)
        assert shared.send(client, step)["status"] == 200, step
    for name, text in shared.OWNER_FILES.items():
        (tmp / name).write_text(text)
    return tmp, clock, app, client


# What can't be done is now said in the shared package's words, after "error: " and on standard error, where the
# site printed one fixed line on standard output when something could not be done ("no waiting statement with that
# number"); the owner now sees the exact reason. The exit code is 1 as before.
NO_WAITING, NOT_SHOWN = "no waiting statement with that number\n", "no waiting or published statement with that number\n"
NOTHING = "nothing changed: no waiting or published statement with that number, or no change\n"
NO_REPORT = "no open report with that number\n"
CHECKED_WORDS = f"publish-statement 1 --checked {shared.CHECKED}"
NOT_DONE_NOW = {
    "publish-statement 1 --checked    ": ("stderr", "error: Say how you confirmed who sent it (--checked), for the "
                                          "log.\n", "say how you confirmed who sent it (checked), for the log"),
    CHECKED_WORDS: ("stdout", NO_WAITING, "statement 1 is published, not pending"),       # its second run
    f"publish-statement 9 --checked {shared.CHECKED}": ("stdout", NO_WAITING, "no statement 9"),
    "update-statement 1": ("stdout", NOTHING, "nothing to change: give new words, a name, a role, a link or whom it "
                                              "speaks for"),
    "update-statement 9 --role Mayor": ("stdout", NOTHING, "no statement 9"),
    "decline-statement 3 --reason again": ("stdout", NO_WAITING, "statement 3 is declined, not pending"),
    "decline-statement 1 --reason it is published": ("stdout", NO_WAITING, "statement 1 is published, not pending"),
    "decline-statement 999 --reason x": ("stdout", NO_WAITING, "no statement 999"),
    "withdraw-statement 4": ("stdout", NOT_SHOWN, "statement 4 is withdrawn, not pending or published"),  # its second
    "withdraw-statement 9": ("stdout", NOT_SHOWN, "no statement 9"),
    "update-statement 1 --role Mayor": ("stdout", NOTHING, "statement 1 is withdrawn, not pending or published"),
    "close-report 1": ("stdout", NO_REPORT, "no open report 1"),                           # its second run
    "close-report 999": ("stdout", NO_REPORT, "no open report 999"),
}


# wts-core 0.3.0: an older name for a command, kept through RepliesCommands.also, says what replaces it, on
# standard error, before the command does its work. Standard output and the exit status are unchanged. The
# goldens were recorded under the older names, so every such run now has this one line more, and nothing else.
NOW_CALLED = {"list-reports": "reports list", "close-report": "reports close", "list-statements": "statements list",
              "publish-statement": "statements publish", "decline-statement": "statements decline",
              "update-statement": "statements update", "withdraw-statement": "statements withdraw"}


def older_name(old: str) -> str:
    """What a command run under the name it had before the shared package says first, on standard error."""
    return f'"{old}" is an older name for this command: it is now "{NOW_CALLED[old]}".\n'


def without_the_older_names_notice(run: dict) -> dict:
    """A command's run as the goldens hold it. Under an older name, the notice must be the first thing on standard
    error, once, and is taken off; under any other name, or where Typer itself turned the command away before it
    ran (exit status 2, kept as that alone), there must be none."""
    name = run["args"][0]
    if "stderr" not in run:
        return run
    if name not in NOW_CALLED:
        assert "is an older name" not in run["stderr"], run
        return run
    notice = older_name(name)
    assert run["stderr"].startswith(notice) and run["stderr"].count("is an older name") == 1, run
    assert "is an older name" not in run["stdout"], run
    return {**run, "stderr": run["stderr"][len(notice):]}


def listed(output: str) -> list[str]:
    """A listing cut into its reports or statements: each begins "#<number>" at the start of a line."""
    import re

    return [block for block in re.split(r"(?m)^(?=#\d)", output) if block]


def test_the_owners_commands_print_what_they_did(owner):
    """Under the names the commands had before the shared package, which still work."""
    tmp, clock, app, client = owner
    golden = shared.read("owner.json")
    seen: dict[str, int] = {}
    for was in golden["runs"]:
        typed = " ".join(was["args"])
        seen[typed] = seen.get(typed, 0) + 1
        clock.advance(61)
        now = without_the_older_names_notice(
            {"args": was["args"], **command([a.replace("<tmp>", str(tmp)) for a in was["args"]], tmp)})
        if typed in NOT_DONE_NOW and not (typed in (CHECKED_WORDS, "withdraw-statement 4", "close-report 1")
                                          and seen[typed] == 1):
            where, line, reason = NOT_DONE_NOW[typed]
            assert (was["exit_code"], was[where]) == (1, line), typed
            assert now == {"args": was["args"], "exit_code": 1, "stdout": "", "stderr": f"error: {reason}\n",
                           "error": None}, typed
        elif typed.startswith("list-reports"):
            # takedown requests are listed first. They were listed newest first, with a
            # request to take a person's name down among the rest; an open one now comes before everything else.
            # Each report's own lines are the same.
            assert now["exit_code"] == was["exit_code"] == 0
            first = [b for b in listed(was["stdout"]) if "  takedown  " in b and "(closed)" not in b]
            assert listed(now["stdout"]) == first + [b for b in listed(was["stdout"]) if b not in first], typed
            assert first and listed(was["stdout"])[0] not in first
        elif "no such council anywhere" in typed:
            # New here: a council the owner's words match none of (or more than one of) was an error nobody caught,
            # shown as a traceback. It is now said in a line, and nothing is published either way.
            assert (was["exit_code"], was["error"]) == (1, "KeyError: \"'no such council anywhere' matches 0 "
                                                           "councils\"")
            assert (now["exit_code"], now["stdout"], now["error"]) == (1, "", None)
            assert now["stderr"] == ("error: no one council is called no such council anywhere: give its GSS code, "
                                     "or more of its name\n")
        else:       # every other command: the same lines, in the same place, with the same exit status
            assert now == was, typed
    clock.advance(61)
    now_kept, then = as_the_old_tables_kept_it(kept(app.state.councils.replies)), golden["kept"]
    # The log's note of an update names what was changed. The site's own code named the date among them when the
    # statement was published ("shown_on, text"), since it wrote the new date into the same row; the package keeps
    # the time of the update in a column of its own and names the author's changes only ("text"). The date a
    # statement is shown with is the same (compared above, and in what the pages are given below).
    for statement in then["statements"]:
        for entry in statement["log"]:
            if entry[0] == "updated":
                entry[1] = ", ".join(part for part in entry[1].split(", ") if part != "shown_on")
    assert now_kept == then
    reads = [shared.send(client, {"get": path}) for path in shared.OWNER_READS]
    # and what changed for search engines in November 2026 is set aside (tests/seo.py)
    now, was = seo.set_aside(statements_marked(reads, golden["reads"], at_least=1),
                             briefings_titled_by_date(golden["reads"], app))
    assert now == was


def briefings_titled_by_date(golden: list, app) -> list:
    """Deliberately changed in November 2026: a statement about a saved briefing is labelled, on the council's page,
    with the briefing's title, which the site makes from its date, where it was labelled with the reader's question
    ("Briefing: What has Barnsley decided about public toilets?")."""
    import json

    from councils.api.plaintext import briefing_title

    saved = app.state.councils.parts.archive.get("abc123")
    old = f"Briefing: {saved.question}"
    assert old in json.dumps(golden)
    return json.loads(json.dumps(golden).replace(json.dumps(old)[1:-1], briefing_title(saved.created_at)))


def test_the_owners_commands_under_their_new_names_do_the_same(owner):
    """The commands take the family's shape (`councils statements publish 3`); the old names keep
    working. Each pair prints the same line."""
    tmp, clock, app, _ = owner
    said = [command(args, tmp) for args in (
        ["statements", "publish", "1", "--checked", shared.CHECKED],
        ["statements", "publish", "2", "--checked", shared.CHECKED, "--council", "barnsley"],
        ["statements", "update", "1", "--text", "New words.", "--role", "Leader"],
        ["statements", "decline", "3", "--reason", "It appeals for votes."],
        ["statements", "withdraw", "4"],
        ["reports", "close", "1"],
    )]
    assert [(run["exit_code"], run["stdout"], run["stderr"]) for run in said] == [
        (0, f"{word}\n", "") for word in ("published", "published", "updated", "declined", "withdrawn", "closed")]
    assert command(["statements", "list", "--all"], tmp)["stdout"] == command(["list-statements", "--all"], tmp)[
        "stdout"]
    assert listed(command(["reports", "list"], tmp)["stdout"]) == listed(command(["list-reports"], tmp)["stdout"])
    # and only the older name says, on standard error, what the command is called now (wts-core 0.3.0)
    assert command(["statements", "list", "--all"], tmp)["stderr"] == ""
    assert command(["list-statements", "--all"], tmp)["stderr"] == older_name("list-statements")
    assert command(["close-report", "999"], tmp)["stderr"] == older_name("close-report") + "error: no open report 999\n"
    replies = app.state.councils.replies
    assert [s["status"] for s in sorted(replies.statements(), key=lambda s: s["id"])] == [
        "published", "published", "declined", "withdrawn", "pending"]
    assert replies.statement(2)["about"] == shared.BARNSLEY and replies.statement(4)["reason"] == "Withdrawn by its author."


def statements_marked(now, golden, at_least: int):
    """One difference in the pages, asserted and then set aside (wts-core's ADR 0008, "The four questions,
    decided", 1: a statement is shown where it is shown today, but "is never part of what a search engine quotes
    as the site's own words": its markup carries ``data-nosnippet``). Every statement the pages showed is shown,
    each now marked so and none unmarked; ``now`` is returned as it would be without the mark, to compare the
    rest exactly."""
    marked, plain = (json.dumps(tag)[1:-1] for tag in ('<article class="statement wts-panel" data-nosnippet>',
                                                       '<article class="statement">'))
    was, is_now = json.dumps(golden), json.dumps(now)
    assert was.count(plain) >= at_least and is_now.count(marked) == was.count(plain) and plain not in is_now
    return json.loads(is_now.replace(marked, plain))


def test_the_pages_and_the_other_endpoints_give_what_they_gave(tmp_path):
    """With nothing hidden and two statements shown: the council's and the vote's pages as they are sent to readers
    without scripts, the directory, the sitemap, saved briefings, the status page's figures."""
    from fastapi.testclient import TestClient

    golden = {answer["case"]: answer for answer in shared.read("pages.json")}
    clock = shared.Clock()
    s, _, app = a_site(tmp_path / "pages", clock)
    seed_briefings(app, clock)
    client = TestClient(app)
    for step in (shared.OWNER_SENT[0], shared.OWNER_SENT[3]):
        clock.advance(61)
        assert shared.send(client, step)["status"] == 200, step
    clock.set("2026-11-14T09:00:00+00:00")
    replies = app.state.councils.replies
    replies.publish(1, checked=shared.CHECKED)
    replies.publish(2, checked=shared.CHECKED)
    now = {}
    for path in shared.PAGES_READ:
        clock.advance(61)
        now[path] = shared.page_read(client, path)
    for limits in ({}, {"daily_spend_cap_usd": 0.0}, {"monthly_spend_cap_usd": 0.0}):
        # the limits are read when the site starts: the same data folder, started again with the scenario's
        _, _, again = a_site(tmp_path / "pages", clock, limits, state=app.state.councils.db)
        now[f"/api/status {limits}"] = {**shared.send(TestClient(again), {"get": "/api/status"}),
                                        "case": f"/api/status {limits}"}
    assert list(now) == list(golden)
    now = statements_marked(now, golden, at_least=2)
    # Deliberately changed in November 2026: a saved briefing's page is sent with a title, description and canonical
    # link the site makes from its date, never the reader's question (test_pages.py); its body is as it was.
    from councils.api.plaintext import BRIEFING_DESCRIPTION, briefing_title, page_with_meta

    archive = app.state.councils.parts.archive
    for case in [c for c in golden if c.startswith("/b/") and golden[c]["status"] == 200]:
        saved = archive.get(case.split("/")[2])
        golden[case] = {**golden[case], "text": page_with_meta(
            golden[case]["text"], title=f"{briefing_title(saved.created_at)} | Where Councils Stand",
            description=BRIEFING_DESCRIPTION, url=f"https://wherecouncilsstand.com{case}")}
    now, golden = seo.set_aside(now, golden)        # what changed for search engines (tests/seo.py)
    golden = the_home_page_around_its_checking_panel(golden, now, app)
    for case, was in golden.items():
        if now[case] != was:
            print("PAGE", case, "\n   was", str(was)[:3000], "\n   now", str(now[case])[:3000])
    assert now == golden


def the_home_page_around_its_checking_panel(golden: dict, now: dict, app) -> dict:
    """Deliberately changed on 1 December 2026 (decision 43): the home page's checking panel moved to straight under
    the question box, between two places for the app, so the server's text for readers without scripts is in two
    parts. The first, in the app's root, is the heading, the introduction in the app's words and what such a reader
    can do; the line on AI briefings and the link "How the briefings are checked" are the panel's now. The second,
    after the panel (this test's page has no place for it), is what the first held before: what the record holds
    and the questions to try, word for word, and the link to the methodology."""
    from councils.api import plaintext
    from councils.api.app import BEFORE_C4, EXAMPLES

    def text(page: str) -> str:
        return page[page.index('<div id="app">') + len('<div id="app">'):page.index("</div></main>")]

    was, new = text(golden["/"]["text"]), text(now["/"]["text"])
    # and on 5 December 2026 (decision 57): the heading is the kit's display heading, and the heading, the
    # introduction and the note are in one block, as the app draws them, so the live strip can stand beside the box
    assert new == plaintext.home_text()
    assert new.startswith('<div class="home-top"><h1 class="wts-display">Council decisions, from the minutes</h1>')
    assert was.startswith("<h1>Council decisions, from the minutes</h1><p>Ask about anything councils across the UK")
    line = "Briefings are written by AI from the official record only, and every citation is checked."
    assert line in was and line not in new
    assert "Asking a question needs JavaScript; every council’s page" in was
    assert "Asking a question needs JavaScript. The rest of the site works without it: every council’s page" in new
    # (the reference data has two more councils than when the old text was recorded: tests/seo.py, 6)
    totals = app.state.councils.data.totals()
    holds, rest = was[was.index("<p>The record holds "):], plaintext.home_rest_text(
        {**totals, "councils": totals["councils"] - seo.NEW_COUNCILS}, [BEFORE_C4.get(e, e) for e in EXAMPLES])
    record = holds[:holds.index(", since May 2018.") + len(", since May 2018.")]
    questions = holds[holds.index("<h2>Questions to try</h2>"):]
    assert rest.startswith(record) and rest.endswith(questions) and questions.endswith(
        '<p><a href="/methodology">Methodology</a></p>')
    assert "Questions to try" not in new and "The record holds" not in new
    return {**golden, "/": {**golden["/"], "text": golden["/"]["text"].replace(was, new)}}


def test_the_real_pipeline_sends_and_writes_what_it_did(tmp_path, monkeypatch):
    """The same route over the site's real pipeline on the made-up record, with the model's SDK stood in for: the
    search, the ranking, the sources' cards, the checks and what is saved and cached."""
    import json

    from fastapi.testclient import TestClient

    golden = shared.read("real.json")
    clock = shared.Clock()
    numbered_ids(monkeypatch)
    s, fake, app = a_site(tmp_path / "real", clock)
    db = app.state.councils.db
    _, _, capped = a_site(tmp_path / "real", clock, {"daily_spend_cap_usd": 0.0}, state=db, model=fake)
    now = []
    for ask in shared.REAL_ASKS:
        fake.refuse = bool(ask.get("refuse"))
        clock.advance(61)
        r = TestClient(capped if "cap" in ask else app).post("/api/ask", json=ask["json"])
        now.append({"case": ask["case"], "status": r.status_code,
                    "events": shared.without_scores(shared.events_of(r.text)), "model_calls": len(fake.calls)})
    written = rows_written(db)
    now.append({"case": "what was written", "spending": written["spending"],
                "briefings": [[b[0], b[1], b[2], json.loads(b[3]), shared.without_scores(json.loads(b[4]))]
                              for b in written["briefings"]],
                "cached": [shared.without_scores(json.loads(c[2])) for c in sorted(written["cache"],
                                                                                 key=lambda c: c[1])]})
    now = json.loads(json.dumps(now, default=str))

    # the checks' to_dict() writes the keys it wrote before and then "rules". The answer the real pipeline's checks give
    # carries the number of the checking rules that wrote it (4 since wts-core 0.4.2), in every copy: sent, saved and
    # cached. Version 4 flags nothing more in this briefing. Nothing else
    # of any event is different. (The "no records" answer is the pipeline's own words, with no checks to stamp it.)
    def unstamped(events: list) -> list:
        return [{**e, "answer": as_before(e["answer"])} if e.get("type") == "final" and e.get("answer")
                and not e["answer"].get("no_records") else e for e in events]

    for answer in now[:-1]:
        answer["events"] = unstamped(answer["events"])
    now[-1]["briefings"] = [[*b[:4], unstamped(b[4])] for b in now[-1]["briefings"]]
    now[-1]["cached"] = [unstamped(events) for events in now[-1]["cached"]]
    # Deliberately changed on 19 November 2026 (decision 27): each source's card gives who its passage names, each with
    # their own party on the date ("named"), and its title marks a councillor who is not of the party in control
    # (attributed(), below). Every card and every copy of it, sent, saved and cached.
    for answer in golden[:-1]:
        answer["events"] = with_named(answer["events"])
    golden[-1]["briefings"] = [[*b[:4], with_named(b[4])] for b in golden[-1]["briefings"]]
    golden[-1]["cached"] = [with_named(events) for events in golden[-1]["cached"]]
    # Deliberately changed on 22 November 2026 (the family kit 2.3.0, family/BRIEFINGS.md, "The wait"): a briefing the
    # model has finished writing sends {"type": "progress", "step": "checking"} straight after its last text and before
    # its final event, so the page can say the checks are running. Only to the reader as it is written: not when the
    # model declined, nor in a saved or cached copy, nor in a cached replay.
    for answer in golden[:-1]:
        answer["events"] = with_checking(answer["events"])
    # Deliberately changed on 8 December 2026 (decision 69, the research plan's B3): a named vote in a source's card
    # gives the minutes' words just before it
    golden = with_vote_words(golden)
    for got, was in zip(now, golden, strict=True):
        assert got == was, was["case"]


# Deliberately changed on 8 December 2026 (decision 69; the research plan of 8 December 2026, B3 and B5): what the model
# is sent gains rule 13 (a motion only proposes), a line on a question's premise, one on a group's heading, and a
# named vote's words before it; INSTRUCTIONS_VERSION "8".
_OLD_VOTE = "Named vote recorded in these minutes on the motion, lost. For (1)"
_NEW_VOTE = ("Named vote recorded in these minutes on the motion, lost. The minutes just before it: “Upon being put "
             "to the vote the motion was lost.” For (1)")
_V8 = (
    ("  Report votes from that list only, with the item and date. A vote on a motion is not a vote on every part of it,",
     "  Report votes from that list only, with the item and date. Each named vote also gives the minutes' words just\n"
     "  before it, which say what was put to the vote and who moved it, and its result only where the result agrees with\n"
     "  the list's counts: report a vote as on what those words say it was on (see rule 13). A vote on a motion is not a\n"
     "  vote on every part of it,"),
    ("Never infer a grouping, alliance or motive a title does not state.\n",
     "Never infer a grouping, alliance or motive a title does not state.\n"
     "  A group's heading must fit every example and quotation under it: an example its heading doesn't describe goes\n"
     "  under another group, or the heading says less.\n"),
    ("  the same sentence. Only headings, bold group labels and the closing note may go uncited.\n",
     "  the same sentence. Only headings, bold group labels, the line on a question's premise (below) and the closing\n"
     "  note may go uncited.\n"
     "- When the question takes for granted something the records supplied don't show (that a council did something, or\n"
     "  that a party or councillor holds a view), the first line of \"In brief\" says so, before any finding, in a sentence\n"
     "  that begins \"The records supplied do not show\": never only at the end.\n"),
    ("Never begin with a remark about the records themselves.\n",
     "Never begin with a remark about the records themselves, other\n  than the line on a question's premise.\n"),
    ("   or city mayor); otherwise write \"the Mayor\" as the minutes do, with no party.\n",
     "   or city mayor); otherwise write \"the Mayor\" as the minutes do, with no party.\n"
     "13. A motion or an amendment only proposes; a council decides what the minutes record it resolving or agreeing.\n"
     "   Never say a council resolved, agreed, decided or committed to anything a motion or amendment only proposed, and\n"
     "   never give a motion's words as the council's decision unless the minutes record it carried or resolved. Report a\n"
     "   lost motion as proposed and lost, and a vote as on what the words before it say was put to the vote.\n"),
)


def with_vote_words(obj):
    """Every copy of the made-up record's named vote, with the words before it (above)."""
    if isinstance(obj, str):
        return obj.replace(_OLD_VOTE, _NEW_VOTE)
    if isinstance(obj, list):
        return [with_vote_words(x) for x in obj]
    if isinstance(obj, dict):
        return {k: with_vote_words(v) for k, v in obj.items()}
    return obj


def version_8(was: dict) -> dict:
    """What the model is sent, as decision 69 changed it (above)."""
    was = with_vote_words(was)
    for block in was["system"]:
        for old, new in _V8:
            assert block["text"].count(old) == 1, old
            block["text"] = block["text"].replace(old, new)
    return was


def with_checking(events: list) -> list:
    out = []
    for e in events:
        if e.get("type") == "final" and e.get("answer") and not e["answer"].get("no_records") and not e.get("cached"):
            out.append({"type": "progress", "step": "checking"})
        out.append(e)
    return out


def with_named(events: list) -> list:
    import re

    out = []
    for e in events:
        if e.get("type") == "sources":
            cards = []
            for card in e["sources"]:
                title = card["title"].replace(_KITCHING_WAS, _KITCHING_NOW)
                named = title.split(" — councillors named in this passage: ")[1:]
                cards.append({**card, "title": title,
                              "named": re.split(r"; (?=Councillor )", named[0]) if named else []})
            e = {**e, "sources": cards}
        out.append(e)
    return out


# What the model is sent, and an index the old code built


# What the model is sent was changed on purpose in November 2026 (INSTRUCTIONS_VERSION "3"), after an audit: the
# instructions gained rule 11 and a line on declarations of interest, so that a briefing never describes anyone's
# health, disability, care or family; and a follow-up is given the reader's earlier questions only, never an earlier
# answer, which is whatever the reader's browser sends. Everything else is as the golden file has it.
_NEW_RULE = (
    "11. Never describe the health, disability, care or family circumstances of any person, councillor or not: not an\n"
    "   illness or condition, a disability or a grant for one, social care or a hospital stay, nor what a relative does\n"
    "   or receives, even where a passage mentions it. Declarations of interest are given only as who declared, the\n"
    "   item and the kind of interest; report no more than that, and never guess why an interest was declared.\n")
_NEW_LINE = ("- A declaration of interest is given as who declared, the item and the kind of interest only: the reason is "
             "left\n  out of the records on purpose. See rule 11.\n")


def deliberately_changed(was: dict) -> dict:
    import copy
    import re

    was = copy.deepcopy(was)
    # a summary briefing is written at low effort from 1 December 2026 (settings, [answer] summary_effort); a
    # comprehensive one is at high, as it was
    assert was["output_config"] in ({"effort": "medium"}, {"effort": "high"})
    if was["output_config"] == {"effort": "medium"}:
        was["output_config"] = {"effort": "low"}
    for block in was["system"]:
        text = block["text"]
        assert "\nLanguage: British English" in text and "\n- Some text reads" in text
        text = text.replace("\n\nLanguage: British English", "\n" + _NEW_RULE + "\nLanguage: British English", 1)
        block["text"] = text.replace("\n- Some text reads", "\n" + _NEW_LINE + "- Some text reads", 1)
    for message in was["messages"]:
        for part in message["content"] if isinstance(message["content"], list) else []:
            if isinstance(part, dict) and "Earlier in this conversation" in part.get("text", ""):
                part["text"] = re.sub(r"\nA \(summary\): [^\n]*", "", part["text"]).replace(
                    "building on the earlier briefing rather than repeating it (do not restate points already made "
                    "unless the new records change them). Earlier in this conversation",
                    "building on the earlier questions rather than repeating what a briefing on them would say. The "
                    "reader's earlier questions in this conversation")
    return was


# And on 19 November 2026 (decision 27, INSTRUCTIONS_VERSION "4"), after an audit found a Labour mayor's remark under
# a heading of Reform UK control: a council's control is never a speaker's party. The instructions gain rule 12 and a
# line on what a result title gives; a group is said to be whose councils they are, never whose views; grouping by
# control names each council's control and the party of whoever made each point; and a named councillor whose party is
# not the party in control is marked so in the title (on the made-up record, Barnsley's Liberal Democrat under Labour
# control). Nothing else is different.
_RULE_12 = (
    "12. Never present a point as the position of the party in control of a council (or of a strategic authority's\n"
    "   mayor's party) unless whoever made, moved or proposed it belongs to that party as the result title gives it.\n"
    "   Attribute each point to the person the minutes record making it, with their own party on the date, and wherever\n"
    "   it differs from the party in control say both, for example: \"At Barchester (Reform UK control), the minutes record\n"
    "   the directly elected mayor, Jo Smith (Labour), as saying that ...\". A resolution or decision of the council is the\n"
    "   council's, not a party's. Where the minutes say only \"the Mayor\" and the title gives a directly elected mayor, the\n"
    "   passage may mean them, but a council can also have a civic mayor or Lord Mayor who chairs its meetings: name the\n"
    "   elected mayor only where the passage makes clear it is them (it names them, or calls them the elected, executive\n"
    "   or city mayor); otherwise write \"the Mayor\" as the minutes do, with no party.\n")
_TITLE_LINE = (
    "- A result title gives the party in overall control of the council on the date, and separately each councillor\n"
    "  the passage names with their own party on the date, marked \"not the party in control\" where it is another party.\n"
    "  Where the council has a directly elected mayor and the passage speaks of a mayor, the title gives the mayor and\n"
    "  their party too. Control is a fact about the council, not about who spoke: a council under one party's control has\n"
    "  councillors of other parties, and its directly elected mayor may be of another party. See rule 12.\n")
_GROUPS_WAS = (
    "  and its kind of meeting. A strategic authority is not a council and has no party in overall control: its result\n"
    "  title gives its mayor's party on the date, or no mayor. Never describe a mayor's party as control of the authority\n"
    "  or of its councils,")
_GROUPS_NOW = (
    "  and its kind of meeting. A group says whose councils they are, never whose views: within it, give each point's\n"
    "  speaker or mover with their own party (rule 12). A strategic authority is not a council and has no party in\n"
    "  overall control: its result title gives its mayor's party on the date, or no mayor. Never describe a mayor's party\n"
    "  as control of the authority or of its councils,")
_BY_CONTROL_WAS = "as their titles give it. Treat every party the same way."
_BY_CONTROL_NOW = (
    _BY_CONTROL_WAS + " A group's label names the council's control only. Within it, name each council with its "
    "control and, where the title gives one of another party, its directly elected mayor's party (for example "
    "'Barchester (Reform UK control; directly elected mayor: Labour)'), and give the party of whoever made each point "
    "wherever it is not the party in control.")
_KITCHING_WAS = "Councillor Hannah Kitching (Liberal Democrats)"
_KITCHING_NOW = "Councillor Hannah Kitching (Liberal Democrats; not the party in control)"


def attributed(was: dict) -> dict:
    """What the model is sent, as decision 27 changed it (above)."""
    import copy

    was = copy.deepcopy(was)
    for block in was["system"]:
        text = block["text"]
        assert text.count(_GROUPS_WAS) == 1 and "\n\nLanguage: British English" in text
        text = text.replace(_GROUPS_WAS, _GROUPS_NOW).replace("\n- A declaration of interest", "\n" + _TITLE_LINE.rstrip(
            "\n") + "\n- A declaration of interest", 1)
        block["text"] = text.replace("\n\nLanguage: British English", "\n" + _RULE_12 + "\nLanguage: British English", 1)
    for message in was["messages"]:
        for part in message["content"] if isinstance(message["content"], list) else []:
            if part.get("type") == "search_result":
                part["title"] = part["title"].replace(_KITCHING_WAS, _KITCHING_NOW)
            elif part.get("type") == "text" and part["text"].endswith(_BY_CONTROL_WAS):
                part["text"] = part["text"].removesuffix(_BY_CONTROL_WAS) + _BY_CONTROL_NOW
    return was


# And on 21 November 2026 (decision 34, INSTRUCTIONS_VERSION "5"; the charity's review plan, B1): each citation is
# attached to the claim and its quotation, never to a date or other words beside them, after a briefing on a sister
# site showed a quotation found word for word as text with no source because its citation sat on "in November 2025".
# One line is added to what a good briefing does; nothing else is different.
_CITE_AFTER = "  the same sentence. Only headings, bold group labels and the closing note may go uncited.\n"
_CITE_RULE = (
    "- Attach each citation to the claim and its quotation, never to a date, a council's name or other words beside them.\n"
    "  Put a date before a quotation (on 26 February 2025 the council resolved \"...\"), so that the quotation ends the words\n"
    "  its citation supports, and never cite a trailing \"in February 2025\" on its own.\n")


def cites_the_quotation(was: dict) -> dict:
    """What the model is sent, as decision 34 changed it (above)."""
    import copy

    was = copy.deepcopy(was)
    for block in was["system"]:
        assert block["text"].count(_CITE_AFTER) == 1
        block["text"] = block["text"].replace(_CITE_AFTER, _CITE_AFTER + _CITE_RULE)
    return was


# Deliberately changed on 30 November 2026 (decision 42): where a meeting has no minutes, its published decisions
# are read, and the instructions say how such a source is to be reported.
_DECISIONS_AFTER = "  councillor's own words. Quote only words that are in the minutes.\n"
_DECISIONS_RULE = (
    '- A few results are not minutes. A result whose title begins "Decision record of" is the council\'s published '
    "record\n"
    '  of what was decided at an item, used where the meeting has no minutes. Report it as that ("the decision record\n'
    '  states that the cabinet agreed ..."), and never call it minutes. It gives the decision, not the discussion, so\n'
    "  draw nothing from it about what was said, or about how any councillor voted unless it says so.\n")


# Deliberately changed on 7 December 2026 (decision 64): a citation goes after the whole clause, names and tallies
# included; "In brief" carries decisions and figures only.
_CLAUSE_RULE = (
    "- A citation goes after the whole clause it supports, including the names and vote tallies that come from the same\n"
    "  source: write \"Councillors Archer, Baker and Carter voted against the motion, which was carried by 30 votes to 12\"\n"
    "  and cite it at the end, never with the citation before the names or the tally.\n"
    "- The \"In brief\" bullets carry decisions and figures only: what a council decided, agreed, rejected, spent or set,\n"
    "  and the counts and amounts the minutes give. Never put one party's or councillor's charge or criticism against\n"
    "  another in \"In brief\"; where it matters, report it in the group's section, attributed to whoever made it and cited.\n")


def after_the_clause(was: dict) -> dict:
    """What the model is sent, as decision 64 changed it (above)."""
    import copy

    was = copy.deepcopy(was)
    for block in was["system"]:
        rule = _CITE_AFTER + _CITE_RULE
        assert block["text"].count(rule) == 1
        block["text"] = block["text"].replace(rule, rule + _CLAUSE_RULE)
    return was


def reads_decision_records(was: dict) -> dict:
    """What the model is sent, as decision 42 changed it (above)."""
    import copy

    was = copy.deepcopy(was)
    for block in was["system"]:
        assert block["text"].count(_DECISIONS_AFTER) == 1
        block["text"] = block["text"].replace(_DECISIONS_AFTER, _DECISIONS_AFTER + _DECISIONS_RULE)
    return was


_SCOPE_RULE = (
    "\n- in_scope: false only when the question is plainly not about anything a council or strategic authority could\n"
    "  discuss, decide or vote on: a request to write a story, a poem or code, to chat, or for general knowledge with no\n"
    "  bearing on public services, local government or a place. Any question about a public matter, a service, a place, a\n"
    "  party or a councillor is in scope, however it is worded. When in doubt, true.")


def read_for_scope(was: dict) -> dict:
    """Changed on purpose in November 2026: the model that reads a question also says whether it is about what
    councils do at all, so that a question plainly not about them gets "No records found." without a briefing (the
    audit found such questions each cost a full briefing). Its instructions gain one rule; and it reads each
    question at medium effort, not low (a reading costs a fiftieth of a penny). The rest is as it was."""
    import copy

    was = copy.deepcopy(was)
    for block in was["system"]:
        assert block["text"].endswith("in British English.")
        block["text"] += _SCOPE_RULE
    assert was["output_config"] == {"effort": "low"}
    was["output_config"] = {"effort": "medium"}
    return was


_REGIONS_AFTER = '- councils: councils the question names ("Barnsley", "Manchester City Council").'
_REGIONS_RULE = (
    '- councils: councils the question names ("Barnsley", "Manchester City Council"), as written.\n'
    '- regions: only when the question asks about the councils of an English region ("councils in the North East",\n'
    '  "in Yorkshire" is Yorkshire and the Humber). A county\'s or a city\'s name is a council, not a region; "London\n'
    '  councils" are the London boroughs (council_types).')
_MAYOR_BEFORE = ("  scrutiny = its overview and scrutiny committees, mayor = its mayor's decisions): only when asked.")
_MAYOR_RULE = (
    "  scrutiny = its overview and scrutiny committees, mayor = the mayor's decisions published as such): only when\n"
    "  asked. Leave kinds empty for what a mayor has said, done or decided: most of it is in the authority's meetings, so\n"
    "  \"mayor\" is only for a question about the mayor's published decisions as such. A council's planning, licensing or\n"
    "  other regulatory committee is none of these kinds: leave kinds empty. When the question names councils, leave\n"
    "  nations and council_types empty.")


def reads_regions_and_mayors(was: dict) -> dict:
    """Changed on purpose after the audit of December 2026 (docs/EVALUATION.md): the model that reads a question
    gives the region a question asks about ("councils in the North East", which it had no way to say), leaves the
    mayor's decisions out unless they are asked for as such (it had read "What has the West Yorkshire mayor
    decided" as the mayor's decision notices alone, and found nothing), leaves out a planning committee, and sets no
    nation or kind of council beside councils it names."""
    import copy

    was = copy.deepcopy(was)
    for block in was["system"]:
        for before, after in ((_REGIONS_AFTER, _REGIONS_RULE), (_MAYOR_BEFORE, _MAYOR_RULE)):
            assert block["text"].count(before) == 1
            block["text"] = block["text"].replace(before, after)
    return was


def test_the_model_is_sent_what_it_was_sent(tmp_path):
    """Every request the real pipeline makes of the model's SDK, argument for argument, through the shared
    package's model client: the instructions (as one cacheable block), the sources as documents, the question as
    this site words it, the model, the effort, the fallback; and each question the model is asked to read."""
    from fastapi.testclient import TestClient

    clock = shared.Clock()
    s, fake, app = a_site(tmp_path / "requests", clock)
    client = TestClient(app)
    for ask in shared.MODEL_ASKS:
        fake.parsed = shared.PARSED if ask.get("parsed") else None
        clock.advance(61)
        assert client.post("/api/ask", json=ask["json"]).status_code == 200, ask
    golden, now = shared.read("requests.json"), shared.requests_made(fake)
    assert len(now["briefings"]) == len(golden["briefings"]) == 5
    for got, was in zip(now["briefings"], golden["briefings"], strict=True):
        assert got == version_8(after_the_clause(reads_decision_records(cites_the_quotation(attributed(
            deliberately_changed(was))))))
    assert now["questions_read"] == [reads_regions_and_mayors(read_for_scope(was)) for was in golden["questions_read"]]
    assert len(now["questions_read"]) == 2


def old_index(tmp: Path):
    """The made-up record with the search index the old code built from it, as the old code left it."""
    import shutil

    from councils import store

    s = site_settings(tmp)
    shared.store_record(lambda table, gss, rows: store.parquet.write(s.parquet_dir, table, gss, rows))
    shutil.copytree(Path(__file__).parent / "fixtures" / "old-index", s.index_dir)
    return s


def test_the_old_codes_index_is_whole_in_the_repository():
    """Every file of tests/fixtures/old-index is tracked by git, its tables' ``data`` folders too (the repository
    ignores folders called ``data``, and an index without its data files opens on the machine that made it and
    nowhere else)."""
    import subprocess

    fixture = Path(__file__).parent / "fixtures" / "old-index"
    on_disk = {p.relative_to(fixture).as_posix() for p in fixture.rglob("*") if p.is_file()}
    tracked = subprocess.run(["git", "ls-files", "."], cwd=fixture, capture_output=True, text=True, check=True)
    assert on_disk == set(tracked.stdout.split()) and any("/data/" in name for name in on_disk)
    assert {name.split("/")[0] for name in on_disk} == {"passages.lance", "vectors.lance", "state.json"}


def test_an_index_the_old_code_built_opens_and_searches_the_same(tmp_path):
    """tests/fixtures/old-index: an index made before the shared package, with no note of what it was built with.
    It opens as it is, takes the note the first time it is opened with its embedder, and every search by words and
    by meaning, and the engine's choice of evidence, gives what the old code gave on it."""
    import json

    from wts_core.adapters.hashing import HashingEmbedder
    from wts_core.adapters.lancedb import stored_meta

    from councils.engine import Engine, Filters
    from councils.index.lance import open_index

    golden = shared.read("index.json")
    s = old_index(tmp_path / "old")
    assert golden["files_beside_the_tables"] == ["state.json"] and stored_meta(s.index_dir) is None
    index, embedder = open_index(s), HashingEmbedder(64)
    assert index.stats() == golden["stats"] and index.has_word_index() is golden["has_word_index"]
    assert stored_meta(s.index_dir) is None          # opened as it stands, nothing is written
    index = open_index(s, embedder)                  # the first opening writes wts_index.json
    assert stored_meta(s.index_dir).embedder_id == "hashing-64" and stored_meta(s.index_dir).dimension == 64
    assert shared.index_answers(index.search_words, index.search_meaning, embedder.embed_query) == golden["searches"]
    rows = index.rows_for_keys([f"{shared.BARNSLEY}:2025", f"{shared.GUILDFORD}:2025"])
    assert sorted(json.loads(json.dumps(rows, default=str)), key=lambda r: r["passage_id"]) == golden["rows"]
    engine = Engine(s, embedder, shared.TODAY)
    assert {
        "everything": shared.search_given(engine.search("bin collections", Filters(), limit=5)),
        "one party's councils": shared.search_given(engine.search("bin collections", Filters(control=["LD"]),
                                                                  limit=5)),
        "by region": shared.search_given(engine.search("waste strategy", Filters(), limit=5, group_by="region")),
    } == golden["engine"]


def test_an_index_the_old_code_built_is_updated_and_keeps_its_vectors(tmp_path):
    """The nightly update on an index the old code built: a council indexed again keeps the vectors of its
    unchanged passages (none is embedded twice), the indexes are merged, and the searches still give the same."""
    from wts_core.adapters.hashing import HashingEmbedder

    from councils.index.build import Indexer, update_index
    from councils.index.lance import open_index

    golden = shared.read("index.json")
    s = old_index(tmp_path / "old")
    embedder = HashingEmbedder(64)
    out = update_index(s, [shared.GUILDFORD], embedder)
    assert out == {"passages_embedded": 0, "still_to_embed": 0, "index": "merged"}
    index = open_index(s, embedder)
    assert index.stats() == golden["stats"] and not index.unmerged()
    assert shared.index_answers(index.search_words, index.search_meaning, embedder.embed_query) == golden["searches"]
    # and the whole index built again from the store, with no embedder loaded: its vectors are still kept
    indexer = Indexer(s)
    assert indexer.index_all() == 2 and all(v["embedded"] for v in indexer.state.data.values())
    assert open_index(s, embedder).stats() == golden["stats"]
    # the same on an index nobody has opened with its embedder yet (`councils index` straight after the move): the
    # embedder the settings name is loaded once, the index takes its note, and the vectors are kept
    fresh = old_index(tmp_path / "fresh")
    indexer = Indexer(fresh)
    assert indexer.index_all() == 2 and all(v["embedded"] for v in indexer.state.data.values())
    index = open_index(fresh, embedder)
    assert index.stats() == golden["stats"]
    assert shared.index_answers(index.search_words, index.search_meaning, embedder.embed_query) == golden["searches"]


# Ranking, and the balanced choice of evidence: no difference


def test_candidates_are_ranked_and_the_evidence_chosen_as_before():
    """The blend of the two relevance scores, the recency factor and the round robin across groups are the shared
    package's now; the weights, the relevance floor, the grouping and the caps are this site's. Two hundred and
    forty made-up candidates rank the same, score for score, and every selection takes the same records."""
    import json
    from datetime import date

    from councils.rank.composite import Candidate, RankParams, rank
    from councils.rank.evidence import select_evidence

    settings = load_settings()

    def ranked(overrides: dict) -> list:
        params = RankParams.from_settings(settings.ranking, today=shared.RANKING_TODAY, **overrides)
        return rank([Candidate(record_id=c["record_id"], date=date.fromisoformat(c["date"]), bm25=c["bm25"],
                               cosine=c["cosine"], data=dict(c["data"])) for c in shared.candidates()], params)

    now = shared.ranked_and_chosen(ranked, lambda scored, k, **more: select_evidence(scored, k, **more))
    golden = shared.read("ranking.json")
    assert json.loads(json.dumps(now)) == golden
    assert [len(s["chosen"]) for s in golden["selections"]] == [24, 40, 12, 12, 12, 20, 5, 60]
