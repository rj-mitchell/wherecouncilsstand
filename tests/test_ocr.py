"""Scanned minutes, read by OCR (docs/DECISIONS.md, 40).

Nothing here needs the Tesseract program or the network: the reading itself is stood in for, except in the last
test, which is skipped where Tesseract isn't installed.
"""

import io
import json
import logging
import re
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from councils import extract, ingest, store
from councils.api import checked, plaintext
from councils.api.data import Data
from councils.config import load_settings
from councils.parse import votes
from councils.parse.votes import Member
from councils.rag.sources import build_sources
from councils.sources import cmis, documents

FIXTURES = Path(__file__).parent / "fixtures"
BARNSLEY = "E08000038"
DAY = date(2019, 3, 6)
MEMBERS = ["Ann Archer", "Bob Baker", "Cat Carter", "Dan Dyer", "Eve Ellis", "Fay Fox"]
RECORDED = ("A recorded vote was taken on the motion. For the motion (3): Councillors Archer, Baker and Carter. "
            "Against the motion (2): Councillors Dyer and Ellis. Abstentions (1): Councillor Fox. The motion was "
            "carried. ")
MINUTES = "MINUTES of the meeting of the Council held on 6 March 2019.\n" + RECORDED + "The meeting closed. " * 10


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(documents, "_said", set())
    monkeypatch.setattr(documents, "_usable", {})
    monkeypatch.setattr(documents, "_run", {"pages": 0})
    return load_settings()


def scanned_pdf(pages: int = 1, words: str = "") -> bytes:
    """A PDF that is only pictures of its pages, as a scanner makes: no text in it."""
    from PIL import Image, ImageDraw, ImageFont

    sheets = []
    for _ in range(pages):
        sheet = Image.new("L", (1240, 600), 255)
        if words:
            ImageDraw.Draw(sheet).text((60, 60), words, fill=0, font=ImageFont.load_default(size=44))
        sheets.append(sheet)
    out = io.BytesIO()
    sheets[0].save(out, "PDF", resolution=150, save_all=True, append_images=sheets[1:])
    return out.getvalue()


class Reader:
    """Stands in for the OCR itself, and counts what it is asked to read."""

    def __init__(self, text: str | None = MINUTES):
        self.text, self.asked = text, []

    def __call__(self, data: bytes, max_pages: int, languages: str) -> str | None:
        self.asked.append((len(data), max_pages, languages))
        return self.text


# Reading a document

def test_a_document_with_text_of_its_own_is_never_sent_to_ocr(settings, monkeypatch):
    reader = Reader()
    monkeypatch.setattr(documents, "ocr_pages", reader)
    data = (FIXTURES / "coins" / "glasgow_minutes_19226.pdf").read_bytes()
    text, source = documents.minutes_text(settings, data)
    assert source == "document" and len(text) > 5000 and text == documents.pdf_text(data)
    assert reader.asked == [] and not (settings.raw_dir / "ocr").exists()


def test_a_scanned_document_is_read_by_ocr_once_then_from_the_cache(settings, monkeypatch):
    reader = Reader()
    monkeypatch.setattr(documents, "ocr_pages", reader)
    data = scanned_pdf()
    assert len(documents.pdf_text(data).strip()) < documents.MIN_TEXT      # no text of its own
    assert documents.minutes_text(settings, data) == (MINUTES, "scan")
    assert reader.asked == [(len(data), 80, "eng")]                         # the limit and language of the settings
    # kept beside the cached documents, under the hash of the document's content
    [kept] = (settings.raw_dir / "ocr").rglob("*.txt.gz")
    assert kept == documents.ocr_cache(settings, data, "eng") and kept.parent.name == kept.name[:2]
    # asked for again (by another meeting, or the next night's update): from the cache, not read again
    reader.text = "something else"
    assert documents.minutes_text(settings, data) == (MINUTES, "scan") and len(reader.asked) == 1
    # another document is another reading
    reader.text = MINUTES
    assert documents.minutes_text(settings, scanned_pdf(2))[1] == "scan" and len(reader.asked) == 2


def test_a_scan_that_gives_too_little_text_is_not_minutes(settings, monkeypatch):
    monkeypatch.setattr(documents, "ocr_pages", Reader("Page intentionally blank"))
    assert documents.minutes_text(settings, scanned_pdf()) == ("", "")


def test_ocr_can_be_switched_off_and_its_limit_set(tmp_path, monkeypatch):
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    reader = Reader()
    monkeypatch.setattr(documents, "ocr_pages", reader)
    off = load_settings(**{"documents.ocr": False})
    assert documents.minutes_text(off, scanned_pdf()) == ("", "") and reader.asked == []
    capped = load_settings(**{"documents.ocr_max_pages": 12, "documents.ocr_languages": "eng+cym"})
    assert documents.minutes_text(capped, scanned_pdf())[1] == "scan" and reader.asked[0][1:] == (12, "eng+cym")


def test_without_tesseract_a_scan_gives_no_text_and_no_error(settings, monkeypatch, caplog):
    import pytesseract

    monkeypatch.setattr(pytesseract.pytesseract, "tesseract_cmd", "/nowhere/tesseract")
    data = scanned_pdf()
    with caplog.at_level(logging.WARNING, logger="councils.sources.documents"):
        assert documents.ocr_pages(data, 80, "eng") is None
        assert documents.minutes_text(settings, data) == ("", "")
        assert documents.minutes_text(settings, scanned_pdf(2)) == ("", "")
    # said once, however many documents; and nothing kept, so the document is read once Tesseract is there
    [said] = [r.getMessage() for r in caplog.records]
    assert said.startswith("OCR is not available") and said.endswith("scanned documents are not read")
    assert not list(settings.raw_dir.rglob("*.gz"))
    reader = Reader()
    monkeypatch.setattr(documents, "ocr_pages", reader)
    assert documents.minutes_text(settings, data) == (MINUTES, "scan")


def test_without_the_libraries_a_scan_gives_no_text_and_no_error(settings, monkeypatch):
    monkeypatch.setitem(sys.modules, "pytesseract", None)       # as if it were not installed
    assert documents.ocr_pages(scanned_pdf(), 80, "eng") is None
    assert documents.minutes_text(settings, scanned_pdf()) == ("", "")


def test_each_page_is_drawn_and_read_and_a_long_document_is_not(settings, monkeypatch):
    """The reading itself, with Tesseract stood in for: pdfium draws each page at about 300 dots to the inch."""
    import pytesseract

    seen = []

    def read(image, lang, timeout):
        seen.append((image.size, image.mode, lang))
        return f"page {len(seen)}\n\x0c"

    monkeypatch.setattr(documents, "_languages", lambda module, wanted: "eng")
    monkeypatch.setattr(pytesseract, "image_to_string", read)
    data = scanned_pdf(3)
    assert documents.ocr_pages(data, 2, "eng") is None and seen == []          # over the limit: not read at all
    assert documents.ocr_pages(data, 3, "eng") == "page 1\n\npage 2\n\npage 3"
    # each page in grey, at twice its 150 dots to the inch (give or take a dot of rounding)
    assert {m for _, m, _ in seen} == {"L"} and all(abs(w - 2480) <= 2 and abs(h - 1200) <= 2 for (w, h), _, _ in seen)
    assert documents.ocr_pages(b"not a document", 3, "eng") == ""             # can't be opened: settled, not retried

    def fails(image, lang, timeout):
        raise RuntimeError("Tesseract process timeout")

    monkeypatch.setattr(pytesseract, "image_to_string", fails)
    assert documents.ocr_pages(data, 3, "eng") is None                         # a page out of time: nothing, no error


def test_a_run_reads_only_so_many_pages_and_leaves_the_rest_for_the_next(tmp_path, monkeypatch, caplog):
    import pytesseract

    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(documents, "_run", {"pages": 0})
    monkeypatch.setattr(documents, "_said", set())
    monkeypatch.setattr(documents, "_languages", lambda module, wanted: "eng")
    monkeypatch.setattr(pytesseract, "image_to_string", lambda image, lang, timeout: MINUTES)
    settings = load_settings(**{"documents.ocr_max_pages_a_run": 3})
    two, three, one = scanned_pdf(2), scanned_pdf(3), scanned_pdf(1)
    with caplog.at_level(logging.WARNING, logger="councils.sources.documents"):
        assert documents.minutes_text(settings, two)[1] == "scan"       # two of the run's three pages
        assert documents.minutes_text(settings, three) == ("", "")      # more than the one page left: next run
        assert documents.minutes_text(settings, one)[1] == "scan"       # the third
        assert documents.minutes_text(settings, three) == ("", "")
        assert documents.minutes_text(settings, three) == ("", "")
    assert len(caplog.records) == 1 and "left for the next run" in caplog.records[0].getMessage()
    assert documents.minutes_text(settings, two)[1] == "scan"           # what was read is still served
    monkeypatch.setattr(documents, "_run", {"pages": 0})                # the next run
    assert documents.minutes_text(settings, three)[1] == "scan"


def test_only_the_languages_tesseract_has_are_asked_for(settings, monkeypatch):
    import pytesseract

    monkeypatch.setattr(pytesseract, "get_languages", lambda config="": ["eng", "osd"])
    assert documents._languages(pytesseract, "eng+cym") == "eng"
    assert documents._languages(pytesseract, "cym") == ""


# The mark on what is stored

def meeting(mid: int, d: date, **more) -> dict:
    return {"meeting_id": f"{BARNSLEY}:{mid}", "gss": BARNSLEY, "council": "Barnsley", "committee_id": 1,
            "committee_title": "Full Council", "kind": "council", "date": d, "year": d.year, "status": "",
            "location": "", "webcast": False, "minutes_published": False, "items": 1, "items_with_minutes": 0,
            "earlier_minutes": "", "minutes_document": "", "attendees": len(MEMBERS),
            "url": f"https://example.org/meetings/{mid}", **more}


def item(mid: int, iid: int, d: date, title: str, text: str = "", source: str = "") -> dict:
    return {"item_id": f"{BARNSLEY}:{mid}:{iid}", "meeting_id": f"{BARNSLEY}:{mid}", "gss": BARNSLEY, "date": d,
            "year": d.year, "position": iid, "number": f"{iid}.", "title": title, "agenda_text": "",
            "minutes_text": text, "minutes_source": source, "vote_tables": "", "is_decision": False,
            "is_restricted": False, "is_call_in": False, "declaration_count": 0, "documents": 0,
            "url": f"https://example.org/items/{iid}"}


def attendance(mid: int, d: date) -> list[dict]:
    return [{"meeting_id": f"{BARNSLEY}:{mid}", "gss": BARNSLEY, "date": d, "year": d.year, "member_id": str(n),
             "member_type": "U", "name": f"Councillor {name}", "role": "Committee Member",
             "attendance": "Present, as expected", "party_label": "LAB", "party": "LAB", "ward": ""}
            for n, name in enumerate(MEMBERS, 1)]


class Site:
    """A council's site, serving one minutes document."""

    def __init__(self, data: bytes):
        self.data = data

    def document(self, url: str) -> bytes:
        return self.data


def test_the_scan_mark_reaches_the_stored_item(settings, monkeypatch):
    monkeypatch.setattr(documents, "ocr_pages", Reader())
    later = DAY + timedelta(days=28)
    approving = json.dumps([{"title": "Minutes 6 March 2019", "url": "https://example.org/doc?ID=7"}])
    meetings = [meeting(1, DAY), meeting(2, later, earlier_minutes=approving)]
    items = [item(1, 10, DAY, "Minutes of the meeting"), item(1, 11, DAY, "A recorded vote")]
    res = ingest.Result(BARNSLEY)
    items = ingest._minutes_from_documents(settings, Site(scanned_pdf()), meetings, items, res)
    assert res.documents_read == 1 and meetings[0]["minutes_document"].endswith("ID=7")
    store.parquet.write(settings.parquet_dir, "items", BARNSLEY, items)
    stored = store.parquet.read(settings.parquet_dir, "items", BARNSLEY)
    assert [(i["title"], i["minutes_source"]) for i in stored] == [("Minutes of the meeting", "scan"),
                                                                   ("A recorded vote", "scan")]
    assert "Councillors Dyer and Ellis" in stored[1]["minutes_text"]
    assert store.parquet.scanned_items(settings.parquet_dir, BARNSLEY) == {i["item_id"] for i in stored}
    # the same document with text of its own is marked as a document, as before
    monkeypatch.setattr(documents, "pdf_text", lambda data: MINUTES)
    again = ingest._minutes_from_documents(settings, Site(b"%PDF with text"), [meeting(1, DAY), meetings[1]],
                                           [item(1, 10, DAY, "Something not in it")], ingest.Result(BARNSLEY))
    assert [(i["title"], i["minutes_source"]) for i in again if i["minutes_text"]] == [("Minutes", "document")]


def test_a_cmis_scan_is_marked_and_makes_no_members():
    """CMIS takes the attendance from the minutes' "Present:" list where the site records none. Never from a scan:
    a name read by OCR must not make the member that a vote's names are then matched to."""
    text = "Present: Councillors Atkinson, Ball and Dixon, D\n\n1. Minutes\n" + "The minutes were agreed. " * 20
    blank = {"meeting_id": "X:1", "gss": "X", "date": DAY, "year": 2019, "items_with_minutes": 0, "attendees": 0}
    listed: list[dict] = []
    [whole] = cmis.apply_minutes(dict(blank), [], listed, text, "https://x/doc", documents.SCAN)
    assert whole["minutes_source"] == "scan" and listed == []
    [whole] = cmis.apply_minutes(dict(blank), [], listed, text, "https://x/doc")
    assert whole["minutes_source"] == "document" and len(listed) == 3


def test_coins_marks_minutes_read_from_a_scan(tmp_path, monkeypatch):
    """Glasgow's meeting of test_coins.py, its minutes pack served as if it were a scan."""
    from functools import partial

    import httpx
    import test_coins

    from councils.registry import councils
    from councils.sources import coins

    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(coins.robots, "allowed", lambda url, ua: True)
    monkeypatch.setattr(coins.httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(test_coins._site)))
    read = documents.pdf_text((FIXTURES / "coins" / "glasgow_minutes_19226.pdf").read_bytes())
    monkeypatch.setattr(documents, "pdf_text", lambda data: "")
    reader = Reader(read)
    monkeypatch.setattr(documents, "ocr_pages", reader)
    res, _, items, attended = coins.fetch(load_settings(**{"modgov.min_interval_seconds": 0, "modgov.retries": 1}),
                                          councils()[test_coins.GLASGOW], date(2024, 1, 1), date(2024, 1, 31))
    assert res.error == "" and res.documents_read == 1 and len(reader.asked) == 1
    assert {i["minutes_source"] for i in items if i["minutes_text"]} == {"scan"}
    assert sum(len(i["minutes_text"]) for i in items) > 5000
    assert attended and all(a["member_id"].isdigit() for a in attended)     # only councillors the site lists


def test_a_document_sites_scan_is_marked_and_a_name_only_it_gives_is_no_member(settings, monkeypatch):
    """Hull and East Yorkshire's board of test_docsite.py, its minutes served as a scan. The attendance comes from
    the minutes, so the names are kept (decision 20 needs them), but a councillor found in no member council's
    record is marked, and no vote is matched to them. The mayor is known from the registry."""
    from councils.registry import councils
    from councils.sources import docsite

    hey = "E47000016"
    monkeypatch.setattr(documents, "ocr_pages", Reader(
        (FIXTURES / "docsite" / "hey_executive_board_2025-09-26_minutes.txt").read_text()))

    class Website:
        store = settings.parquet_dir

        def __init__(self):
            self.settings = settings

        def document(self, url: str) -> bytes:
            return scanned_pdf()

    held = docsite.Meeting(date(2025, 9, 26), "https://example.org/board", [docsite.Document(
        "Minutes 26 September 2025", "https://example.org/board-minutes-26-september-2025.pdf")])
    board = docsite.Committee(hey, 1, "Executive Board", "listing", ("https://example.org/board",))
    res = ingest.Result(hey)
    row, [whole], attended = docsite._meeting(Website(), councils()[hey], board, "board", held, [], res)
    assert whole["minutes_source"] == "scan" and row["minutes_published"] and res.documents_read == 1
    kinds = {a["name"]: a["member_type"] for a in attended}
    assert kinds["Mayor Luke Campbell"] == "" and kinds["Councillor Handley"] == "scan"
    pooled, _ = extract._pool([{**a, "date": held.date} for a in attended])
    assert [m.name for m in pooled[row["meeting_id"]]] == ["Mayor Luke Campbell"]


# The stricter rule for named votes

TOWN = [Member(str(n), f"Councillor {name}", "") for n, name in enumerate(MEMBERS, 1)]
SIDES = {"for": ["1", "2", "3"], "against": ["4", "5"], "abstain": ["6"]}


def by_side(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.member_id)
    return out


def test_strict_reading_keeps_a_vote_whose_counts_agree_and_leaves_out_one_whose_counts_differ():
    assert by_side(votes.parse(RECORDED, TOWN, strict=True)) == SIDES
    without_counts = RECORDED.replace(" (3)", "").replace(" (2)", "").replace(" (1)", "")
    assert by_side(votes.parse(without_counts, TOWN, strict=True)) == SIDES
    # each of these is read as it stands by the ordinary reading, and left out by the strict one
    for text in (
        # a count given after the lists, one more than the names read
        "A recorded vote was taken. For: Archer, Baker, Carter. Against: Dyer, Ellis. Those voting FOR - 4.",
        # a count before names in brackets
        "For the proposal 3 votes (namely, Councillors Archer, Baker and Carter) Against the proposal 3 votes "
        "(namely, Councillors Dyer and Ellis)",
        # counts first, then one list of one name more
        "For - 3 Against - 0 Abstentions - 0 Archer, Baker, Carter, Dyer",
    ):
        assert votes.parse(text, TOWN) != [] and votes.parse(text, TOWN, strict=True) == [], text


def test_strict_reading_leaves_out_a_vote_with_a_misread_heading():
    """A letter misread in "Against" must not leave its names under "For", or lose them without a word."""
    lost = RECORDED.replace("Against the motion", "Agamst the motion")
    assert by_side(votes.parse(lost, TOWN)) == {"for": ["1", "2", "3"], "abstain": ["6"]}     # a side lost, unsaid
    assert votes.parse(lost, TOWN, strict=True) == []
    run_on = ("A recorded vote was taken. For the motion: Councillors Archer, Baker, Carter, agamst the motion, "
              "Dyer, Ellis. Abstentions: Councillor Fox.")
    assert by_side(votes.parse(run_on, TOWN)) == {"for": ["1", "2", "3"], "abstain": ["6"]}   # the same, in one list
    assert votes.parse(run_on, TOWN, strict=True) == []


def test_a_name_is_a_members_only_if_the_whole_of_it_is():
    dyer = Member("4", "Councillor Dan Dyer", "")
    for written in ("Dyer", "D Dyer", "D. J. Dyer", "Dan Dyer", "Daniel Dyer", "Dyer D", "Cllr Dyer MBE",
                    "The Mayor (Councillor Dyer)", "Bailie Dyer"):
        assert votes.written_as(written, dyer), written
    for written in ("Agalnst Dyer", "Carter Dyer", "Bob Dyer", "Dyer Abstentions"):
        assert not votes.written_as(written, dyer), written
    assert votes.written_as("Rob Lowe-Flello", Member("9", "Councillor Robert Lowe-Flello", ""))
    assert votes.written_as("The Mayor", Member("9", "Councillor Jo Hill", "Mayor"))


def stored_votes(settings, texts: dict[int, tuple[str, str]]) -> dict[int, dict[str, list[str]]]:
    """Store one meeting with an item for each text, run the extract step, and give each item's vote as stored:
    {item: {side: [member ids, "" for a name that matched no one]}}."""
    root = settings.parquet_dir
    store.parquet.write(root, "meetings", BARNSLEY, [meeting(1, DAY, items_with_minutes=len(texts))])
    store.parquet.write(root, "attendance", BARNSLEY, attendance(1, DAY))
    store.parquet.write(root, "items", BARNSLEY, [item(1, iid, DAY, f"Motion {iid}", text, source)
                                                   for iid, (text, source) in texts.items()])
    extract.run(settings, BARNSLEY)
    out: dict[int, dict[str, list[str]]] = {}
    for v in store.parquet.read(root, "votes", BARNSLEY):
        out.setdefault(int(v["item_id"].rsplit(":", 1)[1]), {}).setdefault(v["vote"], []).append(v["member_id"])
    return out


def test_a_vote_from_a_scan_is_kept_only_where_every_name_matches_and_the_counts_agree(settings):
    one_unmatched = RECORDED.replace("Dyer", "Dver")                        # a letter misread in one name
    one_lost = RECORDED.replace("Councillors Dyer and Ellis", "Councillor Ellis")   # two printed, one read
    joined = "A recorded vote was taken. For: Archer, Baker, Carter Agalnst: Dyer, Ellis Abstentions: Fox."
    found = stored_votes(settings, {
        1: (RECORDED, "scan"), 2: (one_unmatched, "scan"), 3: (one_lost, "scan"), 4: (joined, "scan"),
        11: (RECORDED, "document"), 12: (one_unmatched, "document"), 14: (joined, "html")})
    # from a scan: kept whole, or not at all
    assert found[1] == SIDES
    assert 2 not in found and 3 not in found and 4 not in found
    # the same text from a document with text of its own, or the web service, is read as it always was: the unmatched
    # name is shown as written. "Carter Agalnst: Dyer" is no longer split into Councillor Carter and "Agalnst Dyer"
    # taken for Councillor Dyer: a first name that isn't one of a member's never matches by the surname alone (the
    # research plan of 8 December 2026, K3), so it is shown as written, matched to no one
    assert found[11] == SIDES
    assert found[12] == {**SIDES, "against": ["", "5"]}
    assert found[14]["for"] == ["1", "2", "", "5"]


def test_a_vote_whose_names_dont_add_up_is_stored_as_refused_and_never_shown(settings):
    """The guard (the research plan of 8 December 2026, K2): a count the minutes print that differs from the names
    read, here in a sentence after the lists, keeps the vote off the site, and the refused table says why."""
    short = RECORDED.replace("The motion was carried.", "The motion was carried by 4 votes to 2.")
    found = stored_votes(settings, {1: (RECORDED, "html"), 2: (short, "html")})
    assert found[1] == SIDES and 2 not in found
    refused = store.parquet.read(settings.parquet_dir, "refused", BARNSLEY)
    assert [(r["item_id"], r["block"]) for r in refused] == [(f"{BARNSLEY}:1:2", 0)]
    assert refused[0]["reason"].startswith("the minutes print “by 4 votes to 2”")


def test_no_vote_is_matched_to_a_name_that_only_a_scan_gives(settings):
    """A strategic authority's attendance comes from its minutes. A name read from a scanned list and found in no
    other record is marked (member_type "scan"), and is no member for a vote's names to match."""
    root = settings.parquet_dir
    rows = attendance(1, DAY)
    rows[3]["member_type"] = "scan"                                         # "Councillor Dan Dyer", from the scan
    store.parquet.write(root, "meetings", BARNSLEY, [meeting(1, DAY, items_with_minutes=1)])
    store.parquet.write(root, "attendance", BARNSLEY, rows)
    store.parquet.write(root, "items", BARNSLEY, [item(1, 1, DAY, "Motion", RECORDED, "scan")])
    assert extract.run(settings, BARNSLEY)["named_votes"] == 0


# The pages say so

def test_the_votes_page_and_a_briefings_sources_say_it_was_read_from_a_scan(settings):
    found = stored_votes(settings, {1: (RECORDED, "scan"), 2: (RECORDED, "document")})
    assert set(found) == {1, 2}
    data = Data(settings)
    scanned, typed = data.vote(f"{BARNSLEY}:1:1:0"), data.vote(f"{BARNSLEY}:1:2:0")
    # the mark is given only where it is true, so every other vote's page is as it was
    assert scanned["scanned"] is True and "scanned" not in typed
    assert [v.get("scanned") for v in data.votes(BARNSLEY)] == [None, True]      # newest item first
    said = "Read from a scanned document."
    assert plaintext.SCANNED_VOTE.startswith(said)
    assert f'<p class="small scanned">{plaintext.SCANNED_VOTE}</p>' in plaintext.vote_text(scanned)
    assert said not in plaintext.vote_text(typed)
    # a passage of the same minutes among a briefing's sources
    passage = {"record_id": f"{BARNSLEY}:1:1", "gss": BARNSLEY, "date": DAY.isoformat(), "council_name": "Barnsley",
               "committee": "Full Council", "kind": "council", "item_title": "Motion 1", "item_number": "1.",
               "heading": "Barnsley — 1. Motion 1", "control": "LAB", "council_type": "metropolitan", "members": [],
               "text": RECORDED, "url": "https://example.org/items/1"}
    first, second = build_sources(settings, [passage, {**passage, "record_id": f"{BARNSLEY}:1:2"}])
    assert first.card()["scanned"] is True and "scanned" not in second.card()
    listed = checked.sources_list([first.card(), second.card()])
    assert listed.count(f'<p class="small scanned">{checked.SCANNED_PASSAGE}</p>') == 1
    assert listed.index(checked.SCANNED_PASSAGE) < listed.index('id="source-2"')


def test_the_app_and_the_server_say_it_in_the_same_words():
    """The site serves crawlers the same content as readers (decision 30): the words are written twice, once for
    the pages the server writes and once for the app, and must be the same."""
    app = (Path(__file__).parents[1] / "web" / "src" / "format.ts").read_text()

    def constant(name: str) -> str:
        written = re.search(rf"export const {name} =(.*?);\n", app, re.S)[1]
        return "".join(re.findall(r'"([^"]*)"', written))

    assert constant("SCANNED_VOTE") == plaintext.SCANNED_VOTE
    assert constant("SCANNED_PASSAGE") == checked.SCANNED_PASSAGE


# The real thing, where Tesseract is installed

def test_tesseract_reads_a_scanned_page(settings):
    if not shutil.which("tesseract"):
        pytest.skip("Tesseract is not installed here")
    import pytesseract

    if "eng" not in pytesseract.get_languages(config=""):
        pytest.skip("Tesseract has no English language data here")
    text = documents.ocr_text(settings, scanned_pdf(words="The motion was carried"))
    assert "motion" in text.lower() and "carried" in text.lower()
    assert documents.ocr_cache(settings, scanned_pdf(words="The motion was carried"), "eng").exists()
