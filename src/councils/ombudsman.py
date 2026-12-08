"""The Local Government and Social Care Ombudsman's figures for each council in England, year by year (the research
plan of 8 December 2026, C5; decision 72).

The figures are the Ombudsman's own, from its annual review data, kept in data_static/ombudsman.csv by
scripts/ombudsman.py: complaints and enquiries decided, those investigated, those upheld and its uphold rate, and
its compliance rate with the number of compliance outcomes it is a share of. They are shown as it publishes them,
with its own names for them, its source and the year, never ranked or compared with other councils, and with its
copyright acknowledged, as its terms of reuse ask (https://www.lgo.org.uk/copyright, read on 8 December 2026).
The Ombudsman covers England only: a council in Wales, Scotland or Northern Ireland has none.
"""

from __future__ import annotations

import csv
from functools import lru_cache
from typing import Any

from councils.config import STATIC_DIR

PATH = STATIC_DIR / "ombudsman.csv"
PUBLISHER = "Local Government and Social Care Ombudsman"
DATA = ("https://www.lgo.org.uk/information-centre/reports/annual-review-reports/local-government-complaint-reviews")
COPYRIGHT = "© Commission for Local Administration in England"
# the Ombudsman's own words for what it counts (its data sheets, and "More about this data" on each council's page)
UPHELD = "we completed an investigation and found evidence of fault, or the organisation provided a suitable remedy " \
         "early on"
COMPLIED = "Cases we were satisfied the authority successfully implemented our recommendations to remedy the complaint"


@lru_cache(maxsize=1)
def _rows() -> dict[str, list[dict[str, str]]]:
    out: dict[str, list[dict[str, str]]] = {}
    if not PATH.exists():
        return out
    with open(PATH, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            out.setdefault(r["gss"], []).append(r)
    return out


def figures(gss: str) -> dict[str, Any] | None:
    """The council's figures, newest year first, with where they come from; None for a council the Ombudsman's data
    has no row for."""
    rows = _rows().get(gss)
    if not rows:
        return None
    years = [{"year": r["year"], "decided": int(r["decided"]), "investigated": int(r["investigated"]),
              "upheld": int(r["upheld"]), "uphold_rate": r["uphold_rate"] or None,
              "compliance_outcomes": int(r["compliance_outcomes"]), "compliance_rate": r["compliance_rate"] or None,
              "sheet": r["source"]}
             for r in sorted(rows, key=lambda r: r["year"], reverse=True)]
    return {"publisher": PUBLISHER, "data": DATA, "page": rows[-1]["page"] or None, "copyright": COPYRIGHT,
            "years": years}


def year_label(year: str) -> str:
    """"2025-26" -> "2025–26", as the Ombudsman's reports write it."""
    return year.replace("-", "–")


def compliance_text(y: dict[str, Any]) -> str:
    """"100% of 107": the compliance rate and the cases it is a share of; "None recorded" where none was."""
    if not y["compliance_outcomes"] or not y["compliance_rate"]:
        return "None recorded"
    return f"{y['compliance_rate']} of {y['compliance_outcomes']:,}"


def rate_text(y: dict[str, Any]) -> str:
    """The uphold rate as published; "No investigations", the Ombudsman's own words, where there were none."""
    return y["uphold_rate"] or "No investigations"
