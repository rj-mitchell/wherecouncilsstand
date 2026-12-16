"""Named votes set out as the City of London's Court of Common Council records a division.

The minutes give each side under its own heading with its count, the members by surname and initials, the Aldermen
and the Commoners apart, then the side's tellers; a sentence after them may name those who abstained:

    A Division being demanded and granted, there appeared:-
    For the Affirmative – 56
    Aldermen
    Edhem, Prof. E.  Hailes, T.R.  Gowman, A.J., Sheriff ...
    Commoners
    Ameer, R.B.  Moss, A.M., Deputy  Ingham Clark, J., Deputy ...
    Tellers for the affirmative – ...
    For the Negative – 18
    ...
    Abstentions were recorded from Alderman David Graves, Deputy Brian Mooney, and James Tumbridge.
    Upon the results of the Division being announced, the Lord Mayor declared the Motion to be carried.

The general reader (``votes.parse``) finds no heading there, and would split "Surname, Initials" at its commas.
Each entry here starts at a surname followed by a comma; the initials, or a title and a first name ("Sir Roger",
"Baroness Patricia"), follow it, and what comes after them (honours, "Deputy", "Sheriff") is not part of the name.
The columns of the printed list come apart in the text, so a name can lose its comma or run into the next; a
division is kept only where both sides are read and each side's count is the number of names read for it, and
nothing in it is read otherwise (decision 68). The names are written forename first ("J.D. Absalom"), as
``votes.line_lists`` writes "Gibson, E.", and matched to the members on the meeting's record.
"""

from __future__ import annotations

import re

from councils.parse.clean import clip
from councils.parse.votes import Matcher, Member, Vote, _outcome, _question, flatten

DIVISION_COUNTS = "a division whose names don’t add up to the count printed for a side"
DIVISION_ONE_SIDE = "a division with one side read, and not the other"

# "For the Affirmative – 56", "For the\nNegative - 18", "For the Affirmative 31" (2019)
_SIDE = re.compile(r"\bfor\s+the\s+(?P<side>affirmative|negative)\s*(?:[-–—:]\s*)?(?P<n>\d{1,3})\b\s*(?::-|:|-(?!\d))?",
                   re.I)
# where a side's list ends: its tellers, the next side, or a sentence that isn't a name
_APPEARED = re.compile(r"\bthere\s+appeared\s*(?::-|:|-)?\s*", re.I)
_LIST_END = re.compile(r"\btellers?\s+for\s+the\b|\bfor\s+the\s+(?:affirmative|negative)\s*(?:[-–—:]\s*)?\d"
                       r"|\babstentions?\s+(?:was|were)\s+recorded\b|\ban\s+abstention\s+was\s+recorded\b"
                       r"|\babstentions?\s*[-–—:]\s*\d|\bupon\s+the\s+results?\b|\bwhereupon\b|\bresolved\b", re.I)
# those who abstained as a list of their own with its count, after the last side (2024 on): "Abstentions – 2 ALDERMEN
# King, E.A. ..."
_ABSTENTIONS = re.compile(r"\babstentions?\s*[-–—:]\s*(?P<n>\d{1,3})\b\s*(?::-|:)?", re.I)
# the most a side's list runs to where nothing ends it: 125 members, as the minutes write them
_LONGEST = 5000
_GROUP = re.compile(r"\b(?:ALDERMEN|Aldermen|COMMONERS|Commoners)\b")
# words before a first name, and words that are never a surname before a comma ("Fredericks, Ms, M.B.")
_TITLE = r"(?:Sir|Dame|Prof|Professor|Dr|Revd|Rev|Ms|Mrs|Mr|Miss|Baroness|Lady|Lord)\.?"
_NOT_SURNAME = r"(?:Sir|Dame|Prof|Professor|Dr|Revd|Rev|Ms|Mrs|Mr|Miss|Baroness|Lady|Deputy|Sheriff|Alderman|Hon)"
# honours that are never initials: "Scotland, Baroness Patricia, Q.C." is one entry, not "Patricia" a second
_HONOUR_AFTER_COMMA = r"(?:Q\.?C|K\.?C|O\.?B\.?E|M\.?B\.?E|C\.?B\.?E|D\.?B\.?E)\.?(?![A-Za-z])"
_ENTRY = re.compile(
    # not a first name after a title ("Gifford, Sir Roger Graves, D.A.": Roger is Sir Roger Gifford's)
    r"(?<!\bSir )(?<!\bDame )(?<!\bBaroness )(?<!\bLady )(?<!\bProf\. )(?<!\bProf )(?<!\bProfessor )"
    rf"(?<![\w.'’-])(?P<surname>(?:(?:de|du|van|von|le|la|di)\s+)?(?!{_NOT_SURNAME}\s*,)[A-Z](?:[a-z]|['’][A-Z])[\w'’-]*)"
    rf"\s*,\s*(?!{_HONOUR_AFTER_COMMA})(?=(?:{_TITLE}\s*,?\s*)?[A-Z])")
_INITIALS = re.compile(r"^(?:[A-Z](?:['’][A-Z])?\.?){1,5},?$")
_FORENAME = re.compile(r"^[A-Z][a-z][\w'’-]*,?$")
_ABSTAINED = re.compile(r"\b(?:abstentions?\s+(?:was|were)\s+recorded|an\s+abstention\s+was\s+recorded)\s+(?:from|by)\s+"
                        r"(?P<names>[^.]*(?:\.(?=\s*[A-Z]\w*,)[^.]*)*)\.", re.I)
_ROLE_BEFORE = re.compile(r"^(?:(?:the\s+)?(?:alderman|alderwoman|deputy|chief\s+commoner|sheriff)\s+)+", re.I)
_TELLERS = re.compile(r"\s*tellers?\s+for\s+the\s+\w+\s*[-–—:]*[^.]*?(?:\.(?=\s+[A-Z][a-z])|\.?$)", re.I)
# "The Rt Hon. The Lord Mayor, Alderman William Anthony Bowater Russell", "The Rt Hon the Baroness Patricia Scotland",
# "The Rt Hon. The Lady Mayor, Dame Susan Langley, DBE (Alderwoman)"
_STYLE = re.compile(r"^(?:the\s+)?(?:(?:right|rt\.?)\s+)?hon(?:ourable)?\.?\s+(?:the\s+)?(?:(?:lord|lady)\s+mayor\b\s*,?\s*)?", re.I)
_DECLARED = re.compile(r"[^.]*\bdeclared\s+(?:the\s+)?[^.]*\bto\s+(?:be|have\s+been)\s+\w+[^.]*", re.I)


def _member_name(name: str) -> str:
    """A member's name as the attendance gives it, without what the City adds to it: "Bronek Masojada (Alderman)",
    "John David Absalom, Deputy", "Alderwoman Dame Susan Langley, DBE", "The Rt Hon. The Lord Mayor, Alderman William Anthony Bowater Russell" -> the
    name alone."""
    out = _STYLE.sub("", re.sub(r"\s*\([^)]*\)", "", name).strip())
    out = _ROLE_BEFORE.sub("", _STYLE.sub("", out.split(",")[0].strip()))
    out = re.sub(r"\s+of\s+[A-Z][a-z]+$", "", out)            # "Baroness Patricia Scotland of Asthal"
    return re.sub(r"(?:\s+(?:DL|JP|CBE|OBE|MBE|BEM|DBE|KC|QC|MSc|MA))+$", "", out).strip()


def _surnames(members: list[Member]) -> dict[str, str]:
    """Each member's surname of two words, as they write it, by its words in lower case: "ingham clark" -> "Ingham
    Clark", "lloyd owen" -> "Lloyd-Owen"."""
    out = {}
    for m in members:
        words = _member_name(m.name).replace("-", " - ").split()
        if len(words) >= 3:
            tail = words[-3:] if words[-2] == "-" else words[-2:]
            out[" ".join(w for w in tail if w != "-").lower()] = "".join(
                w if w == "-" or n == 0 or tail[n - 1] == "-" else f" {w}" for n, w in enumerate(tail))
    return out


def _given(part: str) -> tuple[str, str]:
    """What follows an entry's surname: (its titles and initials or first name, the words left after them). "Prof.
    M.R., Sheriff" -> ("Prof. M.R.", ""); "J.A. Ingham" -> ("J.A.", "Ingham"); "Sir Roger" -> ("Sir Roger", "")."""
    words = part.replace(",", " , ").split()
    given: list[str] = []
    k = 0
    while k < len(words) and (words[k] == "," or re.fullmatch(_TITLE, words[k])):
        if words[k] != ",":
            given.append(words[k])
        k += 1
    titled = bool(given)
    initials = False
    while k < len(words) and _INITIALS.match(words[k]):
        given.append(words[k])
        initials = True
        k += 1
    if not initials and titled and k < len(words) and _FORENAME.match(words[k]):
        given.append(words[k].rstrip(","))      # "Sir Roger", "Baroness Patricia"
        k += 1
    rest = [w for w in words[k:] if w != ","]
    left = rest[-1] if rest and _FORENAME.match(rest[-1]) and len(rest) == 1 else ""
    return " ".join(given), left


def names(segment: str, members: list[Member]) -> list[tuple[str, str]]:
    """The names in one side's list: (as written forename first, the same with a member's own spelling of a surname
    of two words, for matching)."""
    seg = _GROUP.sub(" ", flatten(segment))
    found = list(_ENTRY.finditer(seg))
    two = _surnames(members)
    out: list[tuple[str, str]] = []
    carried = ""        # a word left after the last entry's initials, that may begin this entry's surname
    for k, m in enumerate(found):
        end = found[k + 1].start() if k + 1 < len(found) else len(seg)
        given, left = _given(seg[m.end():end])
        surname, spelt = m.group("surname"), m.group("surname")
        if carried and (joined := f"{carried} {surname}").lower() in two:
            surname, spelt = joined, two[joined.lower()]         # "J.A. Ingham" / "Clark, J." -> Ingham Clark
            out[-1] = (out[-1][0].removesuffix(f" {carried}"), out[-1][1].removesuffix(f" {carried}"))
        elif surname.lower() in two:
            spelt = two[surname.lower()]                           # "Lloyd-Owen" as the member writes it
        out.append((f"{given} {surname}".strip(), f"{given} {spelt}".strip()))
        carried = left
    return out


def _side_list(flat: str, at: int) -> tuple[re.Match | None, int]:
    """The side heading at ``at`` (spaces allowed before it), and where its list ends."""
    h = _SIDE.match(flat, at) or _ABSTENTIONS.match(flat, at)
    if not h:
        return None, at
    stop = _LIST_END.search(flat, h.end(), h.end() + _LONGEST)
    return h, stop.start() if stop else min(len(flat), h.end() + _LONGEST)


def _past_tellers(flat: str, at: int) -> int:
    """Where the sentence naming a side's tellers ends, if one starts at ``at``; else ``at``."""
    t = _TELLERS.match(flat, at)
    return t.end() if t else at


def _flat_map(text: str) -> tuple[str, list[int]]:
    """``flatten(text)``, and for each of its characters where it is in ``text``."""
    chars: list[str] = []
    where: list[int] = []
    for n, c in enumerate(text):
        if c.isspace():
            if chars and chars[-1] != " ":
                chars.append(" ")
                where.append(n)
            continue
        chars.append("'" if c == "’" else c)
        where.append(n)
    while chars and chars[-1] == " ":
        chars.pop()
        where.pop()
    return "".join(chars), where


def found_in(text: str) -> bool:
    """Whether an item's minutes may hold a division set out so: a side's heading with its count."""
    return bool(_SIDE.search(text))


def read(text: str, members: list[Member], refused: list[str],
         pool: list[Member] | None = None) -> tuple[list[Vote], str]:
    """Each division in one item's minutes, and the text with the divisions taken out (so that the general reader
    doesn't read them again). ``members`` are those present at the meeting, ``pool`` the members to match a name to
    where none of them fits (the council's members in the year around the meeting). A division left out, because a
    side is missing or its count isn't the number of names read, is counted in ``refused``."""
    if not found_in(text):
        return [], text
    flat, where = _flat_map(text)
    known = members + [m for m in pool or [] if m.member_id not in {x.member_id for x in members}]
    matcher = Matcher([Member(m.member_id, _member_name(m.name), m.role) for m in members])
    wider = Matcher([Member(m.member_id, _member_name(m.name), m.role) for m in known])
    out: list[Vote] = []
    block = 0
    spans: list[tuple[int, int]] = []
    for h in _SIDE.finditer(flat):
        if spans and h.start() < spans[-1][1] or h.group("side").lower() != "affirmative":
            continue
        first, stop = _side_list(flat, h.start())
        # names a PDF's text puts before the first heading, after "there appeared:-", are the first side's: the
        # printed columns come out of a PDF in another order (the Court's minutes as documents, 2021 on)
        lead = _APPEARED.search(flat, max(0, h.start() - 3000), h.start())
        while lead and (later := _APPEARED.search(flat, lead.end(), h.start())):
            lead = later
        before = flat[lead.end():h.start()] if lead and _ENTRY.match(flat, lead.end()) else ""
        sides = [("for", first, stop)]
        end = _past_tellers(flat, stop)
        # the negative side follows the tellers for the affirmative
        second, stop2 = _side_list(flat, end + 1 if flat[end:end + 1] == " " else end)
        if second and second.re is _SIDE and second.group("side").lower() == "negative":
            sides.append(("against", second, stop2))
            end = _past_tellers(flat, stop2)
            # those who abstained, as a list with its count
            third, stop3 = _side_list(flat, end + 1 if flat[end:end + 1] == " " else end)
            if third and third.re is _ABSTENTIONS:
                sides.append(("abstain", third, stop3))
                end = _past_tellers(flat, stop3)
        # ... and a sentence naming those who abstained may follow the last side's tellers
        abstained = _ABSTAINED.match(flat, end + 1 if flat[end:end + 1] == " " else end)
        if abstained:
            end = abstained.end()
        begin = lead.end() if before else h.start()
        spans.append((begin, end))
        if len(sides) < 2 or sides[1][0] != "against":
            refused.append(DIVISION_ONE_SIDE)
            block += 1
            continue
        read_sides: list[tuple[str, int | None, list[tuple[str, str]]]] = [
            (side, int(heading.group("n")), names((before if side == "for" else "") + " " + flat[heading.end():stop], known))
            for side, heading, stop in sides]
        if abstained:
            written = re.split(r",\s*(?:and\s+)?|\s+and\s+", abstained.group("names"))
            plain = [_ROLE_BEFORE.sub("", n.strip()) for n in written if n.strip()]
            read_sides.append(("abstain", None, [(n, n) for n in plain]))
        everyone = [n.lower() for _, _, ns in read_sides for n, _ in ns]
        if any(n is not None and n != len(ns) for _, n, ns in read_sides) or len(set(everyone)) < len(everyone):
            refused.append(DIVISION_COUNTS)
            block += 1
            continue
        declared = _DECLARED.match(flat, end)
        result = declared.group(0) if declared else ""
        excerpt = clip(flat, begin - 150, end + len(result) + 2, 1500)
        for side, _, ns in read_sides:
            for written, spelt in ns:
                member_id = matcher.match(spelt) or (wider.match(spelt) if pool else "")
                out.append(Vote(block, side, written, member_id, _outcome(result), _question(result), excerpt))
        block += 1
    # the divisions taken out of the item's text, its lines kept elsewhere
    for a, b in reversed(spans):
        lo, hi = where[a], where[b - 1] + 1 if b > a else where[a]
        text = text[:lo] + "\n" + text[hi:]
    return out, text
