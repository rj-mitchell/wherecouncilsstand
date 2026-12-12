"""A small made-up record for running the site without the real data: three councils' meetings, members and named
votes, one made-up statement beside a vote, one strategic authority's board and scrutiny meetings (South
Yorkshire, of which Barnsley is a constituent council), indexed with the offline test embedder, and two topic
briefings written by the site's own weekly command with a stand-in for the model. Used by CI's
accessibility check (scripts/a11y.mjs), and handy for working on the pages.

    uv run python scripts/fixture_site.py /tmp/councils-fixture
    COUNCILS_DATA_DIR=/tmp/councils-fixture uv run councils serve

A folder this script made before is emptied first; any other folder must be empty. Nothing here is real minutes: the councils are real, the meetings and votes are not.
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import date
from pathlib import Path

BARNSLEY, GUILDFORD, CARDIFF = "E08000038", "E07000209", "W06000015"
SOUTH_YORKSHIRE = "E47000002"
FIXTURE_MARK = "FIXTURE.txt"


def meeting(gss: str, mid: int, d: date, kind: str = "council") -> dict:
    title = {"council": "Full Council", "cabinet": "Cabinet", "policy": "Policy and Resources Committee",
             "board": "Mayoral Combined Authority Board", "scrutiny": "Overview and Scrutiny Committee"}[kind]
    return {"meeting_id": f"{gss}:{mid}", "gss": gss, "council": gss,
            "committee_id": 1 if kind in ("council", "board") else 2,
            "committee_title": title, "kind": kind, "date": d, "year": d.year, "status": "", "location": "",
            "webcast": False, "minutes_published": True, "items": 1, "items_with_minutes": 1, "earlier_minutes": "",
            "minutes_document": "", "attendees": 3, "url": f"https://example.org/{gss}/meetings/{mid}"}


def item(gss: str, mid: int, iid: int, d: date, title: str, text: str) -> dict:
    return {"item_id": f"{gss}:{mid}:{iid}", "meeting_id": f"{gss}:{mid}", "gss": gss, "date": d, "year": d.year,
            "position": 0, "number": f"{iid}.", "title": title, "agenda_text": "", "minutes_text": text,
            "minutes_source": "html", "vote_tables": "", "is_decision": False, "is_restricted": False,
            "is_call_in": False, "declaration_count": 0, "documents": 0,
            "url": f"https://example.org/{gss}/items/{iid}"}


def member(gss: str, mid: int, d: date, member_id: str, name: str, party: str) -> dict:
    return {"meeting_id": f"{gss}:{mid}", "gss": gss, "date": d, "year": d.year, "member_id": member_id,
            "member_type": "U", "name": name, "role": "Committee Member", "attendance": "Present, as expected",
            "party_label": party, "party": party, "ward": ""}


def authority_members(mid: int, d: date) -> list[dict]:
    """South Yorkshire's board: its mayor, Barnsley's leader (as in Barnsley's own fixture, so his party comes from
    there), and an appointed member who isn't a councillor, whose name isn't kept (decision 20)."""
    base = {"meeting_id": f"{SOUTH_YORKSHIRE}:{mid}", "gss": SOUTH_YORKSHIRE, "date": d, "year": d.year,
            "member_type": "U", "attendance": "Present, as expected", "ward": ""}
    return [
        {**base, "member_id": "101", "name": "Mayor Oliver Coppard", "role": "Chair", "party_label": "LAB",
         "party": "LAB", "member_role": "mayor", "party_source": "as elected", "representing": "SYMCA",
         "home_gss": ""},
        {**base, "member_id": "102", "name": "Councillor Steve Houghton", "role": "Committee Member",
         "party_label": "LAB", "party": "LAB", "member_role": "constituent", "party_source": "home council",
         "representing": "Barnsley Council", "home_gss": BARNSLEY},
        {**base, "member_id": "", "name": "[name removed]", "role": "Committee Member", "party_label": "",
         "party": "", "member_role": "appointed", "party_source": "", "representing": "Business Advisory Board",
         "home_gss": ""},
    ]


AUTHORITY_ITEMS = [
    ("board", "Bus Franchising", "The Mayor introduced the report on bus franchising across South Yorkshire. RESOLVED "
                                 "that the Board approve the move to a franchised bus network."),
    ("board", "Mayoral Budget and Precept 2025/26", "The Board considered the Mayor's budget and the mayoral precept. "
                                                    "RESOLVED that the budget be approved."),
    ("scrutiny", "Bus Services Performance", "Councillor Houghton asked about bus punctuality. The Committee noted the "
                                             "report on bus services."),
]


def vote(gss: str, mid: int, iid: int, d: date, sides: list[tuple[str, str, str]], outcome: str) -> list[dict]:
    excerpt = (f"A recorded vote was taken. For: {', '.join(n for _, n, s in sides if s == 'for')}. Against: "
               f"{', '.join(n for _, n, s in sides if s == 'against')}. The motion was {outcome}.")
    return [{"vote_id": f"{gss}:{mid}:{iid}:0", "item_id": f"{gss}:{mid}:{iid}", "meeting_id": f"{gss}:{mid}",
             "gss": gss, "date": d, "year": d.year, "question": "motion", "outcome": outcome, "member_id": m,
             "name": n, "vote": side, "excerpt": excerpt} for m, n, side in sides]


COUNCILLORS = {
    BARNSLEY: [("1", "Councillor Hannah Kitching", "LD"), ("2", "Councillor Steve Houghton", "LAB"),
               ("3", "Councillor Robin Franklin", "LAB"), ("4", "Councillor Peter Fielding", "REF"),
               ("5", "Councillor Sarah Tattersall", "LAB")],
    GUILDFORD: [("7", "Councillor Julia McShane", "LD"), ("8", "Councillor Tim Anderson", "LD"),
                ("9", "Councillor Paul Spooner", "CON"), ("10", "Councillor Ruth Brothwell", "GRN"),
                ("11", "Councillor Carla Morson", "LD")],
    CARDIFF: [("20", "Councillor Huw Thomas", "LAB"), ("21", "Councillor Rhys Taylor", "LD"),
              ("22", "Councillor Adrian Robson", "CON"), ("23", "Councillor Owen Jones", "LAB"),
              ("24", "Councillor Andrea Gibson", "PC")],
}
ITEMS = {
    BARNSLEY: [("Notice of Motion - Weekly Bin Collections",
                "Councillor Kitching moved that weekly bin collections be restored. Upon being put to the vote the "
                "motion was lost."),
               ("Budget 2025/26", "The Cabinet recommended the revenue budget and council tax for 2025/26. RESOLVED "
                                  "that the budget be approved."),
               ("Library Strategy", "The Cabinet considered the library strategy, including community libraries. "
                                    "RESOLVED that the strategy be adopted.")],
    GUILDFORD: [("Waste and Recycling Strategy",
                 "Councillor McShane introduced the waste and recycling strategy, including fortnightly bin "
                 "collections. RESOLVED that the strategy be adopted."),
                ("Climate Emergency Motion", "Councillor Anderson moved that the council declare a climate emergency. "
                                             "Upon being put to the vote the motion was carried."),
                ("Public Toilets", "The Executive considered the future of public toilets in the town centre.")],
    CARDIFF: [("Second Homes Council Tax Premium",
               "The Cabinet considered a council tax premium on second homes and long-term empty homes. RESOLVED that "
               "the premium be set at 100 per cent."),
              ("Bus Services", "Councillor Thomas reported on supported bus services. RESOLVED that the report be noted."),
              ("Motion on Local Libraries", "Councillor Taylor moved that no branch library be closed. Upon being put "
                                            "to the vote the motion was carried.")],
}


# A saved briefing on the made-up record, for checking the briefing's page (scripts/a11y.mjs) and for working on it:
# its question says it is made up, its sources are what the site's own search finds for it, and its words were written
# here, by hand, citing them. The site's own checks (rag/checks.py) were run over it, so its marks are theirs: a
# quotation found word for word, one not found, a sentence no source supports, and one whose citation was removed.
FIXTURE_BRIEFING = "madeupbriefing"
FIXTURE_QUESTION = "A made-up question, for testing the site: what have councils decided about libraries, bins and public toilets?"
FIXTURE_BLOCKS = [  # (the words, the item whose minutes they cite, the words quoted from it)
    ("**In brief**\n\n- Councils recorded different decisions on bins: at Barnsley, the minutes record that Councillor "
     "Kitching moved \"that weekly bin collections be restored\"", "Notice of Motion - Weekly Bin Collections",
     "Councillor Kitching moved that weekly bin collections be restored."),
    (" and that the motion was lost.", "Notice of Motion - Weekly Bin Collections",
     "Upon being put to the vote the motion was lost."),
    ("\n- At Guildford, the minutes record that the council resolved \"that the strategy be adopted\", a strategy "
     "\"including weekly bin collections\"", "Waste and Recycling Strategy", "RESOLVED that the strategy be adopted."),
    (".\n\n**Councils controlled by Labour**\n\nAt Barnsley, the cabinet considered \"the library strategy, including "
     "community libraries\"", "Library Strategy", "The Cabinet considered the library strategy, including community "
                                                   "libraries."),
    (". The strategy was welcomed by residents across the borough.", None, None),
    ("\n\n**Councils controlled by the Liberal Democrats**\n\nAt Guildford, the minutes record that the Executive "
     "considered \"the future of public toilets in the town centre\"", "Public Toilets", "The Executive considered the future of public toilets in the town centre."),
    (". Guildford later closed two of them in 2024.", "Public Toilets", "Guildford closed two public toilets in 2024."),
    ("\n\nAbout the evidence: the records come from three councils' full council and cabinet meetings.", None, None),
]


def save_briefing(settings, archive) -> None:
    from datetime import date as day

    from wts_core.checks import check_briefing

    from councils.rag.checks import LOADED_WORDS, VERIFIER
    from councils.rag.pipeline import AskRequest, Pipeline
    from councils.rag.query_parse import parse_offline

    plan = parse_offline(FIXTURE_QUESTION, day(2025, 11, 1), 4, settings.start_date)
    # Cardiff's named vote is hidden while a made-up concern is decided (below): left out, as the site leaves it out
    result, sources = Pipeline(settings).find(plan, AskRequest(question=FIXTURE_QUESTION,
                                                               without_votes=(f"{CARDIFF}:3:30:0",)))
    index = {s.meta["item_title"]: i for i, s in enumerate(sources)}
    blocks = [{"text": words, "citations": [] if item is None else [
        {"type": "search_result_location", "cited_text": quoted, "search_result_index": index[item], "source": None}]}
        for words, item, quoted in FIXTURE_BLOCKS]
    answer = check_briefing(blocks, sources, VERIFIER, LOADED_WORDS)
    archive.save(FIXTURE_QUESTION, {"mode": "summary", "plan": None, "sources_only": False}, [
        {"type": "plan", "plan": plan.to_dict()},
        {"type": "sources", "sources": [s.card() for s in sources], "candidates": result.candidates,
         "semantic": result.semantic_available, "evidence": result.evidence},
        {"type": "final", "answer": answer, "briefing_id": FIXTURE_BRIEFING}], id=FIXTURE_BRIEFING)


# Topic briefings on the made-up record (decision 35), written by the site's own weekly command (councils.topics) as
# of FIXTURE_TODAY, through the real pipeline and checks, with a stand-in for the model that writes from the passages
# it is given: so the topic pages can be checked as they are drawn. Two topics have them; the rest show that they have
# not been written yet.
FIXTURE_TODAY = date(2025, 10, 20)
FIXTURE_TOPICS = ("council-tax-and-budgets", "climate-and-net-zero")


class FixtureModel:
    """A stand-in for the model (``wts_core.ports.ModelClient``), with no network: for each of the first four passages
    it is given, a point quoting the passage's first words, cited to it, under "In brief", then one sentence it cites
    nothing for, so the page shows a passage with no source as well."""

    provider = "fixture"
    supports = frozenset({"citations"})

    def stream(self, request):
        from wts_core.events import Block, Citation, CitationDelta, Completed, TextDelta
        from wts_core.ports import Usage

        blocks = [Block("**In brief**\n\n")]
        for i, doc in enumerate(request.documents[:4]):
            words = " ".join(doc.passages[0].split()[:9]).rstrip(".,;:")
            council = doc.title.split(",")[0].removeprefix("Minutes of ")
            blocks.append(Block(("" if i == 0 else "\n") + f"- {council}: the minutes record “{words}”",
                                (Citation(document=i, quoted=doc.passages[0]),)))
        blocks.append(Block("\n\nAbout the evidence: every council here reached the same view on the question."))

        def events():
            for b in blocks:
                if b.citations:
                    yield CitationDelta(b.citations[0].document, b.citations[0].quoted)
                yield TextDelta(b.text)
            yield Completed(tuple(blocks), "claude-sonnet-5-5", "end_turn", Usage(input_uncached=1000, output=200))

        return events()

    def structured(self, request, schema):
        from wts_core.ports import NoStructuredAnswer

        raise NoStructuredAnswer("the stand-in reads no questions")


def write_topics(settings) -> None:
    from wts_core.adapters.hashing import HashingEmbedder

    from councils import topics
    from councils.api.app import build as site_parts
    from councils.engine import Engine
    from councils.rag.pipeline import Pipeline

    site = site_parts(settings)
    pipeline = Pipeline(settings, Engine(settings, HashingEmbedder(64), FIXTURE_TODAY), model=FixtureModel(),
                        today=FIXTURE_TODAY)
    run = topics.refresh(settings, site.db, pipeline, site.parts, only=FIXTURE_TOPICS, today=FIXTURE_TODAY,
                         without_votes=(f"{CARDIFF}:3:30:0",))
    if len(run.written) != len(FIXTURE_TOPICS):
        sys.exit(f"the made-up topic briefings were not all written: {run.outcomes}")


def build(folder: Path) -> None:
    from wts_core.adapters.hashing import HashingEmbedder

    from councils import store
    from councils.config import load_settings
    from councils.index.build import Indexer, embed_pending

    if folder.exists() and any(folder.iterdir()):
        if not (folder / FIXTURE_MARK).exists():  # never empty a folder this script didn't make
            sys.exit(f"{folder} isn't empty and wasn't made by this script: give an empty or new folder")
        shutil.rmtree(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / FIXTURE_MARK).write_text("Made by scripts/fixture_site.py: a made-up record, safe to delete.\n")
    (folder / "settings.local.toml").write_text('[embedding]\nbackend = "hashing"\ndim = 64\n')
    settings = load_settings()
    root = settings.parquet_dir
    dates = [date(2024, 7, 18), date(2025, 2, 26), date(2025, 10, 15)]
    for gss, items in ITEMS.items():
        meetings, rows, attendance, votes = [], [], [], []
        for n, (d, (title, text)) in enumerate(zip(dates, items, strict=True), start=1):
            kind = "council" if n != 2 else "cabinet"
            meetings.append(meeting(gss, n, d, kind))
            rows.append(item(gss, n, n * 10, d, title, text))
            attendance += [member(gss, n, d, *c) for c in COUNCILLORS[gss]]
            if "vote" in text:
                people = COUNCILLORS[gss]
                won = "carried" in text
                sides = [(m, name.removeprefix("Councillor ").split()[-1],
                          "for" if (i < 3) == won else ("abstain" if i == 4 else "against"))
                         for i, (m, name, _) in enumerate(people)]
                votes += vote(gss, n, n * 10, d, sides, "carried" if won else "lost")
        store.parquet.write(root, "meetings", gss, meetings)
        store.parquet.write(root, "items", gss, rows)
        store.parquet.write(root, "attendance", gss, attendance)
        store.parquet.write(root, "votes", gss, votes)
    meetings, rows, attendance = [], [], []
    for n, (d, (kind, title, text)) in enumerate(zip(dates, AUTHORITY_ITEMS, strict=True), start=1):
        meetings.append(meeting(SOUTH_YORKSHIRE, n, d, kind))
        rows.append(item(SOUTH_YORKSHIRE, n, n * 10, d, title, text))
        attendance += authority_members(n, d) if kind == "board" else authority_members(n, d)[1:2]
    store.parquet.write(root, "meetings", SOUTH_YORKSHIRE, meetings)
    store.parquet.write(root, "items", SOUTH_YORKSHIRE, rows)
    store.parquet.write(root, "attendance", SOUTH_YORKSHIRE, attendance)
    store.parquet.write(root, "votes", SOUTH_YORKSHIRE, [])
    idx = Indexer(settings)
    idx.index_all()
    embed_pending(settings, idx.index, idx.state, HashingEmbedder(64))
    # a statement under the right of reply (decision 22), published beside Barnsley's named vote and so on its page
    # too: plainly made up, from no real person, so the pages can be checked with one shown
    from wts_core.replies import Item

    from councils.api.data import Data
    from councils.replies import open_replies
    from councils.state import open_archive, open_state

    db, record = open_state(settings), Data(settings)
    replies = open_replies(db, lambda: record, open_archive(db))
    sid = replies.submit(
        item=Item(address=f"/votes/{BARNSLEY}:1:10:0", about=BARNSLEY), name="An Example Councillor",
        role="A made-up statement, for testing the site",
        text="This is a made-up statement, to show how one is set beside the record. A real one would be up to 150 "
             "words, in its author's own name, about this vote.\n\nIt would point to the record where it could.",
        link="https://example.org/minutes", email="nobody@example.org")
    replies.publish(sid, checked="A made-up statement, for testing the site: nobody sent it.")
    # the corrections log with two entries (a report closed with a public note, and a briefing withdrawn), and one
    # page hidden while a concern is decided (Cardiff's named vote), so those pages can be checked as a reader
    # would meet them: all plainly made up
    rid = replies.report(kind="error", page=f"/votes/{BARNSLEY}:1:10:0", contact=None,
                         message="A made-up report, for testing the site: nobody sent it.")
    replies.close(rid, outcome="resolved", public_note="A made-up correction, for testing the site: a councillor's "
                                                       "vote was shown on the wrong side, and is now shown as against.")
    archive = open_archive(db)
    archive.save("A made-up question, for testing the site", {}, [], id="madeupbrief")
    archive.withdraw("madeupbrief", "A made-up withdrawal, for testing the site.")
    save_briefing(settings, archive)
    write_topics(settings)
    replies.hide(f"/votes/{CARDIFF}:3:30:0", "A made-up note, for testing the site: we are checking a report that "
                                             "the sides of this vote were read the wrong way round.")
    # and one named vote shown behind a health warning (decision 81): Guildford's, so its page and the lists that link
    # to it can be checked as a reader would meet them
    from councils import cautions

    cautions.add(db, [f"{GUILDFORD}:2:20:0"], "A made-up caution, for testing the site.")
    (folder / "updates.jsonl").write_text(json.dumps(
        {"finished": "2025-10-16T03:41:00", "minutes": 21.5, "councils": 3, "changed": 1, "new_meetings": 1,
         "failed": [], "needs_attention": False}) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: uv run python scripts/fixture_site.py <empty data folder>")
    target = Path(sys.argv[1]).resolve()
    import os

    os.environ["COUNCILS_DATA_DIR"] = str(target)
    build(target)
    print(f"A made-up record for three councils and a strategic authority is in {target}. Run the site on it with:\n"
          f"  COUNCILS_DATA_DIR={target} uv run councils serve")
