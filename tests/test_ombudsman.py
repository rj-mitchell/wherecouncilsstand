"""The Local Government and Social Care Ombudsman's figures on a council's page (the research plan of 8 December 2026,
C5; decision 72): its own figures, as it publishes them, with its source, the year and its copyright; nothing
ranked or compared; and the file they come from (scripts/ombudsman.py, data_static/ombudsman.csv)."""

import csv
import importlib.util
import re

import pytest
from test_pages import site  # noqa: F401 - the fixture
from test_pipeline import BARNSLEY, settings  # noqa: F401 - the fixture

from councils import ombudsman
from councils.config import REPO_ROOT, STATIC_DIR

spec = importlib.util.spec_from_file_location("build_ombudsman", REPO_ROOT / "scripts" / "ombudsman.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

CARDIFF = "W06000015"


def rows():
    with open(STATIC_DIR / "ombudsman.csv", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def councils():
    with open(STATIC_DIR / "councils.csv", encoding="utf-8") as fh:
        return {r["gss"]: r for r in csv.DictReader(fh)}


def test_the_file_has_every_council_in_england_for_the_latest_year_and_no_other():
    rs, cs = rows(), councils()
    latest = max(r["year"] for r in rs)
    england = {g for g, c in cs.items() if c["nation"] == "england"}
    assert {r["gss"] for r in rs if r["year"] == latest} == england
    assert {r["gss"] for r in rs} <= england              # the Ombudsman covers England only
    assert min(r["year"] for r in rs) == "2018-19"         # the year the record starts in
    assert len({(r["gss"], r["year"]) for r in rs}) == len(rs)
    for r in rs:
        decided, investigated, upheld = int(r["decided"]), int(r["investigated"]), int(r["upheld"])
        assert upheld <= investigated <= decided, r
        assert re.fullmatch(r"\d{4}-\d{2}", r["year"]) and int(r["year"][5:]) == (int(r["year"][:4]) + 1) % 100
        # a rate only where there is something it is a share of, and as the Ombudsman's spreadsheet shows it
        assert bool(r["uphold_rate"]) == (investigated > 0), r
        assert not r["uphold_rate"] or re.fullmatch(r"\d{1,3}%", r["uphold_rate"])
        assert not r["compliance_rate"] or re.fullmatch(r"\d{1,3}%", r["compliance_rate"])
        assert not r["compliance_rate"] or int(r["compliance_outcomes"]) > 0
        assert r["source"].startswith("https://www.lgo.org.uk/assets/attach/") and r["source"].endswith(".xlsx")
        assert r["page"].startswith("https://www.lgo.org.uk/your-councils-performance/")


def test_a_council_that_replaced_others_has_figures_only_from_its_own_first_year():
    """Somerset Council (from April 2023) is never given Somerset County Council's figures."""
    years = sorted(r["year"] for r in rows() if r["gss"] == "E06000066")
    assert years[0] == "2023-24"


def test_figures_checked_against_the_ombudsmans_own_page_for_the_council():
    """Read from the Ombudsman's pages for these councils on 8 December 2026 (decision 72 lists the full check)."""
    by = {(r["gss"], r["year"]): r for r in rows()}
    birmingham = by[("E08000025", "2025-26")]     # "we dealt with 655 complaints ... We investigated 128 complaints"
    assert (birmingham["decided"], birmingham["investigated"], birmingham["upheld"], birmingham["uphold_rate"],
            birmingham["compliance_rate"]) == ("655", "128", "113", "88%", "100%")
    barnet = by[("E09000003", "2019-20")]         # "71% of complaints we investigated were upheld ... 32 upheld"
    assert (barnet["investigated"], barnet["upheld"], barnet["uphold_rate"], barnet["compliance_outcomes"],
            barnet["compliance_rate"]) == ("45", "32", "71%", "29", "100%")
    nw = by[("E07000218", "2025-26")]             # "we dealt with 6 complaints ... We investigated 2 complaints"
    assert (nw["decided"], nw["investigated"], nw["upheld"], nw["uphold_rate"], nw["compliance_rate"]) == \
        ("6", "2", "0", "0%", "")


def test_rates_are_shown_as_the_ombudsmans_spreadsheet_rounds_them():
    assert build.percent("0.82499999999999996", 100) == "83%"     # a spreadsheet shows 82.5% as 83%
    assert build.percent("0.8828125", 100) == "88%"
    assert build.percent("77.777777777777786", 1) == "78%"        # 2018-19 and 2019-20 store the per cent itself
    assert build.percent("No investigations", 100) == build.percent("", 100) == ""
    assert build.scale_of(["0.5", "1", "No investigations"]) == 100
    assert build.scale_of(["0", "77.7", "43"]) == 1


def test_names_are_matched_by_their_words_but_never_a_county_council_to_its_successor():
    cs = build.registry()
    assert build.gss_of("Basingstoke & Deane Borough Council", cs) == "E07000084"
    assert build.gss_of("Colchester Borough Council", cs) == build.gss_of("Colchester City Council", cs)
    assert build.gss_of("London Borough Of Brent", cs) == "E09000005"
    assert build.gss_of("Kingston upon Hull City Council", cs) == "E06000010"
    assert build.gss_of("Somerset County Council", cs) is None
    assert build.gss_of("North Yorkshire County Council", cs) is None
    assert build.gss_of("Dorset County Council", cs) is None
    assert build.gss_of("Avon Fire & Rescue Service", cs) is None


def sheet(head, *body):
    return [["", "Complaints and Enquiries Decided (by Outcome) 2030-31"], [], head, *body, ["Totals", "1"]]


DECIDED = ["Authority Name", "Invalid or Incomplete", "Advice Given", "Referred Back for Local Resolution",
           "Closed after Initial Enquiries", "Not Upheld", "Upheld", "Total", "Uphold rate (%)",
           "Average uphold rate (%) of similar authorities"]
REMEDIES = ["Authority Name", "Number of upheld complaints", "Uphold Rate (%)",
            "Average uphold rate (%) of similar authorities", "Upheld cases where ...",
            "Average satisfactory remedy rate of similar authorities (%)",
            "Number of cases with a compliance outcome recorded during the year",
            "Cases we were satisfied the authority successfully implemented our recommendations to remedy the "
            "complaint (compliance rate) (%)", "Average compliance rate of similar authorities (%)"]


def test_a_years_sheets_are_read_into_the_councils_figures_without_the_averages():
    cs = build.registry()
    got = build.read_year(
        "2030-31",
        sheet(DECIDED, ["Barnsley Metropolitan Borough Council", "1", "2", "3", "4", "5", "15", "30", "0.75", "0.6"],
              ["Adur District Council", "0", "1", "0", "2", "0", "0", "3", "No investigations", "0.6"],
              ["Somerset County Council", "0", "0", "0", "0", "1", "1", "2", "0.5", "0.6"]),
        sheet(REMEDIES, ["Barnsley Metropolitan Borough Council", "15", "0.75", "0.6", "0", "0.1", "12",
                         "0.91666666666666663", "0.99"],
              ["Adur District Council", "0", "No investigations", "0.6", "None upheld", "0.1", "0",
               "no comp outcomes", "1"],
              ["Somerset County Council", "1", "0.5", "0.6", "0", "0.1", "0", "", "1"]),
        cs)
    assert set(got) == {BARNSLEY, "E07000223"}             # a council that has gone is left out
    assert got[BARNSLEY] == {"gss": BARNSLEY, "year": "2030-31", "decided": "30", "investigated": "20",
                             "upheld": "15", "uphold_rate": "75%", "compliance_outcomes": "12",
                             "compliance_rate": "92%", "published_as": "Barnsley Metropolitan Borough Council"}
    assert got["E07000223"]["uphold_rate"] == "" and got["E07000223"]["compliance_rate"] == ""


def test_two_names_for_one_council_in_a_year_stop_the_build():
    with pytest.raises(ValueError, match="are both"):
        build.read_year("2030-31",
                        sheet(DECIDED, ["Colchester Borough Council", "0", "0", "0", "1", "0", "0", "1", "", ""],
                              ["Colchester City Council", "0", "0", "0", "1", "0", "0", "1", "", ""]),
                        sheet(REMEDIES, ["Colchester Borough Council", "0", "", "", "", "", "0", "", ""],
                              ["Colchester City Council", "0", "", "", "", "", "0", "", ""]), build.registry())


def test_the_figures_for_a_council_newest_first_and_none_outside_england():
    f = ombudsman.figures(BARNSLEY)
    assert f["publisher"] == "Local Government and Social Care Ombudsman"
    assert f["copyright"] == "© Commission for Local Administration in England"
    assert f["page"] == "https://www.lgo.org.uk/your-councils-performance/barnsley-metropolitan-borough-council/statistics"
    assert [y["year"] for y in f["years"]] == sorted((y["year"] for y in f["years"]), reverse=True)
    assert ombudsman.figures(CARDIFF) is None and ombudsman.figures("E99999999") is None
    assert ombudsman.compliance_text({"compliance_outcomes": 107, "compliance_rate": "100%"}) == "100% of 107"
    assert ombudsman.compliance_text({"compliance_outcomes": 0, "compliance_rate": None}) == "None recorded"
    assert ombudsman.rate_text({"uphold_rate": None}) == "No investigations"


# words that would rank a council, compare it with others or pass judgement on it
JUDGEMENT = re.compile(r"\b(?:average|rank\w*|league|worst|best|poor\w*|good|bad|fail\w*|high\w*|low\w*|better|"
                       r"worse|top|bottom|similar authorities|compared? with)\b", re.I)


def test_a_councils_page_shows_its_figures_with_their_source_and_no_judgement(site):  # noqa: F811
    html = site.get(f"/councils/{BARNSLEY}").text
    app = html[html.index('<div id="app">'):html.index("</main>")]
    section = re.search(r'<section class="ombudsman".*?</section>', app, re.S).group(0)
    assert '<h2 id="ombudsman">Complaints to the Ombudsman</h2>' in section
    latest = ombudsman.figures(BARNSLEY)["years"][0]
    assert f'<th scope="row" role="rowheader">{latest["year"].replace("-", "–")}</th>' in section
    assert f'data-label="Decided">{latest["decided"]:,}</td>' in section
    assert 'data-label="Uphold rate">' + (latest["uphold_rate"] or "No investigations") in section
    assert "annual review data</a>, 2018–19 to" in section
    assert "© Commission for Local Administration in England." in section
    assert 'href="https://www.lgo.org.uk/your-councils-performance/barnsley-metropolitan-borough-council/statistics"' \
        in section
    # its own words for what it counts, and nothing that ranks or judges
    assert "“we completed an investigation and found evidence of fault" in section
    assert not JUDGEMENT.search(re.sub(r"<[^>]+>", " ", section))
    # after who runs the council, before the MPs
    assert app.index("Party in overall control") < app.index('id="ombudsman"') < app.index("MPs whose seats")
    assert site.get(f"/api/councils/{BARNSLEY}").json()["ombudsman"]["years"][0] == latest


def test_a_council_outside_england_has_no_figures(site):  # noqa: F811
    assert site.get(f"/api/councils/{CARDIFF}").json()["ombudsman"] is None
    assert 'id="ombudsman"' not in site.get(f"/councils/{CARDIFF}").text


def test_the_app_and_the_server_say_the_same():
    from councils.api import plaintext

    tsx = " ".join((REPO_ROOT / "web" / "src" / "council.tsx").read_text(encoding="utf-8").split())
    for text in (plaintext.OMBUDSMAN_INTRO, plaintext.OMBUDSMAN_TERMS):
        assert text in tsx, text
