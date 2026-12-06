"""Strategic authorities' members (decision 20): who each attendee is, their party on the date, and whose names are
shown.

A board's or committee's attendance in Modern.gov lists each member with their role, their party as the authority
recorded it, and the body they represent ("Bradford Council", "Tameside MBC", "West Yorkshire Business Board").
Each member is classed as:

* **the mayor**: the mayor in office on the date (data_static/mayors.csv), with the party they were elected for;
* **constituent** or **non-constituent member**: a councillor representing one of the authority's constituent or
  non-constituent councils on the date (authority_councils.csv), or any other council (non-constituent);
* **substitute**: a councillor attending, or listed, in a member's place;
* **co-opted member**: a councillor co-opted to the committee;
* **London Assembly member** (the Greater London Authority only): every member listed at its meetings other than the
  Mayor. Assembly Members are elected, so they are named, as councillors are, with the party the GLA records;
* **appointed member who isn't a councillor**: anyone else listed as a member (a business board's chair, an independent
  person). Decision 9 names only councillors, so their name is replaced with "[name removed]", their member id is left
  out, and their name is removed from the meeting's minutes too.

Officers, staff, guests and members of the public in the list aren't stored, as for councils.

A councillor's party is taken from **their home council's record** on the date where the site has it: the councillor
listed at that council's meetings within a year of the date whose first initial and surname match, if exactly one
does. Otherwise it is the authority's own record ("party_source" says which), which can lag a change of party.
"""

from __future__ import annotations

import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from councils import store
from councils.parse import parties
from councils.parse.redact import REMOVED
from councils.parse.votes import _surname_keys
from councils.reference import lists, people
from councils.registry import Council, councils, mayor_on, mayors_of, members_of

# roles of people in the list who aren't members (as extract.NOT_MEMBERS, without co-opted and independent members,
# who are members of an authority's committees)
NOT_MEMBERS = re.compile(r"officer|public|guest|invitee|observer|secretary|clerk|administrator|staff|witness|speaker"
                         r"|representative|in attendance|spare|church", re.I)
# "Councillor" as sites write it, slips included ("Coucillor", "Counciilor", "Counciillor": Rhondda Cynon Taf's site)
_CLLR = r"(?:cou?n?c[il]{2,5}or|cllr\.?|cynghorydd|cyng\.?)"
COUNCILLOR = re.compile(rf"^\s*(?:the\s+)?(?:(?:deputy|city|county|lord|elected)\s+)*(?:{_CLLR}|mayor)\b", re.I)
_TITLES = re.compile(rf"^\s*(?:(?:GM|the|deputy|city|county|elected|lord)\s+)*(?:mayor|{_CLLR})\s+", re.I)
# "cyngor" (and "sir", county): a council under its Welsh name, "Cyngor Gwynedd"; "cbc": county borough council
_BODY_WORDS = re.compile(r"\b(?:the|council|councils|city|county|borough|district|metropolitan|mbc|mdc|cbc|cc|bc|dc|"
                         r"of|and|unitary|authority|cyngor|sir)\b")
# a post that marks an officer listed among the members (Powys's site lists a chief executive as a committee member)
_OFFICER_POST = re.compile(r"\b(?:chief executive|prif weithredwr|head of|director|solicitor|monitoring officer|"
                           r"section 151|officer|manager|clerk)\b", re.I)
# "Davies, Bryan - (Ceredigion County Council)", "Berriman, Jake": surname first, as Powys's site lists members
_SURNAME_FIRST = re.compile(r"^\s*([^\W\d_][\w'’-]*(?:\s[^\W\d_][\w'’-]*)?),\s*([^,()]+?)\s*(?:-\s*\(.*\)\s*)?$")

ROLE_LABELS = {"mayor": "Mayor", "constituent": "Constituent member", "non_constituent": "Non-constituent member",
               "substitute": "Substitute", "co_opted": "Co-opted member",
               "assembly_member": "London Assembly member", "appointed": "Appointed member (not a councillor)"}

GLA = "E12000007"


def bare_name(name: str) -> str:
    """"GM Mayor Andy Burnham" -> "Andy Burnham"; "Councillor Susan Hinchcliffe" -> "Susan Hinchcliffe"."""
    return _TITLES.sub("", name).strip()


def _body_key(text: str) -> str:
    text = re.sub(r"\([^)]*\)", " ", text)                 # "Caerphilly (Deputy Member)"
    t = re.sub(r"[^a-z ]", " ", text.lower().replace("&", " and ").replace("-", " "))
    return " ".join(_BODY_WORDS.sub(" ", t).split())


def assembly_name(name: str) -> str:
    """A London Assembly member's name without the letters after it or a peer's territorial designation: "Hina Bokhari
    OBE AM" -> "Hina Bokhari"; "Baron Duvall of Woolwich, in the Royal Borough of Greenwich AM" -> "Lord Duvall"."""
    name = re.sub(r"(?:,\s+in the\b.*?)?(?:\s+(?:AM|OBE|MBE|CBE|KBE|DBE|JP))+\s*$", "", name.strip())
    # a peer by the name the minutes use: "Baron Duvall of Woolwich" -> "Lord Duvall"
    return re.sub(r"^(?:Baron|Lord)\s+([\w'-]+)\s+of\b.*$", r"Lord \1", name)


def home_council(representing: str, authority: str, d: date | None = None) -> str:
    """The GSS code of the council a member represents, from the body the attendance names: the authority's own
    councils first, then any council whose name matches exactly one; "" if none does."""
    key = _body_key(representing)
    if not key:
        return ""
    own = [m.council for m in members_of(authority) if (d is None or ((m.start is None or m.start <= d)
                                                                      and (m.end is None or d < m.end)))]
    for gss in own:
        c = councils().get(gss)
        if c and key in (_body_key(c.short_name), _body_key(c.name)):
            return gss
    hits = [c.gss for c in councils().values() if not c.is_authority
            and key in (_body_key(c.short_name), _body_key(c.name))]
    return hits[0] if len(hits) == 1 else ""


@lru_cache(maxsize=64)
def _home_people(root: str, gss: str, stamp: float) -> people.Council | None:
    att = store.parquet.read(Path(root), "attendance", gss)
    meetings = store.parquet.read(Path(root), "meetings", gss)
    return people.build(att, meetings).get(gss)


def home_party(root: Path, home: str, name: str, d: date) -> str:
    """The member's party on the date at their home council, from its stored attendance; "" if the site doesn't hold
    the council (or it is withheld), or no councillor, or more than one, there has the same first initial and surname
    within a year of the date."""
    c = councils().get(home)
    p = store.parquet.path(root, "attendance", home)
    if c is None or c.withheld or not p.exists():
        return ""
    who = _home_people(str(root), home, p.stat().st_mtime)
    if who is None:
        return ""
    key = _surname_keys(bare_name(name))[1]
    hits = [mid for mid, nm in people.recent(who, d, 366) if _surname_keys(_person(nm))[1] == key]
    return who.party_on(hits[0], d) if len(hits) == 1 else ""


def _person(name: str) -> str:
    """A name without an office written after it: "Chris Cooke - Elected Mayor" -> "Chris Cooke" (Middlesbrough)."""
    return re.split(r"\s+[-–]\s+", name.strip(), maxsplit=1)[0]


def find_member(root: Path, authority: str, name: str, d: date) -> tuple[str, str, str] | None:
    """For minutes that name a member without the council they represent ("Councillors Handley, Ross", "Cllr M
    Fryer"): (council GSS, member id, full name) of the one councillor at the authority's member councils, recorded
    at their meetings within a year of the date, with that surname and, where the minutes give one, that first name or
    initial. None if the site holds none of those councils, or no councillor fits, or more than one does."""
    words = [w for w in re.sub(r"[^\w' -]", " ", _HONOURS_AND_TITLES.sub(" ", bare_name(_person(name)))).split() if w]
    if not words:
        return None
    surname, given = words[-1].lower(), [w.lower() for w in words[:-1]]
    hits = []
    for m in members_of(authority):
        if (m.start and d < m.start) or (m.end and d >= m.end):
            continue
        c = councils().get(m.council)
        p = store.parquet.path(root, "attendance", m.council)
        if c is None or c.withheld or not p.exists():
            continue
        who = _home_people(str(root), m.council, p.stat().st_mtime)
        if who is None:
            continue
        for mid, nm in people.recent(who, d, 366):
            theirs = [w for w in re.sub(r"[^\w' -]", " ", _HONOURS_AND_TITLES.sub(" ", bare_name(_person(nm)))).split()
                      if w]
            if not theirs or theirs[-1].lower() != surname:
                continue
            if given and len(theirs) > 1:
                first = theirs[0].lower()
                if not (first == given[0] or (len(given[0]) == 1 and first[0] == given[0])):
                    continue
            hits.append((m.council, mid, " ".join(theirs)))
    return hits[0] if len({(g, mid) for g, mid, _ in hits}) == 1 else None


_HONOURS_AND_TITLES = re.compile(r"\b(?:(?-i:AM)|BEM|OBE|MBE|CBE|JP|DL|KC|QC|MP|Dr|Mr|Mrs|Ms|Miss|Cllrs?|Councill?ors?|"
                                 r"Mayor|Sir|Dame|Rev|Revd|Prof)\b\.?", re.I)


def _known_councillor(root: Path, held: lists.Lists | None, home: str, name: str, d: date) -> bool:
    """Whether the site knows this person as a councillor of their home council on the date: from that council's
    stored attendance, or from Open Council Data's list for the council year or the next (decision 37)."""
    if not home:
        return False
    c = councils().get(home)
    p = store.parquet.path(root, "attendance", home)
    if c is not None and not c.withheld and p.exists():
        who = _home_people(str(root), home, p.stat().st_mtime)
        key = _surname_keys(bare_name(name))[1]
        if who is not None and any(_surname_keys(_person(nm))[1] == key for _, nm in people.recent(who, d, 366)):
            return True
    year = lists.council_year(d)
    return bool(held) and any(held.find(home, bare_name(name), y) for y in (year, year + 1))


def _councillor_at_member_council(root: Path, held: lists.Lists | None, authority: str, name: str, d: date) -> str:
    """The one council of the authority's on the date that knows this person as a councillor then (its stored
    attendance, or Open Council Data's list), or "" if none does, or more than one."""
    hits = [m.council for m in members_of(authority) if (m.start is None or m.start <= d)
            and (m.end is None or d < m.end) and _known_councillor(root, held, m.council, name, d)]
    return hits[0] if len(hits) == 1 else ""


def classify(attendance: list[dict[str, Any]], authority: Council, root: Path, held: lists.Lists | None = None
             ) -> tuple[list[dict[str, Any]], list[str]]:
    """An authority meeting's attendance rows with each member's role and party (decision 20), and the names to
    remove from its minutes: those of appointed members who aren't councillors. Officers, staff and guests are left
    out. ``held``: Open Council Data's yearly lists, where the data folder has them, by which a joint committee's
    members are told from officers listed among them (decision 38)."""
    out, removed = [], []
    joint = authority.is_joint_committee
    # an authority on a council's site: a member listed with no body, and a party, is that council's own
    host = next((c.gss for c in councils().values() if not c.is_authority and c.modgov_url
                 and c.modgov_url == authority.modgov_url), "")
    for a in attendance:
        keyposts = a.pop("_keyposts", "")
        role = a.get("role") or ""
        if NOT_MEMBERS.search(role):
            continue
        d = a["date"]
        first_last = _SURNAME_FIRST.match(a.get("name") or "")
        if first_last and not COUNCILLOR.match(a["name"]):
            a["name"] = f"{first_last.group(2)} {first_last.group(1)}"
        name = a.get("name") or ""
        if _OFFICER_POST.search(keyposts) and not COUNCILLOR.match(name) and not (a.get("party_label") or "").strip():
            continue             # an officer listed as a member: not stored, as other staff aren't
        representing = a.get("representing") or ""
        mayor = mayor_on(authority.gss, d)
        surname = _surname_keys(mayor.name)[0] if mayor else ""
        is_mayor = bool(mayor) and not re.search(r"\bdeputy\b", f"{name} {role} {keyposts}", re.I) and \
            bool(surname) and _surname_keys(bare_name(name))[1] == _surname_keys(mayor.name)[1]
        home = "" if is_mayor else home_council(representing, authority.gss, d)
        label = a.get("party_label") or ""
        if joint and not home and not representing.strip() and label.strip():
            home = host          # the host council's own member: its site gives them no body (Powys's leader)
        if joint:
            # a joint committee's host sites list chief executives among the members, with the council they work for
            # (Ceredigion's, on Powys's site), so a council alone doesn't make a councillor: a councillor's title
            # does, or a party on the site (a national park's member who is one), or the home council's record or
            # Open Council Data's list for the year knowing them. Anyone else is counted, not named.
            councillor = bool(COUNCILLOR.match(name)) or bool(label.strip()) or \
                _known_councillor(root, held, home, name, d)
            home = home if councillor else ""
        else:
            councillor = not is_mayor and (bool(COUNCILLOR.match(name)) or bool(home))
            if not councillor and not is_mayor and bare_name(name):
                # no councillor's title and no council of theirs given: a councillor all the same if one of the
                # authority's councils knows them as one on the date (the second confirming run of December 2026:
                # decision 20 never meant to remove councillors' names)
                home = _councillor_at_member_council(root, held, authority.gss, name, d)
                councillor = bool(home)
        if is_mayor:
            a.update(member_role="mayor", party=mayor.party, party_source="as elected", home_gss="")
        elif authority.gss == GLA:
            # elected London Assembly members: named, with the GLA's own record of their party. Their constituency
            # codes ("E&H" is both Ealing and Hillingdon, and Enfield and Haringey) aren't kept.
            a.update(member_role="assembly_member", home_gss="", ward="", name=assembly_name(name),
                     party=parties.normalise(label, authority.gss), party_source="authority" if label else "")
        elif councillor:
            constituents = {m.council: m.role for m in members_of(authority.gss)}
            member_role = ("substitute" if re.search(r"substitute|reserve", role, re.I)
                           or re.search(r"deputy member", representing, re.I) else
                           "co_opted" if re.search(r"co-?opt", role, re.I) else
                           "constituent" if constituents.get(home) == "constituent" else "non_constituent")
            party = home_party(root, home, name, d) if home else ""
            a.update(member_role=member_role, home_gss=home,
                     party=party or parties.normalise(label, authority.gss),
                     party_source="home council" if party else ("authority" if label else ""))
        else:
            if bare_name(name):
                removed.append(bare_name(name))
            a.update(member_role="co_opted" if re.search(r"co-?opt", role, re.I) else "appointed", name=REMOVED,
                     member_id="", party="", party_label="", party_source="", home_gss="", ward="")
        out.append(a)
    return out, sorted(set(removed), key=len, reverse=True)


def not_named(removed: set[str] | list[str], attendance: list[dict[str, Any]], gss: str) -> list[str]:
    """The names taken out of all of an authority's minutes: the members who aren't councillors (``classify``), but
    not anyone its attendance lists name at another of its meetings, nor any of its mayors (decision 20 names them).
    The confirming run of December 2026 found Andy Burnham's name removed from Greater Manchester's minutes of 2022
    and 2023: he left office on 18 June 2026, and a meeting after that day listed him with no title, so he was taken
    for an appointed member and his name was removed from every meeting's minutes. Longest first."""
    def key(name: str) -> str:
        return " ".join(name.casefold().split())

    keep = {key(bare_name(a.get("name") or "")) for a in attendance if (a.get("name") or "") not in ("", REMOVED)}
    keep |= {key(m.name) for m in mayors_of(gss)}
    return sorted({n for n in removed if key(n) not in keep}, key=len, reverse=True)


def remove_names(text: str, names: list[str]) -> str:
    """Remove appointed members' names from minutes: "Mandy Rothwell", "Ms Rothwell", "M Rothwell"."""
    for full in names:
        words = full.split()
        if not words:
            continue
        surname = re.escape(words[-1])
        patterns = [r"\b" + r"\s+".join(re.escape(w) for w in words) + r"\b",
                    rf"\b(?:Mr|Mrs|Ms|Miss|Mx|Dr|Prof|Professor|Sir|Dame)\.?\s+(?:{re.escape(words[0])}\s+)?{surname}\b",
                    rf"\b{re.escape(words[0][0])}\.?\s+{surname}\b" if len(words) > 1 else None]
        for p in patterns:
            if p:
                text = re.sub(p, REMOVED, text)
    return text


def control_key(gss: str, d: date) -> str:
    """What stands for "control" at a strategic authority on a date (decision 19): "MAYOR:LAB" for a mayor of that
    party, or "SA:NONE" (no single party) where there is no mayor."""
    if gss in councils() and councils()[gss].is_joint_committee:
        return people.JOINT_COMMITTEE       # Wales's joint committees: their councils' leaders, no mayor (38)
    m = mayor_on(gss, d)
    return f"{people.MAYOR}{m.party}" if m else people.NO_SINGLE_PARTY
