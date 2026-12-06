"""Turn a plain-English question into structured, editable search filters (adapted from Where Countries Stand).

This is the only model-driven step before retrieval. Its output is shown to the reader as filters they can change;
retrieval itself is deterministic. Without an API key, :func:`parse_offline` applies simple rules.
"""

from __future__ import annotations

import difflib
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from typing import Any, Literal

from pydantic import BaseModel, Field
from wts_core.ports import ModelClient, ModelRequest, Usage

from councils.engine import Filters
from councils.rank.evidence import GROUP_BY
from councils.registry import councils

log = logging.getLogger(__name__)

PartyCode = Literal["LAB", "CON", "LD", "GRN", "REF", "PC", "UKIP", "LIB", "YP", "SNP", "DUP", "SF", "SDLP", "UUP",
                    "APNI", "TUV", "PBP", "IND", "NOC"]
# a strategic authority's "control" is its mayor's party, or none (decision 19)
ControlCode = Literal["LAB", "CON", "LD", "GRN", "REF", "PC", "UKIP", "LIB", "YP", "SNP", "DUP", "SF", "SDLP", "UUP",
                      "APNI", "TUV", "PBP", "IND", "NOC", "MAYOR:LAB", "MAYOR:CON", "MAYOR:LD", "MAYOR:GRN",
                      "MAYOR:REF", "MAYOR:IND", "SA:NONE"]
CouncilType = Literal["county", "district", "unitary", "metropolitan", "london_borough", "strategic_authority"]
Kind = Literal["council", "cabinet", "policy", "board", "mayor", "scrutiny"]
GroupBy = Literal["control", "region", "type", "council"]

PARTY_WORDS = [
    (r"labour", "LAB"), (r"conservatives?|tor(?:y|ies)", "CON"), (r"lib(?:eral)? dems?|liberal democrats?", "LD"),
    (r"greens?|green party", "GRN"), (r"reform(?: uk)?", "REF"), (r"plaid(?: cymru)?", "PC"),
    (r"snp|scottish national(?:ists?| party)?", "SNP"), (r"dup|democratic unionists?", "DUP"),
    (r"sinn f[eé]in", "SF"), (r"sdlp", "SDLP"), (r"uup|ulster unionists?", "UUP"), (r"alliance(?: party)?", "APNI"),
    (r"tuv", "TUV"), (r"people before profit", "PBP"),
    (r"independents?", "IND"),
]
_RUN = r"(?:-?\s*(?:run|led|controlled|held)|\s+(?:majority|controlled|administrations?))"
TYPE_WORDS = {"county councils": "county", "district councils": "district", "unitary councils": "unitary",
              "unitaries": "unitary", "metropolitan": "metropolitan", "london boroughs": "london_borough",
              "london borough councils": "london_borough", "strategic authorities": "strategic_authority",
              "combined authorities": "strategic_authority", "combined county authorities": "strategic_authority",
              "mayoral authorities": "strategic_authority", "metro mayors": "strategic_authority"}
_YEAR = r"((?:19|20)\d\d)"


@dataclass
class QueryPlan:
    question: str
    search_text: str
    filters: Filters
    wants_votes: bool = False
    interpretation: str = ""
    parser: str = "offline"
    group_by: str = "control"
    unresolved_councils: list[str] = field(default_factory=list)
    parse_error: str | None = None
    # the model found the question plainly not about what councils discuss, decide or vote on: no briefing is
    # written (rag/pipeline.py). Never set by the built-in rules or by a plan the reader edited; "Sources only" also
    # sets it where nothing in the minutes matches a question that names nothing to narrow it by (WCS-02).
    out_of_scope: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {"question": self.question, "search_text": self.search_text, "filters": self.filters.as_dict(),
                "wants_votes": self.wants_votes, "interpretation": self.interpretation, "parser": self.parser,
                "group_by": self.group_by, "unresolved_councils": self.unresolved_councils,
                **({"out_of_scope": True} if self.out_of_scope else {})}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> QueryPlan:
        f = d.get("filters") or {}
        filters = Filters(date_from=_iso(f.get("date_from")), date_to=_iso(f.get("date_to")),
                          **{k: list(f.get(k) or []) for k in ("councils", "nations", "regions", "council_types",
                                                                "kinds", "control", "parties")},
                          named_votes_only=bool(f.get("named_votes_only")))
        return cls(question=d.get("question", ""), search_text=d.get("search_text") or d.get("question", ""),
                   filters=filters, wants_votes=bool(d.get("wants_votes")), interpretation=d.get("interpretation", ""),
                   parser=d.get("parser", "edited"),
                   group_by=d.get("group_by") if d.get("group_by") in GROUP_BY else "control")


def _iso(v: Any) -> date | None:
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def dates_in(question: str, today: date) -> tuple[date | None, date | None]:
    q = question.lower()
    m = re.search(rf"\bbetween {_YEAR} and {_YEAR}\b|\bfrom {_YEAR} to {_YEAR}\b|\b{_YEAR}\s*[-–]\s*{_YEAR}\b", q)
    if m:
        a, b = [int(x) for x in m.groups() if x]
        return date(min(a, b), 1, 1), date(max(a, b), 12, 31)
    m = re.search(rf"\b(?:since|from|after) {_YEAR}\b", q)
    if m:
        return date(int(m.group(1)), 1, 1), None
    m = re.search(rf"\b(?:before|until|up to) {_YEAR}\b", q)
    if m:
        return None, date(int(m.group(1)) - 1, 12, 31)
    m = re.search(rf"\bin {_YEAR}\b", q)
    if m:
        y = int(m.group(1))
        return date(y, 1, 1), date(y, 12, 31)
    m = re.search(r"\b(?:last|past) (\d+|two|three|four|five|ten) years\b", q)
    if m:
        n = {"two": 2, "three": 3, "four": 4, "five": 5, "ten": 10}.get(m.group(1)) or int(m.group(1))
        return date(today.year - n, 1, 1), None
    return None, None


def councils_in(question: str) -> list[tuple[str, str]]:
    """(GSS code, words matched) for councils named in the question. Names are matched with their capital letters
    ("Bury", not "bury"), longest first, so "North Yorkshire" wins over "York"."""
    found: list[tuple[str, str]] = []
    taken: list[tuple[int, int]] = []
    # a strategic authority by its name, its initials ("GMCA") or its short name with "combined authority" or
    # "mayor" ("West Yorkshire mayor"); by its short name alone only where that is not a region's ("the West
    # Midlands"), so that "Greater Lincolnshire" is not Lincolnshire County Council
    from councils.registry import REGION_NAMES

    regions = set(REGION_NAMES.values())
    names = sorted([(c.short_name, c.gss) for c in councils().values() if len(c.short_name) >= 3
                    and not c.is_authority]
                   + [(n, c.gss) for c in councils().values() if c.is_authority
                      for n in (c.name, c.reference, *(f"{c.short_name} {w}" for w in
                                                       ("Combined Authority", "Combined County Authority", "mayor",
                                                        "Mayor", "CA", "CCA")),
                                *([c.short_name] if c.short_name not in regions else []))],
                   key=lambda x: -len(x[0]))
    for name, gss in names:
        if any(g == gss for g, _ in found):     # an authority already found by another of its names
            continue
        for m in re.finditer(rf"(?<![\w-]){re.escape(name)}(?![\w-])", question):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            taken.append(m.span())
            found.append((gss, name))
            break
    return found


# What people write for a council that neither its registry name nor its short name gives (the audit of December
# 2026: "bcp council tax", "east herts", "Anglesey", "London Assembly"). County abbreviations are words of a name
# ("east herts" is East Hertfordshire); the rest are whole names.
COUNTY_SHORT = {"herts": "hertfordshire", "hants": "hampshire", "bucks": "buckinghamshire", "notts": "nottinghamshire",
                "leics": "leicestershire", "lincs": "lincolnshire", "lancs": "lancashire", "glos": "gloucestershire",
                "wilts": "wiltshire", "worcs": "worcestershire", "cambs": "cambridgeshire", "staffs": "staffordshire",
                "northants": "northamptonshire", "oxon": "oxfordshire", "beds": "bedfordshire"}
ALIASES = {"bcp": "E06000058", "anglesey": "W06000001", "ynys mon": "W06000001", "stoke": "E06000021",
           "southend": "E06000033", "derry": "N09000005", "derry and strabane": "N09000005", "scilly": "E06000053",
           "london assembly": "E12000007", "mayor of london": "E12000007", "london mayor": "E12000007",
           "lbhf": "E09000013", "rbkc": "E09000020"}
_GENERIC = re.compile(r"^(?:london borough of|royal borough of|city of|borough of|council of)\s+|"
                      r"\s+(?:metropolitan borough|metropolitan district|county borough|city and district|borough|"
                      r"district|county|city)?\s*council$")


def _key(name: str) -> str:
    """A name as it is compared: lower case, "&" as "and", no full stops or apostrophes, hyphens as spaces, county
    abbreviations written out, no leading "the"."""
    s = re.sub(r"[.,'’`()]", "", name.lower().replace("&", " and "))
    s = " ".join(COUNTY_SHORT.get(w, w) for w in re.split(r"[\s\-–]+", s) if w)
    return s.removeprefix("the ")


@lru_cache(maxsize=1)
def _names() -> dict[str, str]:
    """Every way the registry and ``ALIASES`` name a council or strategic authority, by ``_key``, to its GSS code.
    A council's short name comes before an authority's ("Lancashire" is the county council); an authority's short
    name alone is taken only where it is not also a region's ("Greater Lincolnshire" and "West Yorkshire" are
    authorities, "the West Midlands" and "the North East" are regions)."""
    from councils.registry import REGION_NAMES

    regions = {_key(n) for n in REGION_NAMES.values()}
    out: dict[str, str] = {}
    every = sorted(councils().values(), key=lambda c: c.is_authority)
    for c in every:
        for n in (c.name, c.short_name):
            k = _key(n)
            if k and not (c.is_authority and n == c.short_name and k in regions):
                out.setdefault(k, c.gss)
                bare = _GENERIC.sub("", k).strip()
                if bare not in regions:         # "City of London" is not London
                    out.setdefault(bare, c.gss)
    for alias, gss in ALIASES.items():
        out.setdefault(alias, gss)
    return out


def resolve_council(name: str) -> str | None:
    """The GSS code of a council the model read from a question ("east herts", "Hammersmith and Fulham", "BCP",
    "Greater Lincolnshire", "Portsmuth"), or None. The whole name is looked up first, with or without "Council" and
    its kind; then the councils it contains, as the built-in rules find them; then, for a name of six letters or more,
    the one registry name it is a near misspelling of (no more than two letters longer or shorter: "Northamptonshire"
    is not "West Northamptonshire")."""
    names = _names()
    k = _key(name)
    for key in (k, _GENERIC.sub("", k).strip()):
        if key in names:
            return names[key]
    hits = councils_in(name) or councils_in(name.title())
    if hits:
        return hits[0][0]
    bare = _GENERIC.sub("", k).strip()
    if len(bare) >= 6:
        close = difflib.get_close_matches(bare, [n for n in names if abs(len(n) - len(bare)) <= 2], n=2,
                                          cutoff=0.85)
        if len(close) == 1 or (len(close) == 2 and names[close[0]] == names[close[1]]):
            return names[close[0]]
    return None


def councils_written_small(question: str) -> list[tuple[str, str]]:
    """(GSS code, words matched) for councils named in lower case, as searches are typed ("east herts council
    tax", "bcp council tax", "hammersmith and fulham council tax"): only names of two words or more, and the
    abbreviations in ``ALIASES``, as a one-word name in lower case is too often an ordinary word ("reading", "bury").
    The words matched are the question's, so they can be taken out of what is searched for."""
    words = re.findall(r"[\w&’'.-]+", question.lower())
    keys = [_key(w) for w in words]
    found: list[tuple[str, str]] = []
    taken: set[int] = set()
    names = _names()
    for size in range(min(6, len(words)), 0, -1):
        for at in range(len(words) - size + 1):
            span = set(range(at, at + size))
            key = " ".join(k for k in keys[at:at + size] if k)
            if span & taken or not key or (size == 1 and " " not in key and key not in ALIASES):
                continue
            gss = names.get(key) if " " in key or key in ALIASES else None
            if gss and all(g != gss for g, _ in found):
                taken |= span
                found.append((gss, " ".join(words[at:at + size])))
    return found


def an_area(question: str, gss: str, words: str) -> bool:
    """Whether a strategic authority's name stands for its area in this question ("councils in West Yorkshire",
    "councils across Greater Manchester") rather than for the authority: the site has no filter for the councils of
    an area, so such a name is not read as the authority."""
    c = councils().get(gss)
    if c is None or not c.is_authority or _key(words) != _key(c.short_name):
        return False
    return bool(re.search(rf"\bcouncils?\s+(?:in|across|of|around)\s+(?:the\s+)?{re.escape(_key(words))}\b",
                          _key(question)))


# English regions as people write them, to the region's code (Filters.regions)
REGION_WORDS = {"north east": "E12000001", "north east england": "E12000001", "north west": "E12000002",
                "north west england": "E12000002", "yorkshire": "E12000003", "yorkshire and the humber": "E12000003",
                "yorkshire and humber": "E12000003", "east midlands": "E12000004", "west midlands": "E12000005",
                "east of england": "E12000006", "east anglia": "E12000006", "south east": "E12000008",
                "south east england": "E12000008", "south west": "E12000009", "south west england": "E12000009"}
RegionName = Literal["North East", "North West", "Yorkshire and the Humber", "East Midlands", "West Midlands",
                     "East of England", "London", "South East", "South West"]


def region_code(name: str) -> str | None:
    """A region's code from its name ("Yorkshire", "the North East"), or None."""
    from councils.registry import REGION_NAMES

    k = _key(name)
    return REGION_WORDS.get(k) or next((code for code, n in REGION_NAMES.items()
                                        if code.startswith("E12") and _key(n) == k), None)


def regions_in(question: str) -> list[str]:
    """Regions the built-in rules read from "councils in the North East", "in Yorkshire" or "South West councils".
    London is left out: "London councils" are the London boroughs (a kind of council)."""
    ql = _key(question)
    found = []
    for words, code in sorted(REGION_WORDS.items(), key=lambda x: -len(x[0])):
        place = rf"\b(?:in|across) (?:the )?{words}\b(?! combined| mayor)|\b{words} councils?\b"
        if code not in found and re.search(place, ql):
            found.append(code)
    return found


def parse_offline(question: str, today: date | None = None, default_years: int = 4,
                  start: date = date(2018, 5, 1)) -> QueryPlan:
    today = today or date.today()
    ql = question.lower()
    date_from, date_to = dates_in(question, today)
    if date_from is None and date_to is None:
        date_from = max(date(today.year - default_years, 1, 1), start)
    elif date_from is None:
        date_from = start
    control, parties, strip = [], [], []
    for pattern, code in PARTY_WORDS:
        m = re.search(rf"\b(?:{pattern}){_RUN}\b|\bcouncils? (?:run|led|controlled) by (?:the )?(?:{pattern})\b", ql)
        if m:
            control.append(code)
            strip.append(m.group(0))
            continue
        m = re.search(rf"\b(?:{pattern})\s+(?:councillors?|members|group)\b", ql)
        if m:
            parties.append(code)
            strip.append(m.group(0))
    if re.search(r"\bno overall control\b|\bhung councils?\b", ql):
        control.append("NOC")
        strip.append("no overall control")
    for pattern, code in PARTY_WORDS:     # strategic authorities with a mayor of a party (decision 19)
        m = re.search(rf"\b(?:{pattern})\s+(?:metro\s+)?mayors?\b", ql)
        if m and code in ("LAB", "CON", "LD", "GRN", "REF", "IND"):
            control.append(f"MAYOR:{code}")
            strip.append(m.group(0))
    types = sorted({t for w, t in TYPE_WORDS.items() if w in ql})
    nations = [n for n, rx in (("wales", r"\bwelsh councils?\b|\bin wales\b"),
                               ("england", r"\benglish councils?\b|\bin england\b"),
                               ("scotland", r"\bscottish councils?\b|\bin scotland\b"),
                               ("northern_ireland", r"\bnorthern ir(?:eland|ish) councils?\b|\bin northern ireland\b"))
               if re.search(rx, ql)]
    kinds = [k for k, rx in (("cabinet", r"\bcabinets?\b|\bexecutives?\b"), ("council", r"\bfull councils?\b"),
                             ("scrutiny", r"\bscrutiny\b"))
             if re.search(rx, ql)]
    named = [(g, w) for g, w in councils_in(question) or councils_written_small(question)
             if not an_area(question, g, w)]
    regions = [] if named else regions_in(question)
    wants_votes = bool(re.search(r"\bvot(?:e|ed|es|ing)\b", ql))
    group_by = "region" if re.search(r"\bby region\b|\bregions?\b", ql) else \
        ("type" if types and len(types) > 1 else ("council" if len(named) >= 2 else "control"))
    text = ql
    for w in sorted(strip + [w.lower() for _, w in named], key=len, reverse=True):
        text = text.replace(w, " ")
    text = re.sub(rf"\b(?:between|since|from|after|before|until|in|to|and)\s+{_YEAR}\b|\b{_YEAR}\b", " ", text)
    text = " ".join(text.split()) or question
    bits = []
    if named:
        bits.append("councils: " + ", ".join(councils()[g].name for g, _ in named))
    if regions:
        from councils.registry import REGION_NAMES

        bits.append("regions: " + ", ".join(REGION_NAMES[r] for r in regions))
    if control:
        bits.append("in overall control: " + ", ".join(control))
    if parties:
        bits.append("councillors named from: " + ", ".join(parties))
    bits.append(f"from {date_from.year}" + (f" to {date_to.year}" if date_to else ""))
    return QueryPlan(question=question, search_text=text,
                     filters=Filters(date_from=date_from, date_to=date_to, councils=[g for g, _ in named],
                                     nations=nations, regions=regions, council_types=types, kinds=kinds,
                                     control=control, parties=parties),
                     wants_votes=wants_votes, interpretation="Searching " + "; ".join(bits) + ".",
                     parser="offline", group_by=group_by)


class ParsedQuery(BaseModel):
    """Schema the model fills in (structured output)."""

    search_text: str = Field(description="Keywords for retrieval, in the vocabulary of council minutes")
    date_from: str | None = Field(description="YYYY-MM-DD or null")
    date_to: str | None = Field(description="YYYY-MM-DD or null")
    councils: list[str] = Field(description="Councils named in the question, as written")
    control: list[ControlCode]
    parties: list[PartyCode]
    nations: list[Literal["england", "wales", "scotland", "northern_ireland"]]
    regions: list[RegionName] = Field(default_factory=list, description="English regions the question asks about")
    council_types: list[CouncilType]
    kinds: list[Kind]
    group_by: GroupBy
    wants_votes: bool
    interpretation: str = Field(description="One sentence: how the question was interpreted")
    in_scope: bool = Field(default=True, description="False only when the question is plainly not about anything "
                                                     "councils discuss, decide or vote on")


def system_prompt(today: date, start: date, default_years: int) -> str:
    return f"""You convert research questions about what councils in England, Wales, Scotland and Northern Ireland have discussed and decided
into search filters for their full council and cabinet minutes. Today's date is {today.isoformat()}. The minutes
cover {start.isoformat()} to today.

Rules:
- Only set a filter when the question clearly asks for it. Never invent constraints.
- search_text: the topic, in the vocabulary of council minutes (e.g. "waste collection, bin collections, recycling";
  "council tax, budget, precept"). Leave out words that only express filters (dates, council names, parties).
- date_from/date_to: ISO dates for explicit or clearly implied periods. When the question gives no period, set
  date_from to {max(today.year - default_years, start.year)}-01-01 and date_to to null.
- councils: councils the question names ("Barnsley", "Manchester City Council"), as written.
- regions: only when the question asks about the councils of an English region ("councils in the North East",
  "in Yorkshire" is Yorkshire and the Humber). A county's or a city's name is a council, not a region; "London
  councils" are the London boroughs (council_types).
- control: only when the question asks about councils run by a party ("Labour-run councils", "councils controlled
  by Reform UK"): LAB, CON, LD, GRN, REF, PC, UKIP, LIB, YP, SNP, DUP, SF, SDLP, UUP, APNI (Alliance), TUV, PBP, IND, or NOC for no
  overall control. For England's strategic authorities (combined authorities and combined county authorities, with
  their metro mayors) a mayor's party is not control of a council: "authorities with a Labour mayor" is MAYOR:LAB
  (likewise MAYOR:CON, MAYOR:LD, MAYOR:GRN, MAYOR:REF, MAYOR:IND), and authorities without a mayor are SA:NONE. When
  the question compares councils run by different parties, leave control empty and set group_by to "control".
- parties: only when the question asks about what councillors of a party said or did (not who runs the council).
- nations, council_types (strategic_authority for combined and combined county authorities), kinds (council = full
  council, cabinet, policy = committee-system councils' main committees, board = a strategic authority's board,
  scrutiny = its overview and scrutiny committees, mayor = the mayor's decisions published as such): only when
  asked. Leave kinds empty for what a mayor has said, done or decided: most of it is in the authority's meetings, so
  "mayor" is only for a question about the mayor's published decisions as such. A council's planning, licensing or
  other regulatory committee is none of these kinds: leave kinds empty. When the question names councils, leave
  nations and council_types empty.
- councils also takes strategic authorities the question names ("Greater Manchester Combined Authority", "WMCA",
  "the West Yorkshire mayor").
- group_by: "control" (by party in overall control, the default), "region", "type" (kind of council) or "council".
- wants_votes: true if the question is about how councillors voted.
- interpretation: one plain sentence describing the filters you chose, in British English.
- in_scope: false only when the question is plainly not about anything a council or strategic authority could
  discuss, decide or vote on: a request to write a story, a poem or code, to chat, or for general knowledge with no
  bearing on public services, local government or a place. Any question about a public matter, a service, a place, a
  party or a councillor is in scope, however it is worded. When in doubt, true."""


def parse_model(settings) -> str:
    return settings.answer.get("query_parse_model") or settings.answer.get("model", "claude-sonnet-5-5")


_DECISIONS = re.compile(r"\bdecisions?\b", re.I)


def parse_with_model(model: ModelClient, settings, question: str,
                     today: date | None = None) -> tuple[QueryPlan, Usage]:
    """The question read by the model into this site's filters, and what the reading cost."""
    today = today or date.today()
    default_years = int(settings.archive.get("default_years", 4))
    p, usage = model.structured(ModelRequest(
        model=parse_model(settings), instructions=system_prompt(today, settings.start_date, default_years),
        question=f"Question: {question}", max_tokens=2000,
        effort=settings.answer.get("query_parse_effort", "low"),
        cache_instructions=settings.answer.get("cache_instructions", "short")), ParsedQuery)
    codes, unresolved = [], []
    for name in p.councils:
        gss = resolve_council(name)
        if gss is not None and an_area(question, gss, name):
            gss = None
        if gss is None:
            unresolved.append(name)
        elif gss not in codes:
            codes.append(gss)
    # a strategic authority the question names, where the model left it out: the confirming run of December 2026
    # read "How did London Assembly members vote on the Mayor's budget" with no council again, as the audit had, and
    # searched every council's budget. An authority is named by its own name, initials or alias, so the rules
    # read it for certain. Its area's name alone ("Greater Manchester councils") and a council's name ("followed
    # Birmingham's example") are left to the model.
    for gss, words in councils_in(question) + councils_written_small(question):
        c = councils()[gss]
        if gss not in codes and c.is_authority and _key(words) != _key(c.short_name):
            codes.append(gss)
    # the mayor's published decisions only where the question asks for decisions: the audit and the confirming run
    # both read "What has the West Yorkshire mayor decided about mass transit?" as them, against the instructions,
    # and found nothing, as most of what a mayor decides is in the authority's meetings
    kinds = [k for k in p.kinds if k != "mayor" or _DECISIONS.search(question)]
    regions = [r for r in dict.fromkeys(region_code(n) for n in p.regions) if r]
    date_to = _iso(p.date_to)
    plan = QueryPlan(
        question=question, search_text=p.search_text.strip() or question,
        filters=Filters(date_from=_iso(p.date_from), date_to=None if date_to and date_to >= today else date_to,
                        councils=codes, nations=list(p.nations), regions=[] if codes else regions,
                        council_types=list(p.council_types),
                        kinds=kinds, control=list(p.control), parties=list(p.parties)),
        wants_votes=p.wants_votes, interpretation=p.interpretation, parser="model", group_by=p.group_by,
        unresolved_councils=unresolved, out_of_scope=not p.in_scope)
    return plan, usage


def plan_json(plan: QueryPlan) -> str:
    return json.dumps(plan.to_dict(), default=str)
