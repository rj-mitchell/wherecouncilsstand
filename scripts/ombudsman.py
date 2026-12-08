"""Build data_static/ombudsman.csv: the Local Government and Social Care Ombudsman's figures for each council in
England, year by year, as it publishes them in its annual review data (the research plan of 8 December 2026, C5;
decision 72).

    uv run python scripts/ombudsman.py [--cache /tmp/ombudsman] [--from 2018]

The Ombudsman publishes, for each year from April to March, a data sheet of the complaints and enquiries it decided
about each authority in England ("complaints decided") and one of its remedy and compliance outcomes, on
https://www.lgo.org.uk/information-centre/reports/annual-review-reports/local-government-complaint-reviews. This
script finds each year's two sheets on that page (as XLSX, the one format every year has), reads them, and keeps,
for each council in the registry:

- ``decided``: complaints and enquiries decided (the sheet's "Total");
- ``investigated``: those it investigated ("Not Upheld" and "Upheld", which its sheet groups as "Investigated");
- ``upheld``: complaints upheld;
- ``uphold_rate``: its "Uphold rate (%)", shown as the sheet shows it (a whole number per cent, rounded as its
  spreadsheet rounds), or empty where it investigated none;
- ``compliance_outcomes`` and ``compliance_rate``: the number of cases with a compliance outcome recorded during
  the year, and its compliance rate ("Cases we were satisfied the authority successfully implemented our
  recommendations to remedy the complaint"), empty where none was recorded;
- ``page``: the council's page on the Ombudsman's site ("Your council's performance"), from the map's own list.

The averages of similar authorities that the sheets also give are left out: the site compares no council with
others (no ranking). Nothing is computed but the number investigated, which the Ombudsman's own page for each
council gives as the sum of the same two columns. Its terms of reuse (https://www.lgo.org.uk/copyright, read on
8 December 2026) allow the figures to be reproduced free of charge, accurately and without amendment, with the
source and its copyright acknowledged.

A sheet's name for a council is matched to the registry's (data_static/councils.csv) by its words, ignoring "&",
"Council", "Borough", "City", "District", "Metropolitan" and the like ("Basingstoke & Deane Borough Council",
"Colchester Borough Council" before it became a city), with the few names that differ otherwise listed in ALIASES.
"County" is kept, so a county council that has gone (Somerset County Council) is never taken for the unitary
council that replaced it (Somerset Council): a council's figures are only ever its own. The script stops, writing
nothing, if two names in one year match one council, if a council in England has no row in the latest year, or if
a sheet's columns aren't the ones it knows.

Run it once a year, when the Ombudsman publishes its annual review (usually in July or September), and commit the
file (docs/OPERATIONS.md, "The Ombudsman's figures").
"""

from __future__ import annotations

import argparse
import csv
import html
import re
import sys
import time
import unicodedata
import urllib.request
import zipfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data_static" / "ombudsman.csv"
REGISTRY = ROOT / "data_static" / "councils.csv"
SITE = "https://www.lgo.org.uk"
INDEX = f"{SITE}/information-centre/reports/annual-review-reports/local-government-complaint-reviews"
MAPS = (f"{SITE}/jsonFiles/countycouncils.json", f"{SITE}/jsonFiles/noncountycouncils.json")
FIELDS = ["gss", "year", "decided", "investigated", "upheld", "uphold_rate", "compliance_outcomes", "compliance_rate",
          "published_as", "source", "page"]
AGENT = "WhereCouncilsStand (+https://wherecouncilsstand.com/about)"
# names the words don't match: the Ombudsman's, by their key (``key``), and the council's GSS code
ALIASES = {
    "kingston upon hull": "E06000010",         # Hull City Council
    "newcastle upon tyne": "E08000021",        # Newcastle City Council
    "st albans": "E07000240",                  # St Albans City and District Council
    "northumberland": "E06000057",             # "Northumberland Council" in 2018-19: Northumberland County Council
}
_SS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def key(name: str) -> str:
    """A council's name as the two lists are matched on: "Basingstoke & Deane Borough Council" -> "basingstoke and
    deane"; "Royal Borough of Kensington & Chelsea" -> "kensington and chelsea"; "Durham County Council" -> "durham
    county"."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = re.sub(r"\b(?:the|council|borough|district|city|metropolitan|royal|of|corporation)\b", " ", s)
    return " ".join(s.split())


def fetch(url: str, cache: Path | None) -> bytes:
    """One address, from the cache folder if it was fetched before; at least a second after the last request."""
    name = re.sub(r"[^A-Za-z0-9.-]+", "_", url.split("://", 1)[-1])
    if cache and (cache / name).is_file():
        return (cache / name).read_bytes()
    time.sleep(1)
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=120) as r:  # noqa: S310 - the Ombudsman's own https addresses
        data = r.read()
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
        (cache / name).write_bytes(data)
    return data


def sheets(path_or_bytes: Path | bytes) -> list[list[list[str]]]:
    """Every sheet of an XLSX workbook, as rows of cell texts (empty cells as ""), in the workbook's order. Numbers
    are given as stored ("0.8828125"), not as displayed."""
    import io

    z = zipfile.ZipFile(io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(f"{_SS}si"):
            shared.append("".join(t.text or "" for t in si.iter(f"{_SS}t")))
    targets = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = []
    for sheet in ET.fromstring(z.read("xl/workbook.xml")).find(f"{_SS}sheets"):
        target = targets[sheet.get(f"{_REL}id")].lstrip("/")
        target = target if target.startswith("xl/") else f"xl/{target}"
        rows = []
        for row in ET.fromstring(z.read(target)).iter(f"{_SS}row"):
            cells: dict[int, str] = {}
            for c in row.findall(f"{_SS}c"):
                v = c.find(f"{_SS}v")
                if c.get("t") == "s" and v is not None:
                    value = shared[int(v.text or 0)]
                elif c.get("t") == "inlineStr":
                    value = "".join(t.text or "" for t in c.iter(f"{_SS}t"))
                else:
                    value = v.text or "" if v is not None else ""
                col = 0
                for ch in re.match(r"[A-Z]+", c.get("r") or "A").group(0):
                    col = col * 26 + ord(ch) - 64
                cells[col - 1] = value
            rows.append([cells.get(i, "") for i in range(max(cells) + 1)] if cells else [])
        out.append(rows)
    return out


def table(rows: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    """A sheet's heading row (the one starting "Authority Name") and the rows of authorities after it, up to the
    totals or the notes."""
    at = next((i for i, r in enumerate(rows) if r and r[0].strip() == "Authority Name"), None)
    if at is None:
        raise ValueError("no row headed “Authority Name”")
    head = [" ".join(c.split()) for c in rows[at]]
    body = []
    for r in rows[at + 1:]:
        name = r[0].strip() if r else ""
        if not name:
            continue
        if re.match(r"(?:totals?|notes?)\b", name, re.I):
            break
        body.append(r + [""] * (len(head) - len(r)))
    return head, body


def column(head: list[str], *names: str) -> int:
    for name in names:
        for i, h in enumerate(head):
            if h.lower().startswith(name.lower()):
                return i
    raise ValueError(f"no column “{names[0]}” in {head}")


def whole(value: str) -> int:
    if not re.fullmatch(r"\d+(?:\.0+)?", value.strip()):
        raise ValueError(f"not a count: {value!r}")
    return int(float(value))


def percent(value: str, scale: int) -> str:
    """A rate as the Ombudsman's spreadsheet shows it: a whole number per cent, rounded half up after its 15
    significant digits, as a spreadsheet rounds what it shows ("0.82499999999999996" is 83%). ``scale`` is 100
    where the sheet stores a fraction (2020-21 on), 1 where it stores the per cent (2018-19 and 2019-20). Empty
    for "No investigations", "no comp outcomes" and empty cells."""
    try:
        d = Decimal(value.strip())
    except ArithmeticError:
        return ""
    d = Decimal(f"{d:.15g}") * scale
    return f"{d.quantize(Decimal('1'), rounding=ROUND_HALF_UP)}%"


def scale_of(values: list[str]) -> int:
    """100 where a sheet stores its rates as fractions (every one at most 1), 1 where it stores per cents."""
    numbers = [float(v) for v in values if re.fullmatch(r"\d+(?:\.\d+)?(?:E-?\d+)?", v.strip(), re.I)]
    return 100 if numbers and max(numbers) <= 1 else 1


def years(index_html: str, first: int) -> list[tuple[str, str, str]]:
    """(year, complaints decided sheet, remedy and compliance sheet) for each year on the Ombudsman's page from
    ``first``, as XLSX addresses."""
    text = index_html[index_html.find('id="article"'):]
    found: dict[str, dict[str, str]] = {}
    year = None
    for m in re.finditer(r"<h\d[^>]*>\s*(\d{4})-(\d{2})\s*</h\d>|href=\"([^\"]+\.xlsx)\"[^>]*>(.*?)</a>", text, re.S):
        if m.group(1):
            year = f"{m.group(1)}-{m.group(2)}"
            continue
        label = html.unescape(re.sub(r"<[^>]+>", " ", m.group(4))).lower()
        if year is None or int(year[:4]) < first:
            continue
        url = m.group(3) if m.group(3).startswith("http") else SITE + m.group(3)
        if "decided" in label:
            found.setdefault(year, {})["decided"] = url
        elif "compliance" in label:
            found.setdefault(year, {})["compliance"] = url
    out = [(y, s["decided"], s["compliance"]) for y, s in found.items() if "decided" in s and "compliance" in s]
    return sorted(out)


def registry() -> dict[str, dict[str, str]]:
    """England's councils in the registry, by ``key``."""
    out: dict[str, dict[str, str]] = {}
    with open(REGISTRY, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["nation"] != "england":
                continue
            k = key(r["name"])
            if k in out:
                raise ValueError(f"two councils in the registry are both “{k}”: {out[k]['name']}, {r['name']}")
            out[k] = r
    return out


def gss_of(name: str, councils: dict[str, dict[str, str]]) -> str | None:
    k = key(name)
    return ALIASES.get(k) or (councils[k]["gss"] if k in councils else None)


def pages(councils: dict[str, dict[str, str]], cache: Path | None) -> dict[str, str]:
    """Each council's page on the Ombudsman's site, from the lists its map of councils is drawn from."""
    import json

    # the map names London's boroughs by their place alone ("Barnet", "Hammersmith & Fulham"), so a council is also
    # matched by the words of its page's address ("london-borough-of-hammersmith-fulham"), "and" aside
    loose = {key(c["name"]).replace(" and ", " "): c["gss"] for c in councils.values()}
    out: dict[str, str] = {}
    for url in MAPS:
        for f in json.loads(fetch(url, cache)).get("features", []):
            p = f.get("properties") or {}
            link = re.search(r"href=[\"']([^\"']+/statistics)[\"']", p.get("archivedStatisticsLink") or "")
            if not link:
                continue
            slug = link.group(1).rstrip("/").split("/")[-2]
            gss = gss_of(p.get("Name") or "", councils) or loose.get(key(slug.replace("-", " ")).replace(" and ", " "))
            if gss:
                out[gss] = SITE + link.group(1) if link.group(1).startswith("/") else link.group(1)
    return out


def read_year(year: str, decided: list[list[str]], compliance: list[list[str]],
              councils: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
    """One year's figures, by GSS code."""
    head, body = table(decided)
    c_total, c_not, c_up = column(head, "Total"), column(head, "Not Upheld"), column(head, "Upheld")
    c_rate = column(head, "Uphold rate")
    scale = scale_of([r[c_rate] for r in body])
    rhead, rbody = table(compliance)
    r_outcomes = column(rhead, "Number of cases with a compliance outcome")
    r_rate = column(rhead, "Cases we were satisfied")
    r_scale = scale_of([r[r_rate] for r in rbody])
    remedies = {key(r[0]): r for r in rbody}
    out: dict[str, dict[str, str]] = {}
    for r in body:
        gss = gss_of(r[0], councils)
        if gss is None:
            continue                            # a fire authority, a national park, a council since abolished
        if gss in out:
            raise ValueError(f"{year}: “{out[gss]['published_as']}” and “{r[0].strip()}” are both {gss}")
        investigated = whole(r[c_not]) + whole(r[c_up])
        rem = remedies.get(key(r[0]))
        if rem is None:
            raise ValueError(f"{year}: “{r[0].strip()}” is in the complaints decided but not the remedies")
        outcomes = whole(rem[r_outcomes]) if rem[r_outcomes].strip() else 0
        out[gss] = {"gss": gss, "year": year, "decided": str(whole(r[c_total])), "investigated": str(investigated),
                    "upheld": str(whole(r[c_up])), "uphold_rate": percent(r[c_rate], scale) if investigated else "",
                    "compliance_outcomes": str(outcomes),
                    "compliance_rate": percent(rem[r_rate], r_scale) if outcomes else "",
                    "published_as": r[0].strip()}
    return out


def build(cache: Path | None, first: int) -> list[dict[str, str]]:
    councils = registry()
    found = years(fetch(INDEX, cache).decode("utf-8", "replace"), first)
    if not found:
        raise ValueError("no data sheets found on the Ombudsman's page")
    links = pages(councils, cache)
    rows: list[dict[str, str]] = []
    latest: dict[str, dict[str, str]] = {}
    for year, decided_url, compliance_url in found:
        figures = read_year(year, sheets(fetch(decided_url, cache))[0], sheets(fetch(compliance_url, cache))[0],
                            councils)
        for gss, row in figures.items():
            rows.append({**row, "source": decided_url, "page": links.get(gss, "")})
        latest = figures
    missing = sorted(c["name"] for c in councils.values() if c["gss"] not in latest and not c["gss"].startswith("NEW"))
    if missing:
        raise ValueError(f"{found[-1][0]}: no figures for {', '.join(missing)}: add each to ALIASES")
    return sorted(rows, key=lambda r: (r["gss"], r["year"]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", type=Path, help="keep what is fetched in this folder, and use it again")
    ap.add_argument("--from", dest="first", type=int, default=2018, help="the first year (April to March) to keep")
    args = ap.parse_args()
    try:
        rows = build(args.cache, args.first)
    except (OSError, ValueError) as exc:
        sys.exit(f"Nothing written: {exc}")
    with open(OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(rows)} rows, {len({r['gss'] for r in rows})} councils, "
          f"{len({r['year'] for r in rows})} years ({min(r['year'] for r in rows)} to {max(r['year'] for r in rows)}).")


if __name__ == "__main__":
    main()
