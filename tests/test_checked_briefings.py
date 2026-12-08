"""Checked briefings as the Where They Stand family shows them (the charity's family/BRIEFINGS.md, kit 2.1.0, and the
review plan of 21 November 2026, B3 to B6; decision 34): the display rule for quotations on every answer a reader is
shown, the check strip's counts, the share card of a saved briefing, and the home page's proof of the checking.

The example is made the way Where Countries Stand's saved briefing kGfKBI3cRLw went wrong: the model attached a
citation to "in February 2025" rather than to the quotation before it, which the verifier found word for word in that
source, so the page showed the minutes' own words as if nothing supported them. It also has a quotation found word for
word, one not found, a sentence with no source and one whose only citation was removed, all on the made-up record of
tests/test_pipeline.py. The renderer's tests (web/src/__tests__/checked.test.tsx) read the answer as the server shows
it from web/src/__tests__/fixtures/shown-briefing.json, which the first test here checks is exactly what the server
sends: set COUNCILS_WRITE_FIXTURES=1 to write it again after an intended change."""

import copy
import json
import os
import re
from dataclasses import asdict
from pathlib import Path

from fastapi.testclient import TestClient
from test_api import events, site_with
from test_pipeline import FakeClient, settings  # noqa: F401 - the fixture
from wts_core.checks import CheckCounts, check_counts
from wts_core.dates import long_date

from councils.api.app import CouncilsHooks, create_app
from councils.api.plaintext import with_text

ROOT = Path(__file__).parents[1]
SHOWN = ROOT / "web" / "src" / "__tests__" / "fixtures" / "shown-briefing.json"
QUESTION = {"question": "What have councils decided about bin collections?"}
BESIDE = "“that weekly bin collections be restored”"
FOUND = "“the waste and recycling strategy, including fortnightly bin collections”"
MISSING = "“bins will be emptied every week”"
QUOTE = re.compile(r'["“]([^"“”\n]{6,}?)["”]')


def final_of(evs):
    return next(e for e in evs if e.get("type") == "final")


def seg(text, status, sources=(), misquotes=()):
    return {"text": text, "sources": list(sources), "cited": [], "status": status, "loaded": [],
            "misquotes": list(misquotes)}


def the_answer(barnsley: int, guildford: int) -> dict:
    """The checks' answer, as the verifier wrote it under the current rules (version 4), which keep its marks when
    it is shown again."""
    missing = f" The minutes record the cabinet as saying {MISSING}"
    return {"segments": [
        seg("At Barnsley, the minutes record a motion on how often bins are emptied, as when Councillor Kitching moved "
            + BESIDE, "unsupported"),
        seg(" in February 2025", "cited", [barnsley]),
        seg(". ", "connective"),
        seg(f"At Guildford, the minutes record that Councillor Julia McShane introduced {FOUND}", "cited", [guildford]),
        seg(".", "connective"),
        seg(missing, "cited", [guildford], [{"start": missing.index(MISSING), "end": len(missing), "text": MISSING}]),
        seg(". ", "connective"),
        seg("Every council in the region did the same.", "unsupported"),
        seg(" ", "connective"),
        seg("Guildford ended weekly collections in 2019.", "invalid"),
    ], "markdown": "", "no_records": False, "citations_total": 4, "citations_invalid": 1, "grounded_ratio": 0.5,
        "unsupported_segments": 2, "loaded_words": 0, "quotes_total": 3, "quotes_unverified": 1, "rules": 4}


def quotes_with_no_source(answer):
    """The quotations found word for word that are shown inside a passage marked as having no source."""
    out = []
    for s in answer["segments"]:
        if s["status"] in ("unsupported", "invalid") and not s.get("misquotes"):
            out += [q for q in QUOTE.findall(s["text"]) if len(q.split()) >= 3]
    return out


def saved_example(c, site):
    """A saved briefing on the made-up record: the plan and the sources the site found for the question, and the
    answer above."""
    found = events(c.post("/api/ask", json=QUESTION))
    plan = next(e for e in found if e["type"] == "plan")
    sources = next(e for e in found if e["type"] == "sources")
    n = {card["council_name"].split()[0]: card["n"] for card in sources["sources"]}
    final = {"type": "final", "answer": the_answer(n["Barnsley"], n["Guildford"]), "briefing_id": "beside01"}
    site.parts.archive.save(QUESTION["question"], {"mode": "summary"}, [plan, sources, final], id="beside01")
    return sources["sources"], final["answer"]


def test_a_quotation_found_word_for_word_is_never_shown_as_having_no_source(settings):  # noqa: F811
    c, _, site, _ = site_with(settings)
    sources, saved = saved_example(c, site)
    assert quotes_with_no_source(saved)  # as it was saved: the quotation inside a passage with no source
    shown = final_of(c.get("/api/briefings/beside01").json()["events"])["answer"]
    assert quotes_with_no_source(shown) == []
    beside = next(s for s in shown["segments"] if s["text"] == BESIDE)
    assert beside["status"] == "cited" and beside["sources"] == saved["segments"][1]["sources"] and beside["beside"]
    # the words around it keep their mark, and the checks' own counts and text are unchanged
    assert shown["segments"][shown["segments"].index(beside) - 1]["status"] == "unsupported"
    assert {k: v for k, v in shown.items() if k != "segments"} == \
        {k: v for k, v in saved.items() if k != "segments"}
    assert "".join(s["text"] for s in shown["segments"]) == "".join(s["text"] for s in saved["segments"])
    # the strip's counts: 3 of 4 citations, 2 of 3 quotations, 3 passages without a source (the words before the
    # quotation, the sentence no source supports, and the one whose citation was removed)
    assert check_counts(shown) == CheckCounts(3, 4, 2, 3, 3)
    # the saved copy keeps the verifier's own segments: only what is shown changes
    kept = final_of(site.parts.archive.get("beside01").events)["answer"]
    assert kept["segments"] == saved["segments"]
    # what the renderer's tests read is exactly what the server sends
    fixture = {"id": "beside01", "sources": sources, "answer": shown, "counts": asdict(check_counts(shown))}
    if os.environ.get("COUNCILS_WRITE_FIXTURES"):
        SHOWN.parent.mkdir(parents=True, exist_ok=True)
        SHOWN.write_text(json.dumps(fixture, ensure_ascii=False, indent=1) + "\n")
    assert json.loads(SHOWN.read_text()) == fixture


def test_new_cached_and_saved_briefings_are_all_shown_through_the_display_rule(settings, monkeypatch):  # noqa: F811
    """A new briefing's final event, the same question again from the cache, and the saved briefing at its address
    each show the quotation as its source's; the copies kept are the verifier's."""
    import councils.rag.pipeline as pipeline

    c, _, site, _ = site_with(settings)
    answer = the_answer(1, 2)
    monkeypatch.setattr(pipeline, "check_briefing", lambda *a, **k: copy.deepcopy(answer))
    first = final_of(events(c.post("/api/ask", json=QUESTION)))
    again = final_of(events(c.post("/api/ask", json=QUESTION)))
    bid = first["briefing_id"]
    saved = final_of(c.get(f"/api/briefings/{bid}").json()["events"])
    assert again.get("cached") and again["briefing_id"] == bid
    for final in (first, again, saved):
        segs = final["answer"]["segments"]
        assert [s["status"] for s in segs[:4]] == ["unsupported", "cited", "cited", "connective"], segs
        assert segs[1]["text"] == BESIDE and segs[1]["beside"] is True and segs[1]["sources"] == [1]
        assert quotes_with_no_source(final["answer"]) == []
        assert check_counts(final["answer"]) == CheckCounts(3, 4, 2, 3, 3)
    kept = final_of(site.parts.archive.get(bid).events)["answer"]["segments"]
    assert kept == answer["segments"]


def test_the_hooks_show_cached_answers_and_new_ones_through_the_display_rule():
    hooks = CouncilsHooks(None)
    final = {"type": "final", "answer": the_answer(1, 2)}
    for answer in (final_of(hooks.on_cached(None, [final]))["answer"], hooks.for_this_reader(None, final)["answer"]):
        assert any(s["text"] == BESIDE and s.get("beside") for s in answer["segments"])
    assert final["answer"]["segments"][0]["text"].endswith(BESIDE)  # the event given is not changed


SHELL = """<!doctype html>
<html lang="en-GB">
  <head>
    <title>Where Councils Stand</title>
    <meta property="og:image" content="https://wherecouncilsstand.com/family/card.png">
    <meta property="og:image:alt" content="Where Councils Stand. A Where They Stand project.">
  </head>
  <body><main id="main"><div id="app"></div></main></body>
</html>"""


def test_a_saved_briefing_has_its_own_share_card(settings, tmp_path):  # noqa: F811
    """Drawn once by wts-core's briefing_card and kept on disk; the link preview points at it, with the site's
    neutral title and the strip's counts in words, never the reader's question (decision 33)."""
    from PIL import Image

    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text(SHELL)
    settings.raw.setdefault("paths", {})["web_dist"] = str(dist)
    c, _, site, _ = site_with(settings)
    saved_example(c, site)
    page = c.get("/b/beside01").text
    written = long_date(site.parts.archive.get("beside01").created_at[:10])
    assert '<meta property="og:image" content="https://wherecouncilsstand.com/b/beside01/card.png">' in page
    alt = re.search(r'<meta property="og:image:alt" content="([^"]*)">', page)[1]
    assert alt == (f"Briefing from council minutes, {written}: a briefing written by AI, checked against the council "
                   "minutes. 3 of 4 citations matched to the record, 2 of 3 quotations found word for word, 3 "
                   "sentences without a source. Where Councils Stand.")
    assert "bin collections" not in alt and QUESTION["question"] not in page
    card = c.get("/b/beside01/card.png")
    assert card.status_code == 200 and card.headers["content-type"] == "image/png"
    kept = list((settings.data_dir / "cards").glob("beside01.*.png"))
    assert len(kept) == 1 and kept[0].read_bytes() == card.content
    with Image.open(kept[0]) as image:
        assert image.size == (1200, 630)
    mtime = kept[0].stat().st_mtime_ns
    assert c.get("/b/beside01/card.png").content == card.content and kept[0].stat().st_mtime_ns == mtime  # drawn once
    # nothing for a briefing that isn't there, wrote nothing, or was withdrawn; their pages keep the family's card
    assert c.get("/b/nosuchone/card.png").status_code == 404
    site.parts.archive.save("Bins?", {}, [{"type": "final", "answer": None, "note": "Sources only."}], id="only001")
    assert c.get("/b/only001/card.png").status_code == 404
    assert "/family/card.png" in c.get("/b/only001").text
    assert site.parts.archive.withdraw("beside01", "A test.")
    assert c.get("/b/beside01/card.png").status_code == 404
    # the home page keeps the family's card
    assert '<meta property="og:image" content="https://wherecouncilsstand.com/family/card.png">' in c.get("/").text


def test_a_hidden_briefing_has_no_card(settings, tmp_path):  # noqa: F811
    c, _, site, cfg = site_with(settings)
    saved_example(c, site)
    site.replies.hide("/b/beside01", "A made-up note, for testing.")
    assert TestClient(create_app(cfg, state=site.db)).get("/b/beside01/card.png").status_code == 404


def flat(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html)).strip()


EXAMPLE = ROOT / "tests" / "fixtures" / "topics" / "climate-and-net-zero-Mh2cOviyLWk.json"


def plain(text: str) -> str:
    """Text with the site's curly quotation marks and apostrophes as straight ones, and its spaces as one."""
    return re.sub(r"\s+", " ", text.replace("“", '"').replace("”", '"').replace("’", "'")).strip()


def test_the_home_page_shows_the_checking_without_a_script():
    """The proof (family/BRIEFINGS.md, "The home page"; kit 2.8.0, decision 57): a sentence with a record quotation
    and its chip, beside the passage it came from with the same words highlighted, then the kit's one line and "How
    it's checked", linking to the methodology, in the page's HTML, with no numbered steps. The example is real (decision 56): a sentence of the topic briefing on climate and net zero prepared 29
    November 2026, word for word as the briefing has it, its chip as the briefing shows it, and the passage it
    quotes, word for word in the site's copy of the minutes and in Wokingham Borough Council's own (a fixed copy of
    both, tests/fixtures/topics/); the page says where it is from, and the "page of minutes the site keeps for its
    tests" is gone."""
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    proof = page[page.index('<section class="wts-proof'):]
    proof = proof[:proof.index("</section>")]
    assert "wts-proof__steps" not in proof and "<ol" not in proof
    assert re.search(r'<p class="wts-proof__line">Every quotation is checked word for word against the record before '
                     r'you see it\.\s+<a href="/methodology#ai-briefings">How it’s checked</a></p>', proof)
    example = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    segments, (source,) = example["answer"]["segments"], example["sources"]
    assert example["id"] == "Mh2cOviyLWk" and example["at"].startswith("2026-11-29")
    assert example["topic"]["title"] == "Climate and net zero"
    minutes, councils_own = plain(source["text"]), plain(example["council_minutes"]["text"])
    # the sentence: the briefing's own words, the quotation found word for word in its source 10
    said = flat(re.search(r'<p class="wts-proof__said">(.*?)</p>', proof, re.S)[1])
    quote = re.search(r'<span class="wts-quote wts-quote--checked">(“[^<]+”)<', proof)[1]
    sentence = said[:said.index("”") + 1]
    whole = "".join(s["text"] for s in segments)
    assert plain(sentence) in plain(whole)
    quoted = next(s for s in segments if plain(quote) in plain(s["text"]))
    assert quoted["status"] == "cited" and quoted["sources"] == [10] and not quoted["misquotes"]
    words = plain(quote).strip('"')
    assert words in minutes and words in councils_own
    assert "✓ word for word" in said and "found word for word in the minutes of source 10" in said
    # the chip as the briefing shows it: the council, the meeting as a chip names it, and the date in full
    assert (source["council_name"], source["kind"], source["date"]) == \
        ("Wokingham Borough Council", "council", "2026-09-17")
    assert said.endswith("Source 10Wokingham Borough Council, full council, 17 September 2026")
    # the slip: the same words highlighted, in a passage of the minutes as they are, with the people it names, the
    # item, and the link to the council's own minutes
    marked = re.findall(r"<mark[^>]*>([^<]+)</mark>", proof)
    assert [plain(m) for m in marked] == [words]
    passage = flat(re.search(r'<p class="wts-passage"[^>]*>(.*?)</p>', proof, re.S)[1])
    for part in passage.strip("… ").split(" … "):
        assert plain(part) in minutes and plain(part) in councils_own, part
    slip = flat(re.search(r'<div class="wts-slip">(.*?)<p class="wts-passage"', proof, re.S)[1])
    assert slip.startswith(f"{source['council_name']}{source['committee']}, 17 September 2026")
    assert "; ".join(source["named"]) in slip
    assert f"Item 40: {source['item_title']}" in slip and source["item_number"] == "40."
    assert f'href="{source["url"]}"' in proof and source["url"] == "https://wokingham.moderngov.co.uk/mgAi.aspx?ID=51894"
    # where it is from
    assert ('<p class="wts-proof__from">From the <a href="/b/Mh2cOviyLWk">topic briefing on climate and net zero</a>,'
            in proof) and "prepared 29 November 2026" in flat(proof)
    assert re.findall(r'<p class="wts-proof__label">([^<]+)</p>', proof) == [
        "In a briefing written by AI", "In the minutes it cites"]
    assert "keeps for its tests" not in page and "Glasgow" not in page
    assert 'href="/methodology#ai-briefings"' in proof
    assert "<script" not in proof and 'class="wts-proof wts-panel wts-cloth--councils' in proof
    # the kit's briefing parts are in kit.css, which the kit's head (in every page's head) links
    assert "/family/briefing.css" not in page and "<!--#include head-->" in page
    assert '<link rel="stylesheet" href="/family/kit.css">' in (ROOT / "web" / "public" / "family" / "head.html").read_text()
    # outside the app's root, so the server's text for readers without scripts leaves it in place
    assert page.index('<div id="app"></div>') < page.index('<section class="wts-proof')
    assert "wts-proof" in with_text(page, "<h1>Council decisions, from the minutes</h1>")
    # set apart by the kit's spine, not a grey panel (kit 2.8.0)
    assert '<section class="wts-proof wts-panel wts-cloth--councils proof"' in page


def test_the_checking_panel_sits_straight_under_the_question_box_with_the_line_on_ai_briefings_in_it():
    """Decision 43, as Where MPs Stand has it: the app's two places in the page have the panel between them, the
    question box above it and what the record holds and the questions to try after it. The panel is headed as the
    strip on a briefing is, has the family's line on AI briefings under its heading (said once on the page), the
    pair, the kit's line with its link to the methodology (decision 57) and, last, the fold-out of decision 23, all in
    the page's own HTML."""
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    panel = page[page.index('<section class="wts-proof'):]
    panel = panel[:panel.index("</section>")]
    order = [page.index(part) for part in ('<div id="app"></div>', '<section class="wts-proof',
                                           '<div id="app-rest"></div>', '<div id="topics"></div>')]
    assert order == sorted(order)
    assert '<h2 id="proof-head">Checked against the council minutes</h2>' in panel
    line = "Briefings are written by AI from the official record only, and every citation is checked."
    assert f'<p class="proof__line">{line}</p>' in panel and page.count(line) == 1
    assert panel.index('class="proof__line"') < panel.index("wts-proof__pair") < panel.index("wts-proof__line")
    foot = panel[panel.index("wts-proof__line"):]
    assert foot.index('href="/methodology#ai-briefings"') < foot.index("<details")
    assert re.search(r"<details[^>]*>\s*<summary>How the briefings are checked</summary>", foot)
    assert len(re.findall(r"<li>", foot)) == 5 and "Councils’ minutes are read in every day." in foot
    # the app no longer says either: they are the page's own
    assert not (ROOT / "web" / "src" / "components" / "Why.tsx").exists()
    assert line not in (ROOT / "web" / "src" / "ask.tsx").read_text(encoding="utf-8")


def test_the_question_box_offers_three_choices_sources_only_among_them_and_the_wait_speaks_once():
    """One box and one button, and under them a choice of three, as Where MPs Stand has it (decision 43): an
    executive summary, a detailed briefing, or the sources alone with no AI, still an equal choice (the review plan,
    B4). Each sends what the controls it replaced sent (web/src/__tests__/askbox.test.tsx asks with each). And one
    status region, in which the wait says each stage once (family/BRIEFINGS.md, "The wait"): "Type a question
    first." is said there too."""
    app = (ROOT / "web" / "src" / "ask.tsx").read_text(encoding="utf-8")
    choices = re.findall(r'\["(\w+)", "([^"]+)", "(\([^"]+\))"\]', app)
    assert choices == [("summary", "Executive summary", "(AI)"), ("detailed", "Detailed briefing", "(AI, longer)"),
                       ("sources", "Sources only", "(no AI)")]
    sends = dict(re.findall(r'^  (\w+): (\{ mode: "\w+", sources_only: \w+ \}),$', app, re.M))
    assert sends == {"summary": '{ mode: "summary", sources_only: false }',
                     "detailed": '{ mode: "comprehensive", sources_only: false }',
                     "sources": '{ mode: "summary", sources_only: true }'}
    # the family's question box since kit 2.5.0 (briefing.css's wts-ask; decision 46), with the same markup inside
    assert '<form className="wts-ask" onSubmit={submit} role="search" aria-label="Ask a question">' in app
    assert 'className="wts-field wts-ask__box"' in app and '<button className="wts-button wts-ask__go"' in app
    assert '<fieldset className="wts-ask__kind">' in app and '<legend className="wts-visually-hidden">What to show</legend>' in app
    assert 'type="radio" name="kind"' in app and 'type="checkbox"' not in app and app.count('type="submit"') == 1
    assert 'placeholder="Ask a question about what councils have discussed or decided"' in app
    assert '{kind === "sources" ? "Find" : "Ask"}' in app
    assert app.count('role="status"') == 1 and "aria-live" not in app.replace('role="status" aria-live="polite"', "")
    assert 'const TYPE_FIRST = "Type a question first.";' in app and "setSaid(TYPE_FIRST)" in app


def test_a_judgemental_word_in_the_ais_own_voice_is_flagged_where_it_stands():
    """Kit 2.5.0 (family/BRIEFINGS.md, "flagged words"; decision 46): a loaded word the checks marked is shown in place,
    never changed, as the family's wts-loaded, and said in words to a screen reader; a quotation's words are the
    record's and are never flagged. The app does the same (web/src/__tests__/briefing.test.tsx)."""
    from councils.api import checked

    text = "The council called it a **fiasco** after “a shambles of a scheme” was debated."
    s = {**seg(text, "cited", [1]), "loaded": [{"start": text.index("fiasco"), "end": text.index("fiasco") + 6,
                                                "word": "fiasco"}]}
    html = checked.briefing_text([s], [{"n": 1, "council_name": "Barnsley", "kind": "council"}])
    assert ('a <span class="wts-loaded"><strong>fiasco</strong><span class="wts-vh"> (flagged as a judgemental word)'
            '</span></span> after') in html
    assert html.count("wts-loaded") == 1 and "shambles" in html
    styles = (ROOT / "web" / "public" / "family" / "briefing.css").read_text(encoding="utf-8")
    assert ".wts-loaded {" in styles


def test_a_quotation_not_found_is_shown_in_in_brief_as_the_briefings_own_words():
    """The research plan of 8 December 2026, answer 10: in "In brief", words given as a quotation that the verifier
    did not find are shown without quotation marks, as the briefing's own words, still marked; elsewhere as before.
    The page's script does the same (web/src/components/Briefing.tsx)."""
    from councils.api import checked

    text = ('**In brief**\n\n- The cabinet was told "this budget is fair" by the leader.\n\n'
            '**Councils under Labour control**\n\nThe leader said "we will close every toilet" in June.')
    misquotes = [{"start": (a := text.index(q)), "end": text.index('"', a + 1) + 1, "text": "q"}
                 for q in ('"this', '"we')]
    html = checked.briefing_text([{"text": text, "sources": [2], "status": "cited", "misquotes": misquotes}], [])
    brief, later = re.findall(r'<span class="wts-quote wts-quote--missing"[^>]*>(.*?)<span class="wts-quote__tick"', html)
    assert brief == "this budget is fair"
    assert later == "&quot;we will close every toilet&quot;"
    assert "(the briefing&#x27;s own words: not found word for word in the minutes cited for them, source 2)" in html
    assert "(quotation not found word for word in the minutes cited for it, source 2)" in html
