"""Index, search and briefing on synthetic minutes, with a fake Claude client (no network, no API key)."""

from dataclasses import replace
from datetime import date
from types import SimpleNamespace as NS

import pytest
from wts_core.adapters.anthropic import BASE_URL, AnthropicClient
from wts_core.adapters.hashing import HashingEmbedder

from councils import store
from councils.config import load_settings
from councils.engine import Engine, Filters
from councils.index.build import Indexer, embed_pending
from councils.rag.pipeline import AskRequest, Pipeline, answer_once
from councils.rag.query_parse import parse_offline

TODAY = date(2026, 10, 24)


def as_model(fake) -> AnthropicClient:
    """The shared package's model client over a stand-in for the provider's SDK (``FakeClient`` below): the
    pipeline is given the client it runs with, and every request reaches the stand-in as the SDK would be sent it."""
    return AnthropicClient(None, base_url=BASE_URL, client=fake)
BARNSLEY, GUILDFORD = "E08000038", "E07000209"


class FakeStream:
    def __init__(self, blocks, stop_reason="end_turn"):
        self.blocks, self.stop_reason = blocks, stop_reason

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __iter__(self):
        for b in self.blocks:
            yield NS(type="content_block_delta", delta=NS(type="text_delta", text=b["text"]))

    def get_final_message(self):
        content = [NS(type="text", text=b["text"], citations=[NS(type="search_result_location", **c)
                                                              for c in b.get("citations", [])])
                   for b in self.blocks]
        return NS(content=content, stop_reason=self.stop_reason, model="claude-sonnet-5-5",
                  usage=NS(input_tokens=1000, output_tokens=200, cache_read_input_tokens=0,
                           cache_creation_input_tokens=0))


class FakeClient:
    """Cites the first block of the first source, then adds a sentence with a loaded word and no citation."""

    def __init__(self, refuse=False):
        self.calls = []
        self.refuse = refuse
        self.beta = NS(messages=NS(stream=self._stream))
        self.messages = NS(stream=self._stream, parse=self._parse)

    def _parse(self, **kw):
        raise RuntimeError("offline parse in tests")

    def _stream(self, **kw):
        self.calls.append(kw)
        if self.refuse:
            return FakeStream([], stop_reason="refusal")
        first = next(b for b in kw["messages"][0]["content"] if b["type"] == "search_result")
        quote = first["content"][0]["text"]
        return FakeStream([
            {"text": "The minutes record that "},
            {"text": quote[:60], "citations": [{"search_result_index": 0, "cited_text": quote, "source": "x"}]},
            {"text": " The scheme was a fiasco that residents across the borough opposed for many months."},
        ])


def meeting(gss, mid, d, kind="council"):
    return {"meeting_id": f"{gss}:{mid}", "gss": gss, "council": gss, "committee_id": 1,
            "committee_title": "Full Council" if kind == "council" else "Cabinet", "kind": kind, "date": d,
            "year": d.year, "status": "", "location": "", "webcast": False, "minutes_published": True, "items": 1,
            "items_with_minutes": 1, "earlier_minutes": "", "minutes_document": "", "attendees": 3, "url": "u"}


def item(gss, mid, iid, d, title, text):
    return {"item_id": f"{gss}:{mid}:{iid}", "meeting_id": f"{gss}:{mid}", "gss": gss, "date": d, "year": d.year,
            "position": 0, "number": f"{iid}.", "title": title, "agenda_text": "", "minutes_text": text,
            "minutes_source": "html", "vote_tables": "", "is_decision": False, "is_restricted": False,
            "is_call_in": False, "declaration_count": 0, "documents": 0, "url": f"https://example/{gss}/{iid}"}


def member(gss, mid, d, member_id, name, party):
    return {"meeting_id": f"{gss}:{mid}", "gss": gss, "date": d, "year": d.year, "member_id": member_id,
            "member_type": "U", "name": name, "role": "Committee Member", "attendance": "Present, as expected",
            "party_label": party, "party": party, "ward": ""}


@pytest.fixture
def settings(tmp_path):
    s = load_settings(**{"embedding.backend": "hashing", "embedding.dim": 64})
    s = replace(s, data_dir=tmp_path)
    d1, d2 = date(2025, 2, 26), date(2025, 3, 5)
    root = s.parquet_dir
    store.parquet.write(root, "meetings", BARNSLEY, [meeting(BARNSLEY, 1, d1)])
    store.parquet.write(root, "items", BARNSLEY, [item(
        BARNSLEY, 1, 10, d1, "Notice of Motion - Weekly Bin Collections",
        "Councillor Kitching moved that weekly bin collections be restored.\nMr J Bloggs asked about recycling "
        "centres.\nUpon being put to the vote the motion was lost.")])
    store.parquet.write(root, "attendance", BARNSLEY, [
        member(BARNSLEY, 1, d1, "1", "Councillor Hannah Kitching", "LD"),
        member(BARNSLEY, 1, d1, "2", "Councillor Sir Steve Houghton", "LAB"),
        member(BARNSLEY, 1, d1, "3", "Councillor Robin Franklin", "LAB")])
    store.parquet.write(root, "meetings", GUILDFORD, [meeting(GUILDFORD, 2, d2)])
    store.parquet.write(root, "items", GUILDFORD, [item(
        GUILDFORD, 2, 20, d2, "Waste and Recycling Strategy",
        "Councillor Julia McShane introduced the waste and recycling strategy, including fortnightly bin "
        "collections.\nRESOLVED that the strategy be adopted.")])
    store.parquet.write(root, "attendance", GUILDFORD, [
        member(GUILDFORD, 2, d2, "7", "Councillor Julia McShane", "LD"),
        member(GUILDFORD, 2, d2, "8", "Councillor Tim Anderson", "LD"),
        member(GUILDFORD, 2, d2, "9", "Councillor Paul Spooner", "CON")])
    for gss in (BARNSLEY, GUILDFORD):
        store.parquet.write(root, "votes", gss, [])
    idx = Indexer(s)
    idx.index_all()
    embed_pending(s, idx.index, idx.state, HashingEmbedder(64))
    return s


def test_passages_carry_control_parties_and_redaction(settings):
    rows = Engine(settings, HashingEmbedder(64), TODAY).index.passages().to_arrow().to_pylist()
    barnsley = next(r for r in rows if r["gss"] == BARNSLEY)
    assert barnsley["control"] == "LAB"                 # two of three members listed are Labour
    assert barnsley["parties"] == ["LD"]                # Councillor Kitching is named
    assert "Bloggs" not in barnsley["text"] and "[name removed]" in barnsley["text"]
    guildford = next(r for r in rows if r["gss"] == GUILDFORD)
    assert guildford["control"] == "LD"


def test_search_is_balanced_and_filters(settings):
    eng = Engine(settings, HashingEmbedder(64), TODAY)
    res = eng.search("bin collections", Filters(), limit=5)
    assert {r["gss"] for r in res.records} == {BARNSLEY, GUILDFORD}
    assert set(res.evidence["groups"]) == {"Councils controlled by Labour", "Councils controlled by the Liberal Democrats"}
    res = eng.search("bin collections", Filters(control=["LD"]), limit=5)
    assert {r["gss"] for r in res.records} == {GUILDFORD}
    res = eng.search("bin collections", Filters(parties=["LD"], councils=[BARNSLEY]), limit=5)
    assert [r["gss"] for r in res.records] == [BARNSLEY]


def test_offline_plan():
    plan = parse_offline("What have Labour-run councils decided about bin collections since 2023?", TODAY)
    assert plan.filters.control == ["LAB"] and plan.filters.date_from == date(2023, 1, 1)
    assert "bin collections" in plan.search_text and "labour" not in plan.search_text
    plan = parse_offline("What have Green councillors in Barnsley said about libraries?", TODAY)
    assert plan.filters.parties == ["GRN"] and plan.filters.councils == [BARNSLEY]


def test_the_home_pages_example_about_control_finds_the_council_and_its_votes():
    """The research plan of 8 December 2026, C4 (decision 70): the example asks about one council's control and its
    budget, so it is searched in that council's minutes, for its named votes, grouped by control."""
    from councils.api.app import EXAMPLES
    question = next(e for e in EXAMPLES if e.startswith("Which party runs "))
    plan = parse_offline(question, TODAY)
    assert plan.filters.councils == ["E06000023"] and plan.wants_votes and plan.group_by == "control"
    assert "budget" in plan.search_text and not plan.unresolved_councils


def test_pipeline_end_to_end_is_grounded(settings):
    client = FakeClient()
    pipe = Pipeline(settings, Engine(settings, HashingEmbedder(64), TODAY), model=as_model(client), today=TODAY)
    out = answer_once(pipe, AskRequest("What have councils decided about bin collections?"))
    srcs = out["sources"]["sources"]
    assert srcs and all("party in overall control of the council on the date" in s["title"] for s in srcs)
    # Barnsley is under Labour control; the councillor who moved the motion is a Liberal Democrat, and is marked so
    # (decision 27). Guildford's councillor is of the party in control, and isn't
    assert any("Councillor Hannah Kitching (Liberal Democrats; not the party in control)" in s["title"] for s in srcs)
    assert any(s["named"] == ["Councillor Julia McShane (Liberal Democrats)"] for s in srcs)
    answer = out["final"]["answer"]
    assert answer["citations_total"] == 1 and answer["citations_invalid"] == 0
    assert answer["unsupported_segments"] == 1          # the uncited sentence is marked, not passed off as sourced
    assert answer["loaded_words"] == 1                  # "fiasco" in the model's own voice is flagged
    sent = client.calls[0]["messages"][0]["content"]
    assert all("Bloggs" not in b["text"] for s in sent if s["type"] == "search_result" for b in s["content"])


def test_the_pipeline_says_when_the_checks_begin(settings, monkeypatch):
    """Once the model's text is complete and before the checks run, a ``progress`` event with ``step: "checking"``
    (the charity's family/BRIEFINGS.md, "The wait", kit 2.3.0): the page shows the checking line from then until the
    final event, so the seconds the checks take never look finished. Once, after the last text, before the final."""
    import councils.rag.pipeline as pipeline

    seen: list[dict] = []
    checks = pipeline.check_briefing

    def watched(*a, **kw):
        assert seen[-1] == {"type": "progress", "step": "checking"}, "the checks ran before the page was told"
        return checks(*a, **kw)

    monkeypatch.setattr(pipeline, "check_briefing", watched)
    pipe = Pipeline(settings, Engine(settings, HashingEmbedder(64), TODAY), model=as_model(FakeClient()), today=TODAY)
    for ev in pipe.run(AskRequest("What have councils decided about bin collections?")):
        seen.append(ev)
    kinds = [e["type"] for e in seen]
    assert kinds.count("progress") == 1 and kinds[-2:] == ["progress", "final"]
    assert kinds.index("progress") > max(i for i, k in enumerate(kinds) if k in ("text", "citation"))

    # not when the model declined (there is nothing to check), nor when nothing was found (no model, no checks)
    pipe = Pipeline(settings, Engine(settings, HashingEmbedder(64), TODAY), model=as_model(FakeClient(refuse=True)),
                    today=TODAY)
    assert all(e["type"] != "progress" for e in pipe.run(AskRequest("What have councils decided about bins?")))
    pipe = Pipeline(settings, Engine(settings, HashingEmbedder(64), TODAY), model=as_model(FakeClient()), today=TODAY)
    req = AskRequest("anything", plan={"search_text": "bin collections", "filters": {
        "date_from": "2019-01-01", "date_to": "2019-01-02"}})
    assert all(e["type"] != "progress" for e in pipe.run(req))


def test_pipeline_returns_no_records_without_calling_the_model(settings):
    client = FakeClient()
    pipe = Pipeline(settings, Engine(settings, HashingEmbedder(64), TODAY), model=as_model(client), today=TODAY)
    req = AskRequest("anything", plan={"search_text": "bin collections", "filters": {
        "date_from": "2019-01-01", "date_to": "2019-01-02"}})
    answer = answer_once(pipe, req)["final"]["answer"]
    assert answer["no_records"] is True and client.calls == []
    # the same counts as a written answer carries, so readers of the answer need no special case
    assert (answer["unsupported_segments"], answer["citations_total"], answer["grounded_ratio"]) == (0, 0, 1.0)


def test_pipeline_reports_refusals_instead_of_answering(settings):
    """The model declining to answer is an error for the reader (as Where MPs Stand). Before, its empty answer was
    checked and sent as a briefing with nothing unsupported and a grounded ratio of 1.0."""
    pipe = Pipeline(settings, Engine(settings, HashingEmbedder(64), TODAY), model=as_model(FakeClient(refuse=True)),
                    today=TODAY)
    out = answer_once(pipe, AskRequest("What have councils decided about bin collections?"))
    assert "final" not in out and out["sources"]["sources"]
    assert out["error"]["message"] == "The model declined to answer this question."
    assert out["error"]["usage"]["input_tokens"] == 1000      # the call was still paid for


def test_reindex_keeps_embeddings_of_unchanged_passages_and_updates_tags(settings):
    idx = Indexer(settings)
    before = idx.index.vectors().count_rows()
    assert before and all(v["embedded"] for v in idx.state.data.values())
    # the party label changes (as after a new rule in parse/parties.py): tags change, text doesn't
    rows = store.parquet.read(settings.parquet_dir, "attendance", GUILDFORD)
    store.parquet.write(settings.parquet_dir, "attendance", GUILDFORD,
                        [r | {"party": "GRN"} if r["member_id"] == "7" else r for r in rows])
    idx.index_all()
    assert idx.index.vectors().count_rows() == before
    assert all(v["embedded"] for v in idx.state.data.values())
    vec_rows = idx.index.vectors().search().where(f"gss = '{GUILDFORD}'").limit(None).to_list()
    assert all("GRN" in r["parties"] for r in vec_rows)


def test_one_sided_vote_is_marked_as_possibly_incomplete(settings):
    from councils.rag.sources import Lookup
    store.parquet.write(settings.parquet_dir, "votes", BARNSLEY, [{
        "vote_id": f"{BARNSLEY}:1:10:0", "item_id": f"{BARNSLEY}:1:10", "meeting_id": f"{BARNSLEY}:1", "gss": BARNSLEY,
        "date": date(2025, 2, 26), "year": 2025, "question": "motion", "outcome": "", "member_id": "1",
        "name": "Kitching", "vote": "for", "excerpt": ""}])
    blocks = Lookup(settings, {BARNSLEY}).vote_blocks(f"{BARNSLEY}:1:10", BARNSLEY, date(2025, 2, 26))
    assert len(blocks) == 1 and "Only this side is recorded here" in blocks[0]
    assert "Kitching (Liberal Democrats)" in blocks[0]


def test_a_vote_is_given_with_the_words_before_it_and_only_a_result_that_agrees(settings):
    """The research plan of 8 December 2026, B3 and K5: what was put to the vote and who moved it, from the minutes'
    words before it; and "carried" is not given for a vote whose names show it lost."""
    from councils.rag.sources import Lookup
    excerpt = ("The meeting debated the proposal. Amendment 2, moved by Councillor Kitching, was put to the vote. "
               "For: Councillor Kitching. Against: Councillors Houghton and Franklin.")
    rows = [{"vote_id": f"{BARNSLEY}:1:10:0", "item_id": f"{BARNSLEY}:1:10", "meeting_id": f"{BARNSLEY}:1",
             "gss": BARNSLEY, "date": date(2025, 2, 26), "year": 2025, "question": "amendment", "outcome": "carried",
             "member_id": mid, "name": name, "vote": side, "excerpt": excerpt}
            for mid, name, side in (("1", "Kitching", "for"), ("2", "Houghton", "against"), ("3", "Franklin", "against"))]
    store.parquet.write(settings.parquet_dir, "votes", BARNSLEY, rows)
    block, = Lookup(settings, {BARNSLEY}).vote_blocks(f"{BARNSLEY}:1:10", BARNSLEY, date(2025, 2, 26))
    assert block.startswith("Named vote recorded in these minutes on the amendment (Amendment 2). The minutes just "
                            "before it: “The meeting debated the proposal. Amendment 2, moved by Councillor Kitching, "
                            "was put to the vote.”")
    assert "carried" not in block


def test_councils_stored_under_replaced_codes_can_be_moved(tmp_path):
    import importlib.util
    import sys
    from pathlib import Path

    scripts = Path(__file__).resolve().parents[1] / "scripts"
    sys.path.insert(0, str(scripts))
    spec = importlib.util.spec_from_file_location("recode_councils", scripts / "recode_councils.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    raw, pq = tmp_path / "raw", tmp_path / "parquet"
    (raw / "modgov" / "E08000016" / "meeting").mkdir(parents=True)
    (raw / "modgov" / "E08000016" / "meeting" / "1.xml").write_text("<x/>")
    (pq / "items").mkdir(parents=True)
    (pq / "items" / "E08000016.parquet").write_text("old")
    assert mod.recode(raw, pq, "E08000016", "E08000038", dry_run=True)
    assert (raw / "modgov" / "E08000016").exists()
    mod.recode(raw, pq, "E08000016", "E08000038", dry_run=False)
    assert (raw / "modgov" / "E08000038" / "meeting" / "1.xml").exists()
    assert not (raw / "modgov" / "E08000016").exists() and not (pq / "items" / "E08000016.parquet").exists()


def test_the_claude_client_gives_up_after_five_minutes(settings):
    from wts_core.adapters import has_model, model_client

    from councils.config import SITE

    env = {"COUNCILS_ANTHROPIC_API_KEY": "test-key"}
    model = model_client(settings, SITE, env)
    client = model.client
    assert client.timeout.read == 300.0 and client.timeout.connect == 10.0 and client.max_retries == 2
    assert client.api_key == "test-key" and str(client.base_url).startswith("https://api.anthropic.com")
    # the site's own name for the key, then the SDK's, then the key file in the data folder; with none, no model
    assert has_model(settings, SITE, env) and has_model(settings, SITE, {"ANTHROPIC_API_KEY": "k"})
    assert not has_model(settings, SITE, {})
    (settings.data_dir / "anthropic_api_key").write_text("from-the-file\n")
    assert has_model(settings, SITE, {}) and model_client(settings, SITE, {}).api_key == "from-the-file"
    # never an ANTHROPIC_BASE_URL inherited from another tool
    assert model_client(settings, SITE, {"ANTHROPIC_BASE_URL": "https://elsewhere.example"}).base_url == \
        "https://api.anthropic.com"


def test_an_update_with_no_changes_writes_nothing_to_the_index(settings):
    """Every write to a LanceDB table makes a new version, and each rebuild of the indices leaves the old one on
    disk, so an update with nothing new must write nothing; one with changes merges them and cleans up."""
    from councils.index.build import update_index
    from councils.index.lance import open_index

    idx = open_index(settings)

    def versions():
        return idx.versions()

    before = versions()
    assert set(before) == {"passages", "vectors"}
    out = update_index(settings, [], HashingEmbedder(64))
    assert out == {"passages_embedded": 0, "still_to_embed": 0, "index": "unchanged"} and versions() == before

    # a council whose stored meetings changed: its rows are merged into the indices, not built again
    out = update_index(settings, [GUILDFORD], HashingEmbedder(64))
    assert out["index"] == "merged" and versions() != before
    assert not idx.unmerged() and idx.has_word_index()
    eng = Engine(settings, HashingEmbedder(64), TODAY)
    assert {r["gss"] for r in eng.search("bin collections", Filters(), limit=5).records} == {BARNSLEY, GUILDFORD}


def test_meaning_search_is_trained_again_once_it_has_grown_by_more_than_a_fifth(settings, tmp_path):
    """The rule is the shared package's, which was Where Countries Stand's: more than 1.2 times the rows it was
    trained on, and an unknown count retrains once. This site used "at least", and rebuilt its word index at the
    same time. The count it was trained on is kept where this site kept
    it (vector_index.json in the index folder), so it carries over."""
    from wts_core.adapters.lancedb import TRAINED_FILE, vector_index_due

    from councils.index.lance import open_index

    assert TRAINED_FILE == "vector_index.json"
    idx = open_index(settings)
    assert idx.min_vector_index_rows == 10_000 and idx.vector_index_growth == 1.2
    assert idx.trained_on() is None                  # two vectors: too few for an index to have been trained
    (settings.index_dir / TRAINED_FILE).write_text('{"vectors": 10000}')
    assert open_index(settings).trained_on() == 10_000
    for n, again in ((11_999, False), (12_000, False), (12_001, True)):
        assert vector_index_due(n, 10_000, True, minimum=10_000, growth=1.2) is again, n
    assert not vector_index_due(9_999, None, False, minimum=10_000)      # too few to index at all
    assert vector_index_due(10_000, None, False, minimum=10_000)         # the first time there are enough


def test_the_index_records_its_embedder_and_never_mixes_another_models_vectors(settings):
    """New with the shared package: the index says what it was built with (wts_index.json beside its tables). An
    index built with one embedding model takes no vectors from another, and is not searched by meaning with
    another's: search by words carries on, the update says so, and `councils embed --again` starts it afresh."""
    import json

    from typer.testing import CliRunner
    from wts_core.ports import IndexOutOfDate

    from councils.cli import app
    from councils.index.build import Indexer, embed_again, embed_pending, update_index
    from councils.index.lance import open_index

    meta = json.loads((settings.index_dir / "wts_index.json").read_text())
    assert (meta["embedder_id"], meta["dimension"], meta["schema_version"]) == ("hashing-64", 64, 1)
    other = HashingEmbedder(32)                                        # another model, of another dimension
    with pytest.raises(IndexOutOfDate):
        open_index(settings, other)
    with pytest.raises(IndexOutOfDate):
        embed_pending(settings, None, Indexer(settings).state, other)
    eng = Engine(settings, other, TODAY)
    found = eng.search("bin collections", Filters(), limit=5)
    assert {r["gss"] for r in found.records} == {BARNSLEY, GUILDFORD} and found.semantic_available is False
    out = update_index(settings, [GUILDFORD], other)
    assert out["index"] == "merged" and out["passages_embedded"] == 0 and out["meaning_search"].startswith("off: ")
    assert "councils embed --again" in out["meaning_search"]
    assert open_index(settings).stats() == {"passages": 2, "vectors": 1}       # Guildford's are to embed again
    # embedded afresh with the new model: every vector is the new model's
    assert embed_again(settings, other) == 2
    assert open_index(settings).stats()["vectors"] == 0
    assert embed_pending(settings, None, Indexer(settings).state, other) == 2
    assert open_index(settings, other).stats() == {"passages": 2, "vectors": 2}
    assert Engine(settings, other, TODAY).search("bin collections", Filters(), limit=5).semantic_available is True
    # and from the command line, back to the model the settings name
    import os

    os.environ["COUNCILS_DATA_DIR"] = str(settings.data_dir)
    try:
        config = settings.data_dir / "settings.local.toml"
        config.write_text('[embedding]\nbackend = "hashing"\ndim = 64\n')
        r = CliRunner().invoke(app, ["embed", "--again"])
    finally:
        del os.environ["COUNCILS_DATA_DIR"]
    assert r.exit_code == 0 and r.output.splitlines() == ["2 council-years to embed again", "2 passages embedded"]
    assert open_index(settings, HashingEmbedder(64)).stats() == {"passages": 2, "vectors": 2}


def test_lancedb_logs_only_errors_unless_told_otherwise(tmp_path):
    """LanceDB warns once per cluster while the vector index is small, which filled the update logs."""
    import os
    import subprocess
    import sys

    code = ("import os, councils.config, councils.index.lance as l; "
            "l.open_index(councils.config.load_settings()); print(os.environ['LANCEDB_LOG'])")
    env = {k: v for k, v in os.environ.items() if k != "LANCEDB_LOG"} | {"COUNCILS_DATA_DIR": str(tmp_path)}
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "error"
    out = subprocess.run([sys.executable, "-c", code], env={**env, "LANCEDB_LOG": "debug"}, capture_output=True,
                         text=True, check=True)
    assert out.stdout.strip() == "debug"


# The audit of December 2026 (docs/EVALUATION.md): a question about one council had at most two sources, and names
# as people write them ("east herts", "bcp", "Hammersmith and Fulham") were not matched to their councils, so the
# whole record answered instead and the briefing said "No records found."

def test_a_council_the_question_names_gives_more_than_two_sources(settings):
    """Barnsley's budget at eight meetings and Guildford's at three. Where the councils found can fill the places
    at two each, two from each (decision 12); asked about Barnsley, all eight (decision 49)."""
    root = settings.parquet_dir
    days = [date(2025, m, 3) for m in range(1, 9)]
    store.parquet.write(root, "meetings", BARNSLEY, [meeting(BARNSLEY, n, d) for n, d in enumerate(days, 1)])
    store.parquet.write(root, "items", BARNSLEY, [item(
        BARNSLEY, n, 100 + n, d, f"Budget update {n}",
        f"The council considered the revenue budget and council tax, and savings of £{n}m.\nRESOLVED that the "
        "budget report be noted.") for n, d in enumerate(days, 1)])
    store.parquet.write(root, "attendance", BARNSLEY, [member(BARNSLEY, n, d, "2", "Councillor Sir Steve Houghton",
                                                              "LAB") for n, d in enumerate(days, 1)])
    store.parquet.write(root, "meetings", GUILDFORD, [meeting(GUILDFORD, n, d) for n, d in enumerate(days[:3], 1)])
    store.parquet.write(root, "items", GUILDFORD, [item(
        GUILDFORD, n, 200 + n, d, f"Budget {n}", "The council considered the revenue budget, council tax and "
        "savings.\nRESOLVED that the budget be agreed.") for n, d in enumerate(days[:3], 1)])
    store.parquet.write(root, "attendance", GUILDFORD, [member(GUILDFORD, n, d, "7", "Councillor Julia McShane",
                                                               "LD") for n, d in enumerate(days[:3], 1)])
    idx = Indexer(settings)
    idx.index_all()
    embed_pending(settings, idx.index, idx.state, HashingEmbedder(64))
    eng = Engine(settings, HashingEmbedder(64), TODAY)
    wide = eng.search("revenue budget council tax savings", Filters(), limit=4)
    assert sorted(r["gss"] for r in wide.records) == sorted([BARNSLEY, BARNSLEY, GUILDFORD, GUILDFORD])
    # too few councils to fill 24 places at two each: no place is left empty for the cap's sake
    assert len(eng.search("revenue budget council tax savings", Filters(), limit=24).records) == 11
    named = eng.search("revenue budget council tax savings", Filters(councils=[BARNSLEY]), limit=24)
    assert len(named.records) == 8 and {r["gss"] for r in named.records} == {BARNSLEY}
    # one meeting still gives one item
    assert len({r["record_id"].rsplit(":", 1)[0] for r in named.records}) == len(named.records)


def test_the_cap_is_lifted_only_where_too_few_councils_were_found_to_fill_the_places():
    from councils.engine import per_council

    ranking = {"max_per_council": 2}
    assert per_council(ranking, 40, 24) == 2 and per_council(ranking, 12, 24) == 2
    assert per_council(ranking, 1, 24) == 24 and per_council(ranking, 2, 24) == 12
    assert per_council(ranking, 3, 24) == 8 and per_council(ranking, 11, 24) == 3
    assert per_council(ranking, 0, 24) == 2


@pytest.mark.parametrize(("written", "gss"), [
    ("east herts", "E07000242"), ("East Herts", "E07000242"), ("St Albans", "E07000240"), ("st. albans", "E07000240"),
    ("North Herts Council", "E07000099"), ("bcp", "E06000058"), ("BCP Council", "E06000058"),
    ("Hammersmith and Fulham", "E09000013"), ("hammersmith & fulham", "E09000013"), ("Anglesey", "W06000001"),
    ("brighton and hove", "E06000043"), ("stoke-on-trent", "E06000021"), ("Telford and Wrekin", "E06000020"),
    ("Greater Lincolnshire", "E47000017"), ("West Yorkshire", "E47000003"), ("the West Yorkshire mayor", "E47000003"),
    ("London Assembly", "E12000007"), ("Mayor of London", "E12000007"), ("City of London", "E09000001"),
    ("portsmuth", "E06000044"), ("sheffeild", "E08000039"), ("Isles of Scilly", "E06000053"),
    ("Lancashire", "E10000017"), ("Birmingham City Council", "E08000025"), ("Camden", "E09000007"),
    # not a council the site lists: a town council, an abolished county, a region, a person, two Kingstons
    ("Salisbury City Council", None), ("Northamptonshire County Council", None), ("London", None),
    ("West Midlands", None), ("North East", None), ("Andy Burnham", None), ("Kingston", None),
])
def test_council_names_as_people_write_them(written, gss):
    from councils.rag.query_parse import resolve_council

    assert resolve_council(written) == gss


def test_every_alias_is_a_council_in_the_registry():
    from councils.rag.query_parse import ALIASES
    from councils.registry import councils

    assert set(ALIASES.values()) <= set(councils())


def test_short_names_lose_only_the_kind_of_council():
    from councils.registry import councils

    assert councils()["E07000240"].short_name == "St Albans"
    assert councils()["E06000053"].short_name == "Isles of Scilly"
    assert councils()["E09000001"].short_name == "City of London"


def test_the_model_reading_is_resolved_to_councils_and_regions(settings):
    from wts_core.ports import Usage

    from councils.rag.pipeline import plan_note
    from councils.rag.query_parse import ParsedQuery, parse_with_model

    def reading(**given):
        fields = {"search_text": "council tax", "date_from": "2022-01-01", "date_to": None, "councils": [],
                  "control": [], "parties": [], "nations": [], "council_types": [], "kinds": [],
                  "group_by": "control", "wants_votes": False, "interpretation": "x"} | given
        model = NS(structured=lambda request, schema: (ParsedQuery(**fields), Usage()))
        return parse_with_model(model, settings, "q", TODAY)[0]

    plan = reading(councils=["east herts", "Salisbury City Council"])
    assert plan.filters.councils == ["E07000242"] and plan.unresolved_councils == ["Salisbury City Council"]
    assert "not matched to a council or strategic authority the site lists" in plan_note(plan)
    assert "Salisbury City Council" in plan_note(plan)
    plan = reading(regions=["Yorkshire and the Humber"], nations=["england"])
    assert plan.filters.regions == ["E12000003"] and "regions: Yorkshire and the Humber" in plan_note(plan)
    # an authority's name for its area is not the authority
    from councils.rag.query_parse import parse_with_model as read

    model = NS(structured=lambda request, schema: (ParsedQuery(**{
        "search_text": "buses", "date_from": None, "date_to": None, "councils": ["West Yorkshire"], "control": [],
        "parties": [], "nations": [], "council_types": [], "kinds": [], "group_by": "control", "wants_votes": False,
        "interpretation": "x"}), Usage()))
    plan = read(model, settings, "What have councils in West Yorkshire said about buses?", TODAY)[0]
    assert plan.filters.councils == [] and plan.unresolved_councils == ["West Yorkshire"]
    plan = read(model, settings, "What has the West Yorkshire mayor said about buses?", TODAY)[0]
    assert plan.filters.councils == ["E47000003"]
    # a council named wins over a region: the council is in it
    plan = reading(councils=["Leeds"], regions=["Yorkshire and the Humber"])
    assert plan.filters.councils == ["E08000035"] and plan.filters.regions == []


def test_an_authority_the_question_names_is_kept_and_the_mayors_decisions_only_when_asked_for(settings):
    """The confirming run of December 2026: the model read "London Assembly members" with no council, and "What has
    the West Yorkshire mayor decided" as the mayor's published decisions, against its instructions, as the audit had;
    both searched the wrong records. A strategic authority named by its own name, initials or alias is kept, and
    "mayor" as a kind of meeting only where the question asks for decisions."""
    from wts_core.ports import Usage

    from councils.rag.query_parse import ParsedQuery, parse_with_model

    def read(question, **given):
        fields = {"search_text": "x", "date_from": None, "date_to": None, "councils": [], "control": [],
                  "parties": [], "nations": [], "council_types": [], "kinds": [], "group_by": "control",
                  "wants_votes": False, "interpretation": "x"} | given
        model = NS(structured=lambda request, schema: (ParsedQuery(**fields), Usage()))
        return parse_with_model(model, settings, question, TODAY)[0].filters

    gla, wyca, gmca = "E12000007", "E47000003", "E47000001"
    assert read("How did London Assembly members vote on the Mayor's budget in February 2026?").councils == [gla]
    assert read("What has GMCA decided about buses?").councils == [gmca]
    f = read("What has the West Yorkshire mayor decided about mass transit?", councils=["West Yorkshire Combined "
                                                                                       "Authority"], kinds=["mayor"])
    assert f.councils == [wyca] and f.kinds == []
    assert read("What decisions has the West Yorkshire mayor published on buses?", kinds=["mayor"]).kinds == ["mayor"]
    # the area's name alone, and a council's, are left to the model
    assert read("What have Greater Manchester councils said about buses?").councils == []
    assert read("Which councils have followed Birmingham's example on bin strikes?").councils == []


def test_the_built_in_rules_read_regions():
    plan = parse_offline("What have councils in the North East said about child poverty?", TODAY)
    assert plan.filters.regions == ["E12000001"] and plan.filters.nations == []
    assert parse_offline("What have councils in Yorkshire decided about flood defences?", TODAY).filters.regions \
        == ["E12000003"]
    assert parse_offline("What has the North East Combined Authority decided about buses?", TODAY).filters.regions \
        == []
    assert parse_offline("What have London councils said about temporary accommodation?", TODAY).filters.regions \
        == []


@pytest.mark.parametrize(("question", "councils"), [
    ("east herts council tax", ["E07000242"]), ("bcp council tax", ["E06000058"]),
    ("hammersmith and fulham council tax", ["E09000013"]), ("stoke-on-trent council tax", ["E06000021"]),
    ("What has Andrea Jenkyns done as mayor of Greater Lincolnshire?", ["E47000017"]),
    ("What has the West Yorkshire mayor decided about mass transit?", ["E47000003"]),
    # an authority's name for its area is not the authority, and a one-word name in lower case is not read
    ("What have councils in West Yorkshire said about buses?", []), ("the council tax in reading", []),
])
def test_the_built_in_rules_read_council_names_as_searches_are_typed(question, councils):
    plan = parse_offline(question, TODAY)
    assert plan.filters.councils == councils
    if councils:
        assert "herts" not in plan.search_text and "bcp" not in plan.search_text
