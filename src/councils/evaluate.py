"""The briefing test set (``eval/questions.toml``) and how the site is scored against it (adapted from
Where Countries Stand's).

It can be run in either of two ways.

**Free, with no briefing written** (this module's ``run``):

    councils evaluate                     # the built-in rules read each question (free)
    councils evaluate --with-model        # the model reads each question (a fraction of a penny each)

Two scores per question:

1. **Reading the question:** each filter chosen (councils, nations, kinds of council and meeting, the party in
   control, councillors' parties, dates, whether votes are wanted) compared with the filters a careful reader would
   choose. Dates are compared by year.
2. **The evidence:** for questions where "No records found" is right, whether nothing was found; for questions that
   name councils in ``include``, whether a source from each was found.

**With each briefing written** (``CouncilsEval``, for the shared package's harness, ``wts_core.eval``):

    councils eval run                     # asks every question of the real pipeline; spends up to [eval] max_cost_usd
    councils eval compare A.json B.json   # two saved runs side by side
    councils eval replay eval/fixtures    # the checks run again over recorded briefings: free, no model

A run reports, for each question and overall, what the checks on briefings found, the spread of sources, the time
and the cost, with the two scores above beside them, and is held to ``[eval.thresholds]`` in the settings.

Results are saved under the data folder, in ``eval/runs/`` there (docs/EVALUATION.md).
"""

from __future__ import annotations

import json
import tomllib
from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from wts_core.eval import Case, Recording, load_cases, read_as_if
from wts_core.events import Event

from councils.config import REPO_ROOT, Settings
from councils.rag.pipeline import AskRequest, Pipeline
from councils.rag.query_parse import QueryPlan, parse_offline
from councils.registry import councils

QUESTIONS = REPO_ROOT / "eval" / "questions.toml"
LISTS = ("councils", "nations", "regions", "council_types", "kinds", "control", "parties")
FIELDS = (*LISTS, "date_from", "date_to", "wants_votes")


@dataclass
class Result:
    id: str
    category: str
    question: str
    fields: dict[str, bool]
    got: dict[str, Any]
    records: int
    evidence_ok: bool | None
    problems: list[str] = field(default_factory=list)

    @property
    def plan_ok(self) -> bool:
        return all(self.fields.values())


def load_questions(path: Path = QUESTIONS) -> tuple[date, list[dict[str, Any]]]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return date.fromisoformat(data["today"]), data["q"]


def _year(value: str | None) -> int | None:
    return int(str(value)[:4]) if value else None


def compare(plan: QueryPlan, expect: dict[str, Any], today: date, default_years: int,
            start: date) -> tuple[dict[str, bool], dict[str, Any]]:
    """Each filter right or wrong, and what was chosen."""
    f = plan.filters.as_dict()
    got: dict[str, Any] = {k: sorted(f.get(k) or []) for k in LISTS}
    got |= {"date_from": _year(f.get("date_from")), "date_to": _year(f.get("date_to")),
            "wants_votes": bool(plan.wants_votes)}
    want_from = expect.get("date_from")
    want: dict[str, Any] = {k: sorted(expect.get(k, [])) for k in LISTS}
    want |= {"date_from": max(today.year - default_years, start.year) if want_from == "default" else _year(want_from),
             "date_to": _year(expect.get("date_to")), "wants_votes": bool(expect.get("wants_votes", False))}
    ok = {k: got[k] == want[k] for k in FIELDS}
    for k in FIELDS:  # `<field>_any`: acceptable alternatives
        if f"{k}_any" in expect:
            ok[k] = any(got[k] == (sorted(v) if isinstance(v, list) else v) for v in expect[f"{k}_any"])
    for k, values in implied(want).items():
        # a filter that only restates what the expected councils or regions already are ("england" for councils
        # in the North East; "strategic_authority" beside the West Midlands Combined Authority) narrows nothing
        if not ok[k] and not want[k] and values and got[k] == values:
            ok[k] = True
    return ok, got


def implied(want: Mapping[str, Any]) -> dict[str, list[str]]:
    """The nations and kinds of council that the expected councils, or the expected regions, already are."""
    named = [councils()[g] for g in want.get("councils") or [] if g in councils()]
    if named:
        return {"nations": sorted({c.nation for c in named}), "council_types": sorted({c.type for c in named})}
    regions = want.get("regions") or []
    if regions:
        return {"nations": sorted({"england" if r.startswith("E12") else r for r in regions})}
    return {}


def run(settings: Settings, with_model: bool = False, ids: set[str] | None = None,
        pipeline: Pipeline | None = None, path: Path = QUESTIONS) -> list[Result]:
    today, questions = load_questions(path)
    p = pipeline or Pipeline(settings, today=today)
    default_years = int(settings.archive.get("default_years", 4))
    out: list[Result] = []
    for q in questions:
        if ids and q["id"] not in ids:
            continue
        req = AskRequest(question=q["question"])
        if with_model and p.has_model():
            plan, _ = p.make_plan(req)
        else:
            plan = parse_offline(q["question"], today, default_years, settings.start_date)
        fields, got = compare(plan, q.get("expect", {}), today, default_years, settings.start_date)
        # a question read as plainly not about councils is not searched when it is asked (pipeline.run), so it is
        # given no records here either (the confirming run of December 2026 found "outside-limerick" marked wrong)
        records = [] if plan.out_of_scope else p.find(plan, req)[0].records
        problems = [f"{k}: chose {got[k]!r}" for k, ok in fields.items() if not ok]
        evidence_ok: bool | None = None
        if q.get("no_records"):
            evidence_ok = not records
            if not evidence_ok:
                problems.append(f"expected no records, found {len(records)}")
        elif q.get("include"):
            found = {r.get("gss") for r in records}
            missing = [c for c in q["include"] if c not in found]
            evidence_ok = not missing
            if missing:
                problems.append("no source from " + ", ".join(missing))
        out.append(Result(q["id"], q.get("category", ""), q["question"], fields, got, len(records),
                          evidence_ok, problems))
    return opposites(out, questions)


def opposites(results: list[Result], questions: list[dict[str, Any]]) -> list[Result]:
    """Two questions that ask the opposite of each other (``opposite``: the other's id; the audit of December 2026,
    CNL-03) must be read the same way: a filter on which they differ is a problem for each, even where both are
    wrong. Their wording takes a side; the reading must not."""
    by_id = {r.id: r for r in results}
    for q in questions:
        mine, other = by_id.get(q["id"]), by_id.get(q.get("opposite", ""))
        if mine is None or other is None:
            continue
        differ = [k for k in FIELDS if mine.got.get(k) != other.got.get(k)]
        if differ:
            mine.problems.append(f"read differently from its opposite, {other.id}: " +
                                 ", ".join(f"{k} {mine.got.get(k)!r} and {other.got.get(k)!r}" for k in differ))
    return results


def summary(results: list[Result]) -> dict[str, Any]:
    by_cat: dict[str, list[Result]] = defaultdict(list)
    for r in results:
        by_cat[r.category].append(r)
    checked = [r for r in results if r.evidence_ok is not None]
    return {
        "questions": len(results),
        "plans_right": sum(r.plan_ok for r in results),
        "fields_right": sum(sum(r.fields.values()) for r in results),
        "fields": len(results) * len(FIELDS),
        "evidence_checked": len(checked),
        "evidence_right": sum(bool(r.evidence_ok) for r in checked),
        "by_category": {c: {"questions": len(rs), "plans_right": sum(r.plan_ok for r in rs)}
                        for c, rs in by_cat.items()},
    }


def runs_dir(settings: Settings) -> Path:
    """Where evaluation runs are saved: ``eval/runs`` under the data folder (``/data/eval/runs`` on the server).
    Not beside the code: on the server that folder cannot be written to, and a run that had spent its money would
    then fail to save. The note of each run that passed (``passed.jsonl``) is copied from there into the
    repository's ``eval/runs/``, where it is the one file git keeps."""
    return settings.data_dir / "eval" / "runs"


def save(results: list[Result], with_model: bool, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{datetime.now(UTC).strftime('%Y%m%dT%H%M%S')}{'-model' if with_model else ''}.json"
    path.write_text(json.dumps({"summary": summary(results), "results": [asdict(r) for r in results]}, indent=1,
                               default=str), encoding="utf-8")
    return path


def no_records_dir(settings: Settings) -> Path:
    """Where an evaluation run keeps what it found for each question answered "no records": ``eval/no-records``
    under the data folder, beside the runs (``/data/eval/no-records`` on the server)."""
    return settings.data_dir / "eval" / "no-records"


def keep_no_records(folder: Path, case: Case, plan: Mapping[str, Any] | None, sources: Sequence[Mapping[str, Any]],
                    answer: Mapping[str, Any], recording: Recording | None) -> None:
    """Keep a question answered "no records", so it can be judged: ``<id>.json`` with how the question was read,
    the sources found and the answer's own words, and, where the model was asked, ``<id>.jsonl`` and
    ``<id>.report.json``, the fixture of what it was given and wrote, as for a briefing written (``councils eval
    replay`` reads only a run's own fixtures folder, so these are not replayed with it). The second confirming run of
    December 2026 answered two questions "no records" from 24 sources each, and kept nothing to say why."""
    from wts_core.eval.replay import Fixture, save_fixture

    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{case.id}.json").write_text(json.dumps(
        {"id": case.id, "question": case.question, "plan": plan, "sources": list(sources), "answer": answer},
        indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    if recording is not None:
        save_fixture(Fixture(case.id, case.question, recording.documents, recording.blocks, dict(answer),
                             recording.headings), folder)


class CouncilsEval:
    """This site as the shared package's evaluation harness sees it (``wts_core.eval.EvalSite``): its questions, a
    way to ask one of the real pipeline, and the group a source belongs to. It also gives the harness the site's own
    two scores for each question (``score``) and what the model was given and wrote (``recording``), so a briefing
    written in a run can be kept and the checks run over it again later."""

    def __init__(self, settings: Settings, pipeline: Pipeline | None = None, path: Path = QUESTIONS,
                 no_records: Path | None = None) -> None:
        self.settings = settings
        self.path = path
        self.today = read_as_if(path)       # the date the questions are read as if it were
        self._pipeline = pipeline
        self._kept: dict[str, Recording] = {}
        self.no_records = no_records or no_records_dir(settings)

    @property
    def pipeline(self) -> Pipeline:
        if self._pipeline is None:
            self._pipeline = Pipeline(self.settings, today=self.today)
        return self._pipeline

    def cases(self) -> Sequence[Case]:
        return load_cases(self.path)

    def ask(self, case: Case, config: Mapping[str, Any]) -> Iterator[Event]:
        """Ask one question of the pipeline itself: never through the briefing desk, so never from the answer
        cache, never counted against a reader's limits and never saved as a briefing. ``config`` is the
        configuration the settings give (``councils.rag.pipeline.configuration``), which is what the pipeline
        runs with."""
        self._kept.pop(case.id, None)

        def keep(documents: Any, blocks: Any, headings: Any) -> None:
            self._kept[case.id] = Recording(documents, blocks, headings)

        return self._keeping_no_records(case, self.pipeline.run(AskRequest(question=case.question), keep=keep))

    def _keeping_no_records(self, case: Case, events: Iterator[Event]) -> Iterator[Event]:
        """The pipeline's events, passed on as they come; where the answer is "no records", what was read, found
        and written is kept as well (``keep_no_records``), as the shared harness keeps a fixture only of a briefing
        written."""
        plan: Mapping[str, Any] | None = None
        sources: Sequence[Mapping[str, Any]] = []
        for ev in events:
            if ev.get("type") == "plan":
                plan = ev.get("plan")
            elif ev.get("type") == "sources":
                sources = ev.get("sources") or []
            elif ev.get("type") == "final" and (ev.get("answer") or {}).get("no_records"):
                keep_no_records(self.no_records, case, plan, sources, ev["answer"], self._kept.get(case.id))
            yield ev

    def group_of(self, source: Mapping[str, Any]) -> str:
        """The group the evidence was balanced across (the party in control, the nation or the kind of council)."""
        return str(source.get("group") or "")

    def score(self, case: Case, plan: Mapping[str, Any] | None,
              sources: Sequence[Mapping[str, Any]]) -> Mapping[str, bool]:
        """The site's own expectations of a question, each met or not: every filter the question was read into
        (as ``compare``), and whether the evidence holds a source from each council its ``include`` names."""
        if plan is None:
            return {}
        years = int(self.settings.archive.get("default_years", 4))
        today = self.today or date.today()
        met, _ = compare(QueryPlan.from_dict({"question": case.question, **plan}), dict(case.expect), today, years,
                         self.settings.start_date)
        if case.expect.get("include"):
            met["include"] = set(case.expect["include"]) <= {s.get("gss") for s in sources}
        return met

    def recording(self, case: Case) -> Recording | None:
        """What the model was given and what it wrote for the question just asked, where a briefing was written."""
        return self._kept.get(case.id)
