"""`councils gaps`: why stored meetings have no minutes text (docs/OPERATIONS.md, "Why meetings have no minutes").
Made-up stored rows and a made-up cache; nothing is fetched."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace as NS

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from test_pipeline import BARNSLEY, GUILDFORD, meeting
from typer.testing import CliRunner
from wts_core.testing import FixedClock

from councils import cli, gaps, ingest, store
from councils.api.data import Data
from councils.config import load_settings
from councils.registry import councils
from councils.sources import cmis, docsite, documents, modgov

TODAY = date(2026, 11, 29)
NORWICH, TEES_VALLEY = "E07000148", "E47000006"       # on CMIS; read from its own website


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    return replace(load_settings(), data_dir=tmp_path)


def held(gss, mid, d, gap=None, minutes=0, committee=1, **more):
    """A stored meeting: without minutes text unless ``minutes``; ``gap`` is what the load recorded."""
    row = meeting(gss, mid, d) | {"items_with_minutes": minutes, "committee_id": committee, **more}
    return row if gap is None else row | {"minutes_gap": gap}


def write_as_before(settings, gss, rows):
    """A council's meetings as a load before 29 November 2026 wrote them: no ``minutes_gap`` column (nor the count
    of published decisions read, which came the day after)."""
    old = pa.schema([f for f in store.parquet.MEETING_SCHEMA
                     if f.name not in ("minutes_gap", "items_with_decisions")])
    path = store.parquet.path(settings.parquet_dir, "meetings", gss)
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows, schema=old), path)


def approving(d, *titles):
    """A later meeting's "earlier_minutes": the documents attached for approving earlier meetings' minutes."""
    return json.dumps([{"title": t, "url": f"https://example.org/documents/s{n}{d:%d%m}/{t}.pdf"}
                       for n, t in enumerate(titles, 1)])


def test_each_cause_is_counted_and_the_most_to_gain_comes_first(settings, monkeypatch):
    d = date(2024, 3, 6)
    store.parquet.write(settings.parquet_dir, "meetings", BARNSLEY, [
        held(BARNSLEY, 1, d, minutes=3),
        held(BARNSLEY, 2, d, "refused"),
        held(BARNSLEY, 3, d, "refused"),
        held(BARNSLEY, 4, d, "scanned"),
        held(BARNSLEY, 5, d, "no_document"),
        held(BARNSLEY, 6, d, ""),                                    # the load couldn't tell: a request failed
        held(BARNSLEY, 7, TODAY - timedelta(days=119), "no_document"),   # too new: its minutes may yet come
        held(BARNSLEY, 8, TODAY + timedelta(days=10), ""),           # arranged, not yet held
        held(BARNSLEY, 9, d, "no_document", status="Cancelled"),     # never held, so nothing to find
    ])
    store.parquet.write(settings.parquet_dir, "meetings", GUILDFORD, [
        held(GUILDFORD, 1, d, minutes=1),
        held(GUILDFORD, 2, TODAY - timedelta(days=120), "scanned"),  # on the horizon's day: no longer too new
    ])
    lines, totals = gaps.report(settings, today=TODAY)
    assert [r["gss"] for r in lines] == [BARNSLEY, GUILDFORD]
    assert lines[0] == {"gss": BARNSLEY, "name": "Barnsley Metropolitan Borough Council", "meetings": 9,
                        "without_minutes": 8, "not_yet": 2, "cancelled": 1, "refused": 2, "scanned": 1,
                        "no_document": 1, "unknown": 1, "to_gain": 5, "with_decisions": 0, "recorded": True}
    assert (lines[1]["without_minutes"], lines[1]["scanned"], lines[1]["to_gain"]) == (1, 1, 1)
    assert totals == {"councils": 2, "meetings": 11, "without_minutes": 9, "not_yet": 2, "cancelled": 1,
                      "refused": 2, "scanned": 2, "no_document": 1, "unknown": 1, "to_gain": 6,
                      "with_decisions": 0}
    # every meeting without minutes has exactly one cause
    assert all(sum(r[c] for c in gaps.CAUSES) == r["without_minutes"] for r in lines)

    # the command prints the same, a line for each council and then the totals; named councils only when named
    monkeypatch.setattr(cli, "CLOCK", FixedClock(datetime(2026, 11, 29, 9, tzinfo=UTC)))
    out = CliRunner().invoke(cli.app, ["gaps"])
    assert out.exit_code == 0, out.output
    assert [json.loads(line) for line in out.output.splitlines()] == [*lines, totals]
    one = [json.loads(line) for line in CliRunner().invoke(cli.app, ["gaps", "guildford"]).output.splitlines()]
    assert [r.get("gss") for r in one] == [GUILDFORD, None] and one[1]["councils"] == 1


def test_meetings_stored_before_causes_were_recorded_are_worked_out_from_the_store_and_the_cache(settings, monkeypatch):
    """A file written before the column existed still reads. For a council on Modern.gov the cause is worked out
    again where it can be: no document on the following agendas, or a cached document with no text. A document
    that was found and isn't cached was refused or failed, and nothing kept says which."""
    jan, feb, mar, apr, may = (date(2024, m, 10) for m in range(1, 6))
    # May's agenda approves the minutes of February, March and April; nothing approves January's
    approves = held(BARNSLEY, 5, may, minutes=2, earlier_minutes=approving(
        may, "Minutes 10 February 2024", "Minutes 10 March 2024", "Minutes 10 April 2024"))
    # another committee: a document was read for one meeting, yet no item of it has minutes text
    read = held(BARNSLEY, 6, date(2024, 2, 20), committee=2, minutes_document="https://example.org/documents/s9/x.pdf")
    rows = [held(BARNSLEY, 1, jan), held(BARNSLEY, 2, feb), held(BARNSLEY, 3, mar), held(BARNSLEY, 4, apr), approves,
            read, held(BARNSLEY, 7, date(2024, 3, 20), minutes=1, committee=2,
                       earlier_minutes=approving(date(2024, 3, 20), "Minutes 20 February 2024"))]
    write_as_before(settings, BARNSLEY, rows)
    assert "minutes_gap" not in store.parquet.read(settings.parquet_dir, "meetings", BARNSLEY)[0]
    docs = {d["title"]: d["url"] for d in json.loads(approves["earlier_minutes"])}
    cache = settings.raw_dir / "modgov" / BARNSLEY
    for title in ("Minutes 10 February 2024", "Minutes 10 March 2024"):       # April's was never cached
        path = modgov.document_path(cache, docs[title])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"%PDF-1.4 " + title.encode())
    # February's cached document is a scan; March's has text, so it wasn't a scan that left it without minutes
    monkeypatch.setattr(documents, "pdf_text", lambda data: "" if b"February" in data else "Minutes. " * 60)
    lines, totals = gaps.report(settings, today=TODAY)
    assert lines == [{"gss": BARNSLEY, "name": "Barnsley Metropolitan Borough Council", "meetings": 7,
                      "without_minutes": 5, "not_yet": 0, "cancelled": 0, "refused": 0, "scanned": 1,
                      "no_document": 1, "unknown": 3, "to_gain": 5, "with_decisions": 0, "recorded": False}]
    # the totals say that these causes are incomplete, and why
    assert totals["not_recorded"] == [BARNSLEY]
    assert "before causes were recorded" in totals["note"] and "next update" in totals["note"]

    # on another system nothing can be worked out afterwards; and a file with the column beside one without is read
    write_as_before(settings, NORWICH, [held(NORWICH, 1, jan), held(NORWICH, 2, feb, minutes=1)])
    store.parquet.write(settings.parquet_dir, "meetings", GUILDFORD, [held(GUILDFORD, 1, jan, "refused")])
    by_gss = {r["gss"]: r for r in gaps.report(settings, today=TODAY)[0]}
    assert (by_gss[NORWICH]["unknown"], by_gss[NORWICH]["recorded"]) == (1, False)
    assert (by_gss[GUILDFORD]["refused"], by_gss[GUILDFORD]["recorded"]) == (1, True)
    # the councils page reads the old and the new files together, as before
    directory = {r["gss"]: r for r in Data(settings).directory()["councils"]}
    assert (directory[BARNSLEY]["meetings"], directory[NORWICH]["meetings"], directory[GUILDFORD]["meetings"]) == (7, 2, 1)
    assert directory[NORWICH]["with_minutes"] == 0.5


class Documents:
    """Stands in for a reader's client: serves the documents it is given, and refuses the rest."""

    council = "X"

    def __init__(self, served=None, allowed=True):
        self.served, self.is_allowed, self.asked = served or {}, allowed, []

    def allowed(self, url):
        return self.is_allowed

    def has_document(self, url):
        return url in self.held

    held: tuple = ()

    def document(self, url):
        self.asked.append(url)
        return self.served.get(url)


def test_the_modern_gov_load_records_why_a_meeting_has_no_minutes(settings, monkeypatch):
    months = [date(2024, m, 10) for m in range(1, 6)]
    titles = [f"Minutes {d.day} {d:%B} {d.year}" for d in months]
    rows = [held(BARNSLEY, n, d, "") for n, d in enumerate(months, 1)]
    rows[0]["items_with_minutes"] = 2                        # January's minutes are in the web service
    # May's agenda approves the minutes of February to April; nothing approves May's own yet
    rows[4]["earlier_minutes"] = approving(months[4], *titles[1:4])
    urls = [d["url"] for d in json.loads(rows[4]["earlier_minutes"])]
    monkeypatch.setattr(documents, "pdf_text", lambda data: data.decode())
    res = ingest.Result(BARNSLEY)
    # February's document is a scan, March's is refused, and April's is then not asked for
    client = Documents({urls[0]: b"", urls[2]: b"Minutes of the meeting. " * 20})
    ingest._minutes_from_documents(settings, client, rows, [], res)
    assert [m["minutes_gap"] for m in rows] == ["", "scanned", "refused", "refused", "no_document"]
    assert client.asked == urls[:2] and res.documents_refused and res.documents_read == 0
    # a document already held is read all the same, so a site that starts refusing takes no minutes away
    again = Documents({urls[0]: b"", urls[2]: b"Minutes of the meeting. " * 20})
    again.held = (urls[2],)
    kept = [dict(m, minutes_gap="") for m in rows]
    ingest._minutes_from_documents(settings, again, kept, [], ingest.Result(BARNSLEY))
    assert [m["minutes_gap"] for m in kept] == ["", "scanned", "refused", "", "no_document"]
    # with every document served, each is read and nothing is recorded against its meeting
    rows = [dict(m, minutes_gap="") for m in rows]
    extra = ingest._minutes_from_documents(settings, Documents({u: b"Minutes of the meeting. " * 20 for u in urls}),
                                           rows, [], ingest.Result(BARNSLEY))
    assert [m["minutes_gap"] for m in rows] == ["", "", "", "", "no_document"]
    assert len(extra) == 3 and rows[3]["items_with_minutes"] == 1
    # and the cause is kept by the store
    assert "minutes_gap" in store.parquet.SCHEMAS["meetings"].names


def test_the_cmis_reader_records_the_same_causes(settings, monkeypatch):
    def page(mid, d, *own):
        return {"meeting_id": f"{NORWICH}:{mid}", "gss": NORWICH, "committee_id": 2, "date": d, "year": d.year,
                "items_with_minutes": 0, "earlier_minutes": "", "minutes_gap": "", "attendees": 0,
                "_documents": [{"title": t, "url": f"https://example.org/{mid}/{n}"} for n, t in enumerate(own)]}

    monkeypatch.setattr(cmis, "pdf_text", lambda data: data.decode())
    meetings = [page(1, date(2024, 1, 10), "Minutes 10 January 2024"), page(2, date(2024, 2, 10)),
                page(3, date(2024, 3, 10), "Minutes 10 March 2024"), page(4, date(2024, 4, 10), "Minutes 10 April 2024")]

    class Refusing(Documents):
        def document(self, url):
            if "/3/" in url:
                raise cmis.Refused("HTTP 403")
            return super().document(url)

    res = NS(documents_refused=False, documents_read=0)
    client = Refusing({"https://example.org/1/0": b"%PDF"})         # January's is a scan; March's is refused
    cmis._read_minutes(settings, client, meetings, [], [], res)
    assert [m["minutes_gap"] for m in meetings] == ["scanned", "no_document", "refused", "refused"]
    assert client.asked == ["https://example.org/1/0"] and res.documents_refused


def test_the_own_website_reader_records_the_same_causes(settings, monkeypatch):
    committee = docsite.Committee(TEES_VALLEY, 1, "Cabinet", "sections", ("https://example.org/cabinet",))
    d = date(2024, 1, 26)
    scan = docsite.Document("Cabinet minutes 26 January 2024", "https://example.org/Cabinet-minutes-26-January-2024.pdf")
    monkeypatch.setattr(cmis, "pdf_text", lambda data: data.decode())

    def gap(documents_, served):
        client = Documents(served)
        client.store, client.settings, client.lists = settings.parquet_dir, settings, None
        row, items, _ = docsite._meeting(client, councils()[TEES_VALLEY], committee, "board",
                                         docsite.Meeting(d, "https://example.org/cabinet", documents_), [],
                                         ingest.Result(TEES_VALLEY))
        return row["minutes_gap"], len(items)

    assert gap([], {}) == ("no_document", 0)
    assert gap([scan], {scan.url: b"%PDF"}) == ("scanned", 0)
    assert gap([scan], {}) == ("", 0)                                 # not a PDF: the reader can't tell
    assert gap([scan], {scan.url: b"Minutes of the Cabinet. " * 20}) == ("", 1)
