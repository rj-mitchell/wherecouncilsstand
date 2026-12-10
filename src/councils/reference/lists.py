"""Councillors' parties from Open Council Data's yearly lists, for records that give none (decision 37).

Open Council Data (opencouncildata.co.uk) publishes a list of every UK councillor, with ward and party, for each year
since 2016. Each year's list is taken after that year's May elections (its "Next Election" column shows it: London's
councillors in the list for 2022 are next up in 2026), so a list stands for the council year that begins that May.

Where a council's own record gives no party for a councillor at a meeting (North Somerset's attendance lists carry
none; CoINS gives only today's; minutes read from a council's own website give none), the party is taken from these
lists by the rule the decision sets:

* the meeting falls in a council year, from the first Thursday of May to the next;
* a councillor on both that year's list and the next year's must have the same party on both, or nothing is filled:
  a change of party in the year is never guessed;
* a councillor on only one of the two (elected at a by-election in the year, or gone by the next May) takes that
  list's party;
* a meeting in the newest year, whose next list doesn't exist yet, takes the newest list's party.

The council's own record is always used where it gives a party. A party filled from the lists is marked
``party_source`` "Open Council Data", and its label is the party's name as the list gives it.

The lists are kept in the data folder (``reference/open-council-data/<year>.csv.gz``), fetched by the nightly update
(``refresh``): a year not yet held, and the newest year again each month. Nothing is fetched while a council is
loaded or a page is served. A list that can't be fetched, or isn't a list, leaves the last good copy in place.
"""

from __future__ import annotations

import csv
import gzip
import io
import logging
import os
import re
import time
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from councils.parse import parties
from councils.registry import councils

log = logging.getLogger(__name__)

SOURCE = "Open Council Data"
URL = "https://opencouncildata.co.uk/csv2.php?y={year}"
FIRST_YEAR = 2017               # the list before the record's start in May 2018
MIN_ROWS = 10_000               # a year's list has about 19,000 councillors
REFETCH_DAYS = 30               # the newest list is fetched again this often
COLUMNS = ("Council", "Councillor Name", "Party Name")

# The Electoral Commission's codes for the parties the lists give most, then the list's own names for the rest.
EC_CODES = {"PP53": "LAB", "PP52": "CON", "PP90": "LD", "PP63": "GRN", "PP7931": "REF", "PP77": "PC",
            "PP102": "SNP", "PP39": "SF", "PP70": "DUP", "PP103": "APNI", "PP83": "UUP", "PP55": "SDLP",
            "PP130": "GRN", "PP85": "UKIP"}
PARTY_NAMES = {"labour party": "LAB", "labour and co-operative party": "LAB", "conservative and unionist": "CON",
               "liberal democrats": "LD", "green party (e&w)": "GRN", "scottish green party": "GRN",
               "green party ni": "GRN", "green party (ni)": "GRN", "the brexit party": "REF", "reform uk": "REF", "plaid cymru - the party of wales": "PC",
               "plaid cymru": "PC", "uk independence party": "UKIP", "uk independence party (ukip)": "UKIP",
               "scottish national party (snp)": "SNP", "sinn féin": "SF",
               "democratic unionist party - d.u.p.": "DUP", "alliance - alliance party of northern ireland": "APNI",
               "ulster unionist party": "UUP", "sdlp (social democratic & labour party)": "SDLP",
               "traditional unionist voice - tuv": "TUV", "people before profit alliance": "PBP",
               "progressive unionist party of northern ireland": "PUP", "aontú": "AONTU", "alba party": "ALBA",
               "liberal party": "LIB", "the liberal party": "LIB", "your party": "YP",
               "workers party of britain": "WPB", "social democratic party": "SDP",
               # independents, and groups that aren't registered parties: the list can't tell them apart
               "independent / other": "IND", "independent": "IND"}
NOT_A_MEMBER = {"vacant", ""}

# Councils the lists name differently from the registry, by GSS code
ALIASES = {"E08000032": "Bradford", "E09000001": "City of London", "E06000053": "Isles of Scilly",
           "E06000010": "Kingston upon Hull", "E08000021": "Newcastle upon Tyne", "E07000240": "St Albans",
           "E08000036": "Wakefield", "S12000013": "Na h-Eileanan Siar"}

_TITLES = re.compile(r"\b(?:the|county councill?ors?|councill?ors?|cllrs?|cynghorydd|cyng|alderman|alderwoman|ald|provost|bailie|baillie|"
                     r"depute|deputy|lord|lady|mayor|mr|mrs|ms|miss|mx|dr|prof|professor|sir|dame|rev|revd|"
                     r"mbe|obe|cbe|bem|kbe|dbe|jp|dl|kc|qc|msp|mla|ms|msc|bsc|ba|ma|phd)\b\.?", re.I)


def council_key(name: str) -> str:
    """A council's name as a key the lists and the registry share: "Glasgow City Council" and "Glasgow City" are
    "glasgow"; "Bournemouth, Christchurch and Poole Council" is "bournemouthchristchurchandpoole"."""
    n = name.lower().replace("&", "and")
    n = re.sub(r"\b(?:london borough of|royal borough of|borough council of|city of|metropolitan borough|"
               r"county borough|borough|district|county|city|council|the)\b", " ", n)
    return re.sub(r"[^a-z]", "", n)


# Titles that are also surnames, and are written only before a name: as the last word of a name, after another word,
# they are the surname ("Steve Alderman", Pembrokeshire; "J Baillie", Southampton), as the vote parser reads them
# (parse/votes.py; the research plan of 8 December 2026, K9); before a name, alone or in brackets they are a title
# ("Alderman J Smith", "Aldermen", "Michael Mainelli (Alderman)"). "Lord" too: every name in the lists that ends in it
# is a surname (Pendle's Dorothy Lord, Lewes's Jim and Sylvia Lord), and before a name or a role it is a title ("Lord
# Provost", "the Lord Mayor"). Not "Mayor" or "Provost", which the lists write after a name as its role ("Paul Michael
# Mayor", Antrim and Newtownabbey)
_SURNAME_TOO = re.compile(r"(?<=[A-Za-zà-ÿ.])\s+(alderman|alderwoman|baillie|lord)\b"
                          r"(?=(?:\s*,?\s+(?:mbe|obe|cbe|bem|jp|dl)\b\.?)*\s*$)", re.I)


def without_titles(name: str, titles: re.Pattern[str]) -> str:
    """``name`` with each of ``titles`` taken out, but for a title that is the name's surname (``_SURNAME_TOO``)."""
    kept = _SURNAME_TOO.search(name)
    if not kept:
        return titles.sub(" ", name)
    return f"{titles.sub(' ', name[:kept.start()])} {kept.group(1)} {titles.sub(' ', name[kept.end():])}"


def words(name: str) -> list[str]:
    """A person's name as lower-case words, without titles and honours: "Councillor Dave Leech MBE" ->
    ["dave", "leech"]; "Leech, D." -> ["d", "leech"]; "County Councillor D Leech" (Powys) the same; "Councillor Steve
    Alderman" -> ["steve", "alderman"]."""
    name = name.strip()
    if "," in name:                         # "Leech, Dave": surname first
        last, _, first = name.partition(",")
        name = f"{first} {last}"
    name = without_titles(name.replace("’", "'").strip(), _TITLES)
    return [w for w in re.sub(r"[^a-zà-ÿ' -]", " ", name.lower()).split() if w.strip("'-")]


def code_for(party_name: str, ec_code: str = "") -> str:
    """The site's code for a party as a list names it; a named local party is "LOCAL", and "" for a vacant seat."""
    name = " ".join(party_name.split())
    if name.lower() in NOT_A_MEMBER:
        return ""
    return EC_CODES.get(ec_code.strip()) or PARTY_NAMES.get(name.lower()) or parties.normalise(name) or "LOCAL"


def election_day(year: int) -> date:
    """The first Thursday of May: the day a council year begins."""
    d = date(year, 5, 1)
    return d + timedelta(days=(3 - d.weekday()) % 7)


def council_year(d: date) -> int:
    return d.year if d >= election_day(d.year) else d.year - 1


@dataclass(frozen=True)
class Listed:
    name: str           # as the list gives it: "Philippa Slatter"
    code: str           # the site's party code
    party: str          # the party's name as the list gives it


class Lists:
    """The yearly lists held, as each council's members by year."""

    def __init__(self, by_year: dict[int, dict[str, list[Listed]]]):
        self.by_year = by_year          # year -> council key -> members
        self._keys = {gss: council_key(ALIASES.get(gss, c.name)) for gss, c in councils().items()}

    @property
    def years(self) -> list[int]:
        return sorted(self.by_year)

    def members(self, gss: str, year: int) -> list[Listed]:
        return self.by_year.get(year, {}).get(self._keys.get(gss, ""), [])

    def find(self, gss: str, name: str, year: int) -> Listed | None:
        """The one member of the council on that year's list this name can be: the same surname and first name, or
        the same surname and initial (or surname alone, where the record writes no more) if only one member fits."""
        w = words(name)
        if not w:
            return None
        surname, given = w[-1], w[0] if len(w) > 1 else ""
        same = [(m, words(m.name)) for m in self.members(gss, year)]
        same = [(m, mw) for m, mw in same if mw and mw[-1] == surname]
        if given:
            exact = [m for m, mw in same if len(mw) > 1 and mw[0] == given]
            if len(exact) == 1:
                return exact[0]
            # an initial on either side needs only to match; two names in full must be one person's
            same = [(m, mw) for m, mw in same if len(mw) > 1 and (
                mw[0][0] == given[0] if len(given) == 1 or len(mw[0]) == 1 else _same_given(given, mw[0]))]
        people = {" ".join(mw) for _, mw in same}
        return same[0][0] if len(people) == 1 else None

    def party(self, gss: str, name: str, d: date) -> Listed | None:
        """The councillor's party at a meeting on ``d``, by the decision's rule, or None where the lists don't
        settle it."""
        if not self.by_year:
            return None
        year = council_year(d)
        newest = self.years[-1]
        if year >= newest:
            return self._known(self.find(gss, name, newest)) if year == newest else None
        if year not in self.by_year or year + 1 not in self.by_year:
            return None                     # a list either side is missing: nothing to agree
        before, after = self.find(gss, name, year), self.find(gss, name, year + 1)
        if before and after:
            same = before.code == after.code and (before.code != "LOCAL" or before.party == after.party)
            return self._known(before) if same else None
        return self._known(before or after)

    @staticmethod
    def _known(m: Listed | None) -> Listed | None:
        return m if m and m.code else None


# Short forms that don't start the name they stand for
_SHORT = {"bill": "william", "will": "william", "bob": "robert", "rob": "robert", "liz": "elizabeth",
          "beth": "elizabeth", "tony": "anthony", "jim": "james", "jimmy": "james", "dick": "richard",
          "rick": "richard", "ted": "edward", "ed": "edward", "peggy": "margaret", "maggie": "margaret",
          "kate": "katherine", "katie": "katherine", "cathy": "catherine", "sue": "susan", "jo": "joanne",
          "mike": "michael", "mick": "michael", "harry": "henry", "jack": "john", "sandy": "alexander",
          "alex": "alexander", "tom": "thomas", "ron": "ronald", "len": "leonard", "terry": "terence",
          "gerry": "gerard", "jerry": "gerald", "pat": "patrick", "paddy": "patrick", "nick": "nicholas"}


def _same_given(a: str, b: str) -> bool:
    """Whether two first names written in full can be one person's: the same, one a short form of the other ("Rob",
    "Robert"; "Bill", "William"), or sharing their first three letters ("Dave", "David"). "John" and "Jane" can't."""
    a, b = _SHORT.get(a, a), _SHORT.get(b, b)
    return a == b or a[:3] == b[:3]


def fill(rows: Iterable[dict[str, Any]], gss: str, lists: Lists | None) -> int:
    """Give a party from the lists to each attendance row of a council's whose own record gives none (no label at
    all). Returns how many were filled. Rows whose party came from the lists before are worked out again, so a new
    list corrects them."""
    filled = 0
    for a in rows:
        if a.get("party_source") == SOURCE:
            a.update(party_label="", party="NONE", party_source="")
        if not lists or (a.get("party_label") or "").strip() or a.get("party") not in ("", "NONE", None) \
                or not a.get("member_id"):
            continue
        found = lists.party(a.get("home_gss") or gss, a.get("name") or "", a["date"])
        if found:
            a.update(party=found.code, party_label=found.party, party_source=SOURCE)
            filled += 1
    return filled


# The files

def folder(settings: Any) -> Path:
    return Path(settings.data_dir) / "reference" / "open-council-data"


def read_list(text: str) -> dict[str, list[Listed]]:
    """One year's list, by council key. Raises ValueError if it isn't the list."""
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or any(c not in reader.fieldnames for c in COLUMNS):
        raise ValueError("not Open Council Data's list of councillors")
    out: dict[str, list[Listed]] = {}
    n = 0
    for row in reader:
        name, party = (row["Councillor Name"] or "").strip(), (row["Party Name"] or "").strip()
        code = code_for(party, row.get("Electoral Commission Party Code") or "")
        if not name or not code:
            continue
        out.setdefault(council_key(row["Council"] or ""), []).append(Listed(name, code, party))
        n += 1
    if n < MIN_ROWS:
        raise ValueError(f"the list has {n} councillors, fewer than {MIN_ROWS}")
    return out


_loaded: dict[Path, tuple[tuple[tuple[str, float], ...], Lists]] = {}


def load(settings: Any) -> Lists:
    """The lists held in the data folder, read again when a file changes. Empty if none is held yet."""
    root = folder(settings)
    files = sorted(root.glob("[0-9][0-9][0-9][0-9].csv.gz")) if root.is_dir() else []
    stamp = tuple((p.name, p.stat().st_mtime) for p in files)
    kept = _loaded.get(root)
    if kept and kept[0] == stamp:
        return kept[1]
    by_year = {}
    for p in files:
        try:
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                by_year[int(p.name[:4])] = read_list(fh.read())
        except (OSError, ValueError) as exc:
            log.warning("Open Council Data's list %s can't be read: %s", p.name, exc)
    lists = Lists(by_year)
    _loaded[root] = (stamp, lists)
    return lists


def _get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "WhereCouncilsStand", "Accept": "text/csv"})
    with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310 - a fixed https address
        return resp.read().decode("utf-8")


def refresh(settings: Any, fetch: Callable[[str], str] | None = None, today: date | None = None) -> dict[str, Any]:
    """Fetch the lists not yet held, and the newest again if its copy is over a month old, for the nightly update.
    A list that can't be fetched or isn't a list is left as it was, and named. Gives what the update's summary
    records: the years held and any that failed."""
    today = today or date.today()
    root = folder(settings)
    root.mkdir(parents=True, exist_ok=True)
    failed: dict[str, str] = {}
    for year in range(FIRST_YEAR, today.year + 1):
        path = root / f"{year}.csv.gz"
        newest = year == today.year or (year == today.year - 1 and not (root / f"{today.year}.csv.gz").exists())
        if path.exists() and not (newest and time.time() - path.stat().st_mtime > REFETCH_DAYS * 86400):
            continue
        try:
            text = (fetch or _get)(URL.format(year=year))
            read_list(text)
        except (OSError, ValueError) as exc:         # timeouts, HTTP errors, a page that isn't the list
            if year == today.year and not path.exists() and today < election_day(year) + timedelta(days=120):
                continue                              # this year's list isn't published yet
            failed[str(year)] = str(exc)[:200]
            continue
        part = path.with_suffix(".part")
        with gzip.open(part, "wt", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(part, path)
        time.sleep(0 if fetch else 1)
    held = sorted(int(p.name[:4]) for p in root.glob("[0-9][0-9][0-9][0-9].csv.gz"))
    return {"years": held} | ({"failed": failed} if failed else {})
