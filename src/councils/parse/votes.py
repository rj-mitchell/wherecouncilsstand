"""Named (recorded) votes from minutes text.

Minutes record a named vote as a heading for each side followed by a list of names:

    In favour of the Motion: Councillors P Birkinshaw, Carr, Felton and Smith.
    Against the Motion: The Mayor (Councillor Markham), and Councillors Barnard, D Birkinshaw ...
    Abstentions: Councillor Lodge.

Each name is matched to the meeting's attendance, by surname, and by initial and surname where two members share a
surname. "The Mayor" or "The Chair" is the member recorded in that role. A name that matches no one, or more than one
member, is kept with an empty member id, so the vote can still be shown as the minutes give it.

Minutes read by OCR from a scanned document are read strictly (``parse(..., strict=True)``; decision 40): a letter
misread in a heading or a name must not put a councillor on the wrong side. A vote is then left out wherever a count
the minutes print differs from the names read, wherever words in a list of names were not read as a name, and
wherever unread words lie between one side's list and the next. extract.py then keeps the vote only if every name
is wholly a member's (``written_as``).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from councils.parse.clean import clip

log = logging.getLogger(__name__)
_OBJ = r"(?:original |substantive |amended |revised |above )?(?:motion|amendment|recommendations?|resolutions?|budget|proposals?|report|substantive motion|item|objection)"
_TRAIL = rf"(?:\s+(?:the\s+)?amendment\s+(?:\d{{1,2}}|[A-Z])\b|\s+the\s+(?:first|second|third|fourth|fifth|sixth|1st|2nd|3rd|4th|5th|6th)\s+amendment\b|\s+(?:the\s+)?{_OBJ}\s*\(\w{{1,3}}\)(?:\s*(?:,|and)\s*\(\w{{1,3}}\))*|\s+(?:the|this|that)\s+(?:(?!\b(?:are|were|was|is|be|been|recorded|follows|below|vot\w+|none|nil|abstain\w*|abstention\w*|absent|against|councill?ors?|cllrs?)\b)[^:;.()]){{1,90}}?(?=\s*:(?!\d))|\s+(?:on\s+|from\s+)?(?:the|this|that|these|those)\s+{_OBJ}(?:\s+(?:to|for|on|relating to|in respect of)\s[^:;.()]{{1,90}}?(?=\s*:))?)?(?:\s+as amended)?(?:\s*\(as (?:adjusted|amended)\))?(?:\s+below)?(?:,?\s+(?:being\s+)?present at the time of (?:the )?vot(?:e|ing))?(?:\s+were)?"
_COUNT = r"(?:\s*\(\s*\d+\s*(?:total|votes?|members)?\s*\))?(?:\s*[-–]?\s*\d+\s*(?:members|councillors|votes)?)?"
# "Those voting", "Members who voted", "Those Members voting" (Staffordshire)
_WHO = r"(?:(?:those\s+(?:members\s+|councillors\s+)?|members\s+|councillors\s+)(?:who\s+)?)?"
SIDES = {
    # "Those Members voting in support of the recommendations:" (Staffordshire): "in support" only after "voting"
    "for": rf"{_WHO}(?:(?:votes?\s+|voting\s+|voted\s+)?(?:in\s+favour(?:\s+of)?|for)|(?:voting|voted)\s+in\s+support"
           rf"(?:\s+of)?){_TRAIL}{_COUNT}",
    "against": rf"{_WHO}(?:votes?\s+|voting\s+|voted\s+)?(?:against|againt){_TRAIL}{_COUNT}",
    "abstain": rf"{_WHO}(?:voting\s+to\s+)?(?:abstentions?|abtentions?|absentions?|abstenions?|abstensions?|abstained|abstaining|abstain|abstained from voting)(?:\s+(?:from|on)\s+(?:the\s+vote|voting))?{_TRAIL}{_COUNT}",
    # not a side: ends the list before it ("Not voting: Councillors Bailey ..."; "Absent: ...")
    "none": rf"{_WHO}(?:(?:present\s+)?not\s+voting|did\s+not\s+vote|absent|not\s+present)(?:\s+(?:from|in)\s+the\s+(?:vote|meeting|chamber|room))?{_COUNT}",
}
HEADING = re.compile(
    # a heading ends with a colon or dash, or runs straight into "Councillors ..."
    "|".join(rf"(?P<{side}>(?<![\w-]){pattern}(?:\s*(?::-|:|–(?!\d)|—|-(?!\d))\s*|\.?\s+(?=councill?ors?\b|cllrs?\b|alderm[ae]n\b)|(?<=\))\s*\.?(?:\s+|$)"
             rf"|(?:(?<=(?-i:Abstentions))|(?<=(?-i:Abstention))|(?<=(?-i:Abstenions))|(?<=(?-i:Against)))\s+(?=(?-i:[A-Z][a-z]))"
             rf"|\s+(?=(?:none|nil)\b)))"
             for side, pattern in SIDES.items()),
    re.I,
)
# Where a list of names ends: the end of a sentence followed by something that isn't a name.
_STOP = re.compile(
    r"\.\s+(?=[(\d])|^\s*(?=(?:motion|amendment|recommendations?|proposals?|objection)s? (?:was |were )?(?:carried|lost|fell|defeated|agreed)\b)"
    r"|(?:\.\s+|\s+)(?=(?:upon|on being|the (?:motion|amendment|original|substantive|recommendations?|mayor declared|chair declared)"
    r"|resolved|it was|accordingly|there (?:were|was)|therefore|this was|having|following|in accordance|councillor \w+ (?:then|moved|asked|requested|abstained|voted)"
    r"|the (?:(?:lord|deputy|civic) )*mayor (?:abstained|did|announced|ruled|then|voted)"
    r"|the (?:vote|result|following|council|meeting|lord mayor|chair(?:man)?|leader|amended|recommendations)\b|one abstention|decisions?:"
    r"|a recorded vote|a named vote|\(\w\)\s|\d+\.\s"
    r"|(?:motion|amendment|recommendations?|proposals?|objection)s? (?:was |were )?(?:carried|lost|fell|defeated|agreed)\b"
    r"|total (?:equals|votes|number)\b))"
    # a new sentence that isn't a name: "Councillor Gill. The proposed motion therefore FELL."
    r"|(?<=\w\w)(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bDr)(?<!\bSt)\.\s+(?=(?-i:[A-Z][a-z]+\s+(?!and\b)[a-z]))",
    re.I,
)
_OUTCOME = re.compile(r"\b(carried|lost|defeated|fell|was not carried|not carried|agreed|approved|rejected)\b", re.I)
_HONOURS = re.compile(r"\b(?:(?-i:AM)|BEM|OBE|MBE|CBE|JP|J\.P|DL|KC|QC|MP|MSc|BSc|BA|MA|PhD|FRSA|Dr|Mr|Mrs|Ms|Miss|Cllr|Cllrs|"
                      r"Councill?ors?|Cynghorydd|Cynghorwyr|Alderm[ae]n|Ald|Sir|Dame|Rev|Revd|Prof)\b\.?", re.I)
_ROLE = re.compile(r"\b(?:the\s+|elected\s+)(?:(?:civic|lord|deputy|worshipful(?:\s+the)?)\s+)*(mayor|chair(?:man|woman|person)?|presiding member|vice[- ]chair)\b", re.I)
# "the Deputy Mayor, Councillor Ed Foley"; "His Worshipful the Mayor Councillor Salim Chowdhury" -> one name
_ROLE_THEN_NAME = re.compile(
    r"\b(?i:(?:(?:his|her)\s+)?(?:worshipful\s+)?(the\s+(?:(?:civic|lord|deputy|worshipful(?:\s+the)?)\s+)*"
    r"(?:mayor|chair(?:man|woman|person)?)(?:\s+of\s+(?:the\s+)?council)?)),?\s+(?i:councill?or|cllr)\.?\s+((?:[A-Z][\w'.-]*\s+){0,3}?[A-Z][\w'-]+)"
    r"(?=\s*(?:,|;|\band\b|&|\(|\.|$))")
# "the Mayor of Doncaster, Ros Jones": an elected mayor, who isn't a councillor
_ELECTED_MAYOR = re.compile(r"\b(?i:(the\s+mayor\s+of\s+[a-z]+(?:\s+[a-z]+)?)),\s+([A-Z][a-z'-]+\s+[A-Z][\w'-]+)"
                            r"(?=\s*(?:,|;|\band\b|&|\.|$))")
_NONE = re.compile(r"^(?:none|nil|no members?|no councillors?|0|-)$", re.I)
_ANNOUNCED = re.compile(r"recorded vote|named vote|roll[- ]call|recorded as follows|voting (?:was|were) as follows|"
                        r"votes? (?:was|were) (?:cast|recorded) as follows|voted as follows", re.I)
_PARTICLES = {"de", "da", "van", "von", "der", "le", "la", "du", "di", "del", "st", "o", "mc", "mac"}


def looks_like_name(text: str) -> bool:
    """"P Birkinshaw", "Andrews BEM", "The Mayor (Councillor Markham)", not "Voluntary Controlled nursery schools"."""
    inner = re.search(r"\(([^)]*)\)", text)
    if inner and _ROLE.search(text[:inner.start()]):
        text = inner.group(1)                       # "The Deputy Lord Mayor (Councillor Jayne Dunn)"
    words = re.sub(r"[()]", " ", text).replace("'", "").split()
    if not words or len(words) > 5:
        return False
    if words[-1].lower() in _NOT_NAME_ENDINGS and not (len(words[-1]) == 1 and words[-1].isupper()):
        return False                                # ... but "Williams A" is a name written surname first
    return all(w[0].isupper() or w.lower() in _PARTICLES or w.lower() in ("the", "councillor", "cllr")
               for w in words)


_NOT_NAME_ENDINGS = {"the", "one", "members", "councillors", "following", "under", "resolved", "motion", "amendment",
                     "a", "an", "of", "to", "and", "votes", "vote"}


@dataclass(frozen=True)
class Member:
    member_id: str
    name: str          # as the attendance records it: "Councillor Dave Leech"
    role: str          # "Mayor", "Chair", "Committee Member"


@dataclass(frozen=True)
class Vote:
    block: int         # which named vote in the text (0, 1, ...)
    side: str          # "for", "against", "abstain"
    name: str          # as written in the minutes
    member_id: str     # "" if not matched
    outcome: str       # "carried", "lost" or ""
    question: str      # "motion", "amendment", ... where the heading says
    excerpt: str


def flatten(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("’", "'")).strip()


def _surname_keys(name: str) -> tuple[str, str]:
    """("leech", "d leech") for "Councillor Dave Leech"."""
    words = [w for w in re.sub(r"[^\w' -]", " ", _HONOURS.sub(" ", name)).split() if w]
    if not words:
        return "", ""
    surname = words[-1].lower()
    first = words[0][0].lower() if len(words) > 1 else ""
    return surname, f"{first} {surname}".strip()


def _role_key(role: str) -> str:
    """"The Worshipful the Lord Mayor", "Lord Mayor" -> "mayor"; "Chairman of the Council" -> "chair of council"."""
    words = re.sub(r"\b(?:chair(?:man|woman|person))\b", "chair", role.lower()).replace("-", " ").split()
    return " ".join(w for w in words if w not in {"the", "his", "her", "worshipful", "civic", "lord", "elected", "of"})


class Matcher:
    def __init__(self, members: list[Member]):
        self.members = members
        self.by_surname: dict[str, list[Member]] = {}
        self.by_initial: dict[str, list[Member]] = {}
        self.by_full: dict[str, Member] = {}
        for m in members:
            s, i = _surname_keys(m.name)
            self.by_surname.setdefault(s, []).append(m)
            self.by_initial.setdefault(i, []).append(m)
            full = " ".join(_HONOURS.sub(" ", m.name).split()).lower()
            self.by_full[full] = m
            # double-barrelled or two-word surnames: "Lowe-Flello", "Ann de Vere" -> also index the last two words
            words = full.split()
            if len(words) >= 3:
                self.by_surname.setdefault(" ".join(words[-2:]), []).append(m)

    def match(self, written: str) -> str:
        w = written.strip()
        role = _ROLE.search(w)
        w = re.sub(r"\s*\((?:the\s+)?(?:(?:lord|deputy|civic)\s+)*(?:mayor|chair\w*)\)\s*$", "", w, flags=re.I) \
            if not _ROLE.search(w.split("(")[0]) else w   # "Roy Emmett (Mayor)" -> "Roy Emmett"
        w = re.sub(r"^([A-Z][\w'-]+)\s+([A-Z])\.?$", r"\2 \1", w)    # "Barratt R" -> "R Barratt"
        inner = re.search(r"\(([^)]*)\)", w)
        rest = _HONOURS.sub(" ", w[:role.start()] + w[role.end():]).strip(" ,") if role else ""
        if inner and re.search(r"[A-Z]", inner.group(1)):
            w = inner.group(1)                      # "The Mayor (Councillor Markham)" -> "Councillor Markham"
        elif role and re.search(r"[A-Z]", rest):
            w = rest                                # "The Lord Mayor Shabir Hussain" -> "Shabir Hussain"
        elif role:
            want = _role_key(role.group(0))
            hits = [m for m in self.members if _role_key(m.role).startswith(want)
                    and ("deputy" in want) == ("deputy" in m.role.lower())
                    and ("vice" in want) == ("vice" in m.role.lower())]
            return hits[0].member_id if len(hits) == 1 else ""
        clean = " ".join(_HONOURS.sub(" ", w).split()).lower()
        if clean in self.by_full:
            return self.by_full[clean].member_id
        words = clean.split()
        if not words:
            return ""
        surname = words[-1]
        two = " ".join(words[-2:])
        if len(words) >= 2 and two in self.by_surname and len(self.by_surname[two]) == 1:
            return self.by_surname[two][0].member_id
        if len(words) >= 2 and len(words[0]) <= 2:  # "P Birkinshaw", "A. Cave"
            hits = self.by_initial.get(f"{words[0][0]} {surname}", [])
            if len(hits) == 1:
                return hits[0].member_id
            if not hits and self.by_surname.get(surname):
                return ""                           # "K Berberi" when the only Berberi listed is Mark
        if len(words) >= 2:  # "Peter Birkinshaw"
            hits = [m for m in self.by_surname.get(surname, []) if _surname_keys(m.name)[1] == f"{words[0][0]} {surname}"]
            if len(hits) == 1:
                return hits[0].member_id
        hits = self.by_surname.get(surname, [])
        if len(hits) == 1:
            return hits[0].member_id
        # surname first, with no comma ("Adams Christine", "Islam Mohammed Nazrul": Oldham's tables): only a member's
        # whole name, word for word, so that a first name is never taken for someone's surname
        if len(words) >= 2 and all(len(x) > 1 for x in words):
            turned = " ".join(words[1:] + words[:1])
            if turned in self.by_full:
                return self.by_full[turned].member_id
        return ""


_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")
# words of a role or a title, which go with a member's name without being part of it: "The Deputy Lord Mayor
# (Councillor Dunn)", "Bailie MacLeod", "the Depute Provost"
_ROLE_WORDS = {"the", "his", "her", "worshipful", "civic", "lord", "lady", "deputy", "depute", "elected", "mayor",
               "provost", "bailie", "convener", "chair", "chairman", "chairwoman", "chairperson", "vice", "presiding",
               "member", "of", "council", "hon", "honorary", "baroness"}


def _name_words(name: str) -> list[str]:
    """The words of a name, lower case, without titles and letters after it; a double-barrelled name as its parts."""
    return [w for word in _WORD.findall(_HONOURS.sub(" ", name.replace("’", "'")))
            for w in word.lower().strip("'-").split("-") if w]


def written_as(written: str, member: Member) -> bool:
    """Whether a name as written is wholly the member's: each word of it is one of their names, or one of their
    first names cut short or written out ("Rob" for Robert). "Agalnst Dyer" is not Councillor Dan Dyer, though the
    surname is theirs: a word was read with the name that isn't part of it. For names read by OCR (decision 40),
    where ``Matcher.match``, which goes by the surname, would put a misread heading's member on the side before it.
    Initials are left to the matcher, which has already compared them."""
    inner = re.search(r"\(([^)]*[A-Za-z][^)]*)\)", written)
    if inner and _ROLE.search(written[:inner.start()]):
        written = inner.group(1)                    # "the Mayor of Doncaster (Ros Jones)": the name is in the brackets
    theirs = _name_words(member.name)
    for w in _name_words(written):
        if len(w) == 1 or w in _ROLE_WORDS or w in theirs:
            continue
        if any(t.startswith(w) or (len(t) >= 3 and w.startswith(t)) for t in theirs[:-1]):
            continue
        return False
    return True


# words in or beside a list of names that are no part of a name: those that go with a count, lead into a heading
# ("The following members voted against"), or stand for a member by their role
_NOT_NAMES = _ROLE_WORDS | {"and", "none", "nil", "no", "total", "totals", "votes", "vote", "voting", "voted",
                            "members", "councillors", "cllrs", "namely", "with", "to", "by", "following", "those",
                            "who", "were", "was", "there"}


def _unread(raw: str, names: list[str]) -> tuple[list[str], list[str]]:
    """The words of a list that are in none of the names read from it: those among the names, and those after the
    last of them. For text read by OCR: "Carter Agalnst the motion Dyer, Ellis" under "For" gives only "Ellis" as a
    name, and the words left among the names show that the list was not read as it was written. Words after the
    last name are the text the list ran on into, which is no fault unless another side of the same vote follows."""
    read = {w for n in names for w in _name_words(n)}
    words = _name_words(raw)
    last = max((i for i, w in enumerate(words) if w in read), default=-1)
    return ([w for w in words[:last] if w not in read and w not in _NOT_NAMES],
            [w for w in words[last + 1:] if w not in _NOT_NAMES])


def _between(flat: str, start: int, end: int, heads: list) -> list[str]:
    """The words between one side's list and the next side of the same vote, but for headings that give only a
    count ("Those voting FOR – 2"), a list that is no side ("Absent: Councillors Gill and Kohler.") and the letters
    of a numbered list ("(b)")."""
    kept, at = [], start
    inside = [h for h in heads if start <= h.start() and h.end() <= end]
    for n, h in enumerate(inside):
        kept.append(flat[at:max(at, h.start())])
        at = max(at, h.end())
        if h.lastgroup == "none":
            at = inside[n + 1].start() if n + 1 < len(inside) else end
    kept.append(flat[at:end])
    return [w for w in _name_words(" ".join(kept)) if w not in _NOT_NAMES and not re.fullmatch(r"[a-z]|[ivx]+", w)]


def _unrun(part: str) -> list[str]:
    """Names set out in columns lose their separators: "Bagshaw Mann P Innes Mannion-Brunt" -> one name per surname,
    keeping a single initial with the surname after it."""
    words = part.split()
    out, i = [], 0
    while i < len(words):
        if len(words[i].rstrip(".")) == 1 and i + 1 < len(words):
            out.append(f"{words[i].rstrip('.')} {words[i + 1]}")
            i += 2
        else:
            out.append(words[i])
            i += 1
    return out


_SENTENCE_END = re.compile(r"(?<=\w\w)(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bDr)(?<!\bSt)(?<!\bCllr)\.\)?\s")


_LIST_HEADING = re.compile(r"(?:total|totals|none|nil|for|against|abstain\w*|absent|apologies|carried|lost|motion|"
                           r"amendment|resolved|note|the|voting|votes?)\b", re.I)


def split_names(segment: str) -> list[str]:
    """"The Mayor (Councillor Markham), and Councillors Barnard, D Birkinshaw and Smith." -> names."""
    s = re.sub(r"\s*[(\[]\s*\d+\s*(?:votes?|members?|total)?\s*[)\]]", " ", segment, flags=re.I)
    s = re.sub(r"\s+\.(?=\s|$)", ".", s)                                                # "Stainton [24]. No"
    s = re.sub(r"\s*[-–—]?\s*\btotal\s*[:=-]?\s*(?:\d+\b|$)", " ", s, flags=re.I)          # "Mrs Wright - total 36"
    s = re.sub(r"^\s*\d+\s*(?:votes?)?\s*(?::-|:|-|–|as follows;?-?)\s*", " ", s)      # "FOR: 40:- Bawn, ..."
    s = re.sub(r"^\s*\d+\s+(?=cllrs?\b|councill?ors\b)", " ", s, flags=re.I)              # "12 Cllrs. Bawn, ..."
    s = s.replace("?", " ").replace("~", " ").strip().rstrip(".;")                          # ticks lost as "?"
    while s.endswith(")") and s.count("(") < s.count(")"):     # "... Ward and Kohler.)": the minutes' own bracket
        s = s[:-1].rstrip(" .;")
    s = _ROLE_THEN_NAME.sub(lambda m: f"{m.group(1)} (Councillor {m.group(2)})", s)
    s = _ELECTED_MAYOR.sub(lambda m: f"{m.group(1)} ({m.group(2)})", s)
    if len(re.findall(r"\bcouncillor\b", s, re.I)) >= 2 and len(re.findall(r",|;|\band\b", s)) < \
            len(re.findall(r"\bcouncillor\b", s, re.I)) - 1:
        # "Councillor Tim Anderson Councillor Jon Askew ...": each "Councillor" starts a name
        s = re.sub(r"\b(?:the (?:deputy )?mayor|the (?:vice[- ])?chair(?:man)?),?\s*(?=councillor)", "", s, flags=re.I)
        s = re.sub(r"\bcouncillor\b", ",", s, flags=re.I)
    s = re.sub(r"\bcouncill?ors?\b:?|\bcllrs?\b\.?|\balderm[ae]n\b:?", "", s, flags=re.I)    # aldermen: Northern Ireland
    parts = re.split(r",|;|\band\b|&", s)
    if len(parts) == 1 and len(parts[0].split()) > 4 and all(w[0].isupper() for w in parts[0].split()):
        parts = _unrun(parts[0])
    names = []
    for i, p in enumerate(parts):
        bits = _SENTENCE_END.split(p)
        if len(bits) == 2 and i < len(parts) - 1 and len(bits[1].split()) <= 3 and ":" not in bits[1] and \
                not _LIST_HEADING.match(bits[1].strip()) and looks_like_name(bits[1].strip()):
            # "Heslop, Holroyd. Howarth, C. Hughes": a full stop for a comma, with the list going on after it
            names += [b.strip(" .:-–") for b in bits if b.strip(" .:-–") and looks_like_name(b.strip(" .:-–"))]
            continue
        p = bits[0].strip(" .:-–")    # "T Spencer. Total": the list ended at the full stop
        if not p or _NONE.match(p) or not _HONOURS.sub(" ", p).strip(" .,"):
            continue                                # "None"; "MBE" or "Mrs" split from a name set out in columns
        if len(p) > 60 or not re.search(r"[A-Za-z]", p) or re.search(r"\d", p) or not looks_like_name(p):
            continue
        names.append(p)
    # "The Mayor (Councillor Markham)" splits inside the brackets only if they held a comma; rejoin unbalanced brackets
    out: list[str] = []
    for n in names:
        if out and out[-1].count("(") > out[-1].count(")"):
            out[-1] = f"{out[-1]}, {n}"
        else:
            out.append(n)
    return out


MOTION_OR_AMENDMENT = "motion or amendment"   # a Scottish division: "for" is the motion, "against" the amendment


def _question(heading: str) -> str:
    m = re.search(_OBJ, heading, re.I)
    return m.group(0).lower().split()[-1] if m else ""


def _outcome(text: str) -> str:
    m = _OUTCOME.search(text)
    if not m:
        return ""
    return "lost" if m.group(1).lower() in ("lost", "defeated", "fell", "was not carried", "not carried",
                                            "rejected") else "carried"


# "For the proposal 4 votes (namely, Councillors Fojtik, Fradgley and Moorse)"; "Against the resolutions None"
NAMELY = re.compile(
    r"(?P<side>for|in favour|against|abstentions?|abstained)(?:\s+(?:the|this)\s+\w+)?\s+(?:(?P<count>\d+|one|two|three)\s+votes?\s*"
    r"\((?:namely,?\s*)?(?P<names>[^()]*(?:\([^()]*\)[^()]*)*)\)|(?P<none>none|nil)\b)",
    re.I,
)
# "(Councillors K Barton, I J Bastable ... voting in favour and Councillors X and Y voting against)"
INLINE_SIDE = re.compile(r"\s+(?:voting\s+(?P<side>in favour|for|against)|(?P<abst>abstaining|abstained))\b", re.I)
_SIDE_WORD = {"for": "for", "in favour": "for", "against": "against"}


def _parse_alternative(flat: str, matcher: Matcher, strict: bool = False) -> list[Vote]:
    """Named votes written without headings: names in brackets after a count ("namely"), or before the side.
    ``strict`` (text read by OCR): nothing is read if a count differs from the names read after it, or words among
    the names were not read as a name."""
    out: list[Vote] = []
    for kind in ("namely", "inline"):
        block_start = None
        sides_seen: set[str] = set()
        block = 0
        if kind == "namely":
            hits = [(m.start(), m.end(), "abstain" if m.group("side").lower().startswith("abst")
                     else _SIDE_WORD[m.group("side").lower()],
                     [] if m.group("none") else split_names(m.group("names") or "")) for m in NAMELY.finditer(flat)]
            if strict and any(m.group("count") and (_number(m.group("count").lower()) != len(names)
                                                    or any(_unread(m.group("names") or "", names)))
                              for m, (_, _, _, names) in zip(NAMELY.finditer(flat), hits, strict=True)):
                return []
        else:
            hits = []
            prev = 0
            for m in INLINE_SIDE.finditer(flat):
                if re.match(r"\s+of\s+(?:councillor|cllr)\b", flat[m.end():m.end() + 20], re.I):
                    continue                        # "voting in favour of Councillor Bigmore": an election
                if re.search(r"\b(?:\d+|no|all|the|other|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
                             r"\s+(?:other\s+)?(?:(?:members?|councillors?)\s*)?$",
                             flat[max(0, m.start() - 40):m.start()], re.I):
                    continue                        # "with 46 members voting for": a count, not the names before it
                # the names run back from the side word to an opening bracket, the last side or the sentence start
                start = max(flat.rfind("(", prev, m.start()) + 1, flat.rfind(". ", prev, m.start()) + 2, prev)
                segment = re.sub(r"^\s*and\s+", "", flat[start:m.start()])
                side = "abstain" if m.group("abst") else _SIDE_WORD[m.group("side").lower()]
                hits.append((start, m.end(), side, split_names(segment)))
                if strict and hits[-1][3] and any(_unread(segment, hits[-1][3])):
                    return []
                prev = m.end()
        for start, end, side, names in hits:
            if not names and kind == "inline":
                continue
            if side in sides_seen:
                block += 1
                sides_seen = set()
                block_start = start
            sides_seen.add(side)
            block_start = start if block_start is None else block_start
            outcome = _outcome(flat[max(0, block_start - 300):end + 200])
            excerpt = clip(flat, block_start - 200, end + 100, 1500)      # at a word, "…" where cut
            for name in names:
                out.append(Vote(block, side, name, matcher.match(name), outcome, "", excerpt))
        if out:
            # a named vote names at least two members, or names one side of a vote announced as recorded
            if len(out) >= 2 and (len({v.side for v in out}) >= 2 or _ANNOUNCED.search(flat)):
                return out
            out = []
    return []


def _stated(heading: str) -> int | None:
    """The count a heading gives: "For (26) -", "Those voting FOR – 8", "Abstentions - 0"; not the numbers of
    what was voted on ("Those voting for recommendations (1) and (2) were")."""
    heading = re.sub(rf"{_OBJ}\s*\(\w{{1,3}}\)(?:\s*(?:,|and)\s*\(\w{{1,3}}\))*(?=\s+(?:were|was)\b)", " ", heading,
                     flags=re.I)
    heading = re.sub(r"\bamendment\s+(?:\d{1,2}|[A-Z])\b", " ", heading, flags=re.I)   # "For Amendment 1": its number
    m = re.search(r"(\d+)\D*$", heading)
    return int(m.group(1)) if m else None


def _outcome_near(flat: str, start: int, names_end: int, prev_end: int, next_start: int) -> str:
    """The result given in the sentences straight after the names ("Amendment Lost."; "Following the vote, the
    motion was declared LOST."), up to one that moves on to another question; else the last one given just before
    the vote ("... was put to the vote and was lost. The votes were recorded as follows: ...")."""
    after = flat[names_end:min(next_start, names_end + 300)].lstrip(" .;?")
    for sentence in _SENTENCE_END.split(after):
        if re.search(r"\b(?:then|put to|moving to|original|subsequently|next)\b", sentence, re.I):
            break                                    # the result of the next question, not this one
        if found := _outcome(sentence):
            return found
    before = list(_OUTCOME.finditer(flat[max(prev_end, start - 300):start]))
    return _outcome(before[-1].group(0)) if before else ""


# One member recorded on their own after the lists: "The Lord Mayor abstained from voting."; "Councillor Huntley
# voted against."
_STRAGGLER = re.compile(
    r"^(?P<name>the\s+(?:(?:lord|deputy|civic)\s+)*(?:mayor|chair(?:man)?)|(?:councillor|cllr\.?)\s+(?:[A-Z]\.?\s+)?"
    r"[A-Z][\w'-]+(?:\s+[A-Z][\w'-]+)?)\s+(?:(?P<abstain>abstained|did not vote)|voted\s+(?P<side>against|for|in favour))\b",
    re.I)


def _stragglers(flat: str, names_end: int, next_start: int) -> list[tuple[str, str]]:
    out = []
    for sentence in _SENTENCE_END.split(flat[names_end:min(next_start, names_end + 300)].lstrip(" .;?")):
        if re.search(r"\b(?:then|put to|moving to|original|subsequently|next)\b", sentence, re.I):
            break
        if m := _STRAGGLER.match(sentence.strip()):
            if m.group("abstain") and m.group("abstain").lower() == "did not vote":
                continue
            side = "abstain" if m.group("abstain") else ("against" if m.group("side").lower() == "against" else "for")
            out.append((side, re.sub(r"^(?:councillor|cllr\.?)\s+", "", m.group("name"), flags=re.I)))
    return out


# A side given after the names: "Councillor Gunner voted against the recommendation (1). Councillors Andy Cooper,
# Alison Cooper, and Greenway abstained from voting (3)." (found by the 100-vote check, docs/PILOT.md)
_TRAILING = re.compile(r"^(?:(?:those|members|councillors)\s+(?:who\s+)?)?(?:voted|abstained)\b", re.I)
# The same, ending at the end of its sentence rather than with a colon: "... and Bulman voted against the
# recommendations. With 37 in favour ..."
_TRAILING_HEAD = re.compile(r"\b(?:(?:voted|voting|were|was)\s+(?P<against>against)|(?:voted|voting|were|was)\s+"
                            r"(?P<for>for|in\s+favour)|(?P<abstain>abstained))\b"
                            r"[^.;:()\[\]]{0,80}?(?:[(\[]\s*\d+\s*[)\]])?\s*(?:\.\s+|\.?$|;\s*|,\s+(?=it\b)|(?=\s+(?-i:[A-Z])))",
                            re.I)


@dataclass(frozen=True)
class _Head:
    """A heading found by _TRAILING_HEAD, read like a HEADING match."""
    at: int
    to: int
    text: str
    lastgroup: str

    def start(self) -> int:
        return self.at

    def end(self) -> int:
        return self.to

    def group(self, _: int = 0) -> str:
        return self.text


def _is_trailing(h) -> bool:
    """A side given after its names: found by _TRAILING_HEAD, or a heading like "Councillor Gunner voted against"."""
    return isinstance(h, _Head) or bool(_TRAILING.match(h.group(0)))


# "With 37 in favour and 3 voting against": the totals given in a sentence after the lists
_TALLY = re.compile(r"\bwith\s+(\d+)\s+(?:votes?\s+)?(?:voting\s+)?(?:in\s+favour|for)\b,?\s+(?:and\s+)?(\d+)\s+"
                    r"(?:votes?\s+)?(?:voting\s+)?against(?:,?\s+(?:and\s+)?(\d+)\s+(?:abstentions?|abstaining|abstained))?",
                    re.I)


def _resplit(name: str, matcher: Matcher) -> list[str]:
    """Two or three members written without a comma between them ("W Drew A Garratt", "Newstead Nurden Riley",
    "Dorn: Farmer"): split where every part matches a different member and the whole doesn't (found by the
    100-vote check, docs/PILOT.md)."""
    clean = " ".join(_HONOURS.sub(" ", name.replace(":", " ")).split())
    words = name.replace(":", " ").split()
    if len(clean.split()) < 2 or clean.lower() in matcher.by_full or len(words) > 7:
        return [name]
    from itertools import combinations

    for parts in (2, 3):
        for cuts in combinations(range(1, len(words)), parts - 1):
            bounds = (0, *cuts, len(words))
            chunks = [" ".join(words[a:b]) for a, b in zip(bounds, bounds[1:], strict=False)]
            if any(not _HONOURS.sub(" ", c).strip(" .") or re.fullmatch(r"(?:[A-Z]\.?\s*)+", c) for c in chunks):
                continue                                # a title or initials on their own aren't a member
            ids = [matcher.match(c) for c in chunks]
            if all(ids) and len(set(ids)) == len(ids):
                return chunks
    return [name]

_LEAD = re.compile(r"^\s*(?:the\s+(?:(?:lord|deputy|civic)\s+)*(?:mayor|chair(?:man)?)\b|(?:councill?ors?|cllrs?)\b)", re.I)
_LEAD_SPLIT = re.compile(r"(?<=\w\w)(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bDr)(?<!\bSt)(?<!\bCllr)\.\s|[)\]]\s*\.?\s+(?=[A-Z])|[:?]\s")
# A count printed just before a heading: "carried with 55 voting in favour:-", "And 13 Members voting against:-"
_UNITS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_NUMBER = (rf"\d{{1,3}}|(?:{'|'.join(_TENS)})(?:[- ]\s*(?:{'|'.join(_UNITS[:9])}))?|"
           rf"{'|'.join(sorted(_UNITS, key=len, reverse=True))}")


def _number(word: str) -> int:
    """"42", "forty- two", "Fifty-five", "thirteen" -> the number."""
    if word.isdigit():
        return int(word)
    parts = re.split(r"[- ]\s*", word.lower())
    tens = (_TENS.index(parts[0]) + 2) * 10 if parts[0] in _TENS else 0
    units = _UNITS.index(parts[-1]) + 1 if parts[-1] in _UNITS else 0
    return tens + units


# Not "Total: 25 Against:" or "Against: 0 Abstentions:", which are the last side's; "Speding Nine Members voted
# against" (a capital: a new sentence), "Wood. P. 39 Members voting against" (Sunderland's columns), "as follows:- 62
# members voting for:-"
_COUNT_BEFORE = re.compile(rf"(?:\b(?:with|and|by:?|to)\s+|(?<!\d)[,.]\s*|:-\s*|(?<=\s)(?=(?-i:[A-Z][a-z])))({_NUMBER})\s+$",
                           re.I)
# A count printed after the names: "... and Stanley (5)", "... Mrs Wright - total 36"
_TAIL_COUNT = re.compile(r"(?:[(\[]\s*(\d+)\s*[)\]]|\btotal\s*[:=-]?\s*(\d+))\s*\.?(?:\s+[A-Z]\w*)?\s*$", re.I)


def _lead_names(flat: str, start: int, end: int) -> tuple[int, list[str]] | None:
    """The names written just before a side given after them, and where they start."""
    before = flat[start:end]
    pieces = list(_LEAD_SPLIT.finditer(before))
    at = pieces[-1].end() if pieces else 0
    lead = before[at:]
    parts = [p.strip(" .") for p in re.split(r",|;|\band\b|&", re.sub(r"^\s*(?:councill?ors?|cllrs?)\b\.?", "", lead,
                                                                       flags=re.I)) if p.strip(" .")]
    if not _LEAD.match(lead) and not (parts and all(looks_like_name(p) for p in parts)
                                      and not re.search(r"\b(?:members|those|all|councillors|cllrs)\s*$", lead, re.I)):
        return None
    names = split_names(lead)
    return (start + at, names) if names else None


def _leads(flat: str, heads: list, matcher: Matcher) -> dict[int, tuple[int, list[str]] | None]:
    """For each side given after its names, the names and where they start (None if no names come before it)."""
    leads: dict[int, tuple[int, list[str]] | None] = {}
    for n, h in enumerate(heads):
        if not _is_trailing(h) or re.search(r"[:\-–—]\s*$", h.group(0)):
            continue
        if re.match(r"(?:councillors|members)\b", h.group(0), re.I) and \
                re.search(r"\bno\s*$", flat[max(0, h.start() - 4):h.start()], re.I) or \
                re.search(r"\bno\s+(?:councillors|members)\s*$", flat[max(0, h.start() - 20):h.start()], re.I):
            leads[n] = (h.start(), [])               # "No Councillors voted against the recommendations."
            continue
        lead = _lead_names(flat, heads[n - 1].end() if n else 0, h.start())
        leads[n] = (lead[0], [x for name in lead[1] for x in _resplit(name, matcher)]) if lead else None
    return leads


# One member to a line, as Sunderland prints its lists: "Atkinson", "Gibson, E.", "Snowdon, D E", "J Heron"
_LINE_NAME = re.compile(r"(?:[A-Z]\.?\s+){0,2}[A-Z][\w'’-]+(?:,\s*[A-Z]\.?(?:\s*[A-Z]\.?)?)?")


def line_lists(text: str) -> str:
    """A list written one member to a line keeps its breaks as commas, which flattening would lose ("Councillors
    Atkinson\nBall\nGibson, E.\nGibson, P." -> "Councillors Atkinson, Ball, E. Gibson, P. Gibson,"): five or
    more such lines in a row, blank lines allowed, or two or more after "Councillors". For minutes known to be laid
    out so (CMIS's PDFs): elsewhere a name may be broken over two lines ("H\nBlagbrough"), which this would split."""
    lines = text.split("\n")

    def name(line: str) -> str | None:
        s = re.sub(r"^\s*(?:councill?ors|cllrs)\b\.?:?", "", line.strip(), flags=re.I).strip()
        if not s or not _LINE_NAME.fullmatch(s) or _LIST_HEADING.fullmatch(s.split(",")[0].split()[-1]) or \
                s.split(",")[0].split()[-1].lower() in ("councillors", "councillor", "members", "none", "nil"):
            return None
        surname, _, initials = s.partition(",")
        return f"{initials.strip()} {surname.strip()}".strip() if initials else s

    out, i = [], 0
    while i < len(lines):
        run, j = [], i
        while j < len(lines) and (not lines[j].strip() or name(lines[j])):
            if lines[j].strip():
                run.append(j)
            j += 1
        first = re.match(r"^\s*(?:councill?ors|cllrs)\b\.?:?", lines[run[0]], re.I) if run else None
        if len(run) >= (2 if first else 5):
            out.append((first.group(0).strip() + " " if first else "") +
                       ", ".join(name(lines[k]) for k in run) + ",")
            i = run[-1] + 1
        else:
            out.append(lines[i])
            i += 1
    return "\n".join(out)


_FURNITURE = re.compile(r"\s*(?:(?-i:OFFICIAL)(?:\s*-\s*(?-i:SENSITIVE))?|(?-i:OFF)\d*|(?-i:ICIAL)|\d{1,3}|page\s+\d+(?:\s+of\s+\d+)?)?\s*", re.I)


def member_lines(text: str, members: list[Member]) -> str:
    """A list written one member to a line, each line a member's whole name ("Jak Abrahams", "Philip Atkins, OBE":
    Staffordshire), keeps its breaks as commas, which flattening would lose. Only lines that are wholly the name of
    one of the meeting's members, word for word, and three or more of them in a row; a name broken over two lines
    ("Arshad\\nAfsar") is joined where the two lines together, and not the first alone, are a member's name. Unlike
    ``line_lists``, which goes by the shape of a line, this can't split a name or join two."""
    whole = {k for k in (" ".join(_name_words(m.name)) for m in members) if " " in k}
    if not whole:
        return text
    lines = text.split("\n")

    def key(line: str) -> str:
        return " ".join(_name_words(re.sub(r"^\s*(?:councill?or|cllr)\.?\s+", "", line, flags=re.I)))

    def columns(line: str) -> list[str] | None:
        # names set out in columns, two or more to a line (Birmingham's CMIS minutes: "Robert Alden   Rick Payne
        # Timothy Huxtable", stored with the gaps closed up to single spaces): the line is read as names only if
        # its words split into members' whole names in exactly one way
        words = line.split()
        if len(words) < 4 or len(words) > 16:
            return None
        ways: list[list[list[str]]] = [[] for _ in range(len(words) + 1)]
        ways[0] = [[]]
        for end in range(2, len(words) + 1):
            for size in (2, 3, 4):
                if end - size >= 0 and ways[end - size] and key(" ".join(words[end - size:end])) in whole:
                    ways[end] += [w + [" ".join(words[end - size:end])] for w in ways[end - size]]
            # splits naming the same members are one ("Sir Albert Bore" or "Albert Bore" after "Kath Hartly Sir")
            ways[end] = list({tuple(key(x) for x in w): w for w in ways[end]}.values())[:2]
        return ways[-1][0] if len(ways[-1]) == 1 and len(ways[-1][0]) >= 2 else None

    def furniture(k: int) -> bool:
        # a blank line, or a page's printed marking ("OFFICIAL", broken across a page break as "OFF8" and "ICIAL"),
        # inside a list that carries on after it
        return bool(_FURNITURE.fullmatch(lines[k]))

    out, i = [], 0
    while i < len(lines):
        run: list[str] = []
        j = i
        while j < len(lines):
            if key(lines[j]) in whole:
                run.append(lines[j].strip())
                j += 1
            elif cells := columns(lines[j]):
                run.extend(cells)
                j += 1
            elif j + 1 < len(lines) and f"{key(lines[j])} {key(lines[j + 1])}" in whole:
                run.append(" ".join(x.strip() for x in lines[j:j + 2]))
                j += 2
            elif run and furniture(j):
                k = j
                while k < len(lines) and furniture(k):
                    k += 1
                if k < len(lines) and (key(lines[k]) in whole or columns(lines[k])):
                    j = k               # the list carries on after the blank lines or the page's marking
                elif not any(re.fullmatch(r"\s*\d+\s*", lines[x]) for x in range(j, k)):
                    j = k               # the page's marking after the list's last name is dropped, not read as a name
                    break
                else:
                    break
            else:
                break
        prev = next((x for x in reversed(out) if x.strip()), "")
        # three names or more; two straight after a heading that counts them ("Abstentions (2)")
        if len(run) >= 3 or len(run) == 2 and re.search(r"\(\s*2\s*\)\s*$", prev) and HEADING.search(flatten(prev)):
            out.append(", ".join(run) + ",")
            i = j
        else:
            out.append(lines[i])
            i += 1
    return "\n".join(out)


def parse(text: str, members: list[Member], strict: bool = False) -> list[Vote]:
    """Every named vote in one agenda item's minutes. ``strict`` is for minutes read by OCR from a scanned document
    (decision 40): a vote is left out unless every count the minutes print equals the names read, every word in its
    lists was read as part of a name, and nothing unread lies between its sides."""
    flat = flatten(text if strict else member_lines(text, members))
    # "ForAmendment 2:", a lost space (Edinburgh): read as a heading, not as part of the list before it
    flat = re.sub(r"\b(For|Against)(?=(?:Amendment|Motion)\b)", r"\1 ", flat)
    heads = list(HEADING.finditer(flat))
    if not heads:
        return _parse_alternative(flat, Matcher(members), strict)
    # A side given after its names ("Councillor Gunner voted against") takes the names before it, and the list
    # before it ends where they start; one with no names before it says nothing about who voted.
    matcher = Matcher(members)
    trailing = [_Head(m.start(), m.end(), m.group(0), m.lastgroup or "") for m in _TRAILING_HEAD.finditer(flat)]
    accepted: list[_Head] = []
    for t in trailing:      # each needs names before it, back to the heading or side before it
        bound = max([h.end() for h in heads if h.end() <= t.start()] + [k.end() for k in accepted] + [0])
        if _lead_names(flat, bound, t.start()) or \
                re.search(r"\bno\s+(?:councillors|members)\s*$", flat[max(0, t.start() - 20):t.start()], re.I):
            accepted.append(t)
    trailing = accepted
    heads = [h for h in heads if _is_trailing(h) or
             not any(t.start() < h.end() and h.start() < t.end() for t in trailing)]
    taken = [(h.start(), h.end()) for h in heads]
    heads += [t for t in trailing if not any(a < t.end() and t.start() < b for a, b in taken)]
    heads.sort(key=lambda h: h.start())
    leads = _leads(flat, heads, matcher)
    # one with no names before it says nothing about who voted, and is no heading at all
    while any(lead is None for lead in leads.values()):
        heads = [h for n, h in enumerate(heads) if not (n in leads and leads[n] is None)]
        leads = _leads(flat, heads, matcher)
    # Each heading's list of names, then the headings grouped into votes: a side named again starts a new vote.
    # An entry is (heading, side, names or None if the list can't be read, where the names end).
    sides: list[tuple] = []
    tallies: list[tuple[str, int]] = []      # sides given only as a count: "For - 65 Against - 0"
    tallied: list[tuple[int, str, int]] = [] # the same, with where each is, for the strict check below
    begins: dict[int, int] = {}              # where the names of a side given after them start, by its heading
    tails: dict[int, list[str]] = {}         # strict: the words after a side's last name, by its heading
    unclear = False                          # strict: a list was found that could not be trusted
    for n, h in enumerate(heads):
        if n in leads:
            if leads[n] is not None:
                stated = _stated(h.group(0))
                begins[id(h)] = leads[n][0]
                if strict and any(_unread(flat[leads[n][0]:h.start()], leads[n][1])):
                    unclear = True
                    sides.append((h, h.lastgroup or "", None, h.end(), None))
                    continue
                sides.append((h, h.lastgroup or "", leads[n][1], h.end(), stated))
            continue
        end = heads[n + 1].start() if n + 1 < len(heads) else len(flat)
        if leads.get(n + 1):
            end = leads[n + 1][0]
            if end <= h.end() + 3:
                continue
        segment = flat[h.end():end]
        stop = _STOP.search(segment)
        while stop and not re.search(r"[A-Za-z]", segment[:stop.start()]) and \
                re.match(r"\s*the\s+(?:(?:vice|deputy)[- ])?(?:chair|mayor|lord mayor)\b", segment[stop.start():], re.I):
            stop = _STOP.search(segment, max(stop.end(), stop.start() + 1))   # "For - 37 The Chair of Council, ..."
        names_end = h.end() + (stop.start() if stop else len(segment))
        raw = flat[h.end():names_end]
        if not stop and n + 1 < len(heads) and (count := _COUNT_BEFORE.search(raw)):
            raw = raw[:count.start()]            # "Tunnacliffe To 24 votes against": the next side's count
        side = h.lastgroup or ""
        if side == "none":
            continue                              # "Not voting:", "Absent:": only ends the list before it
        if not re.search(r"(?:[:\-–—)\d]|\)\.)\s*$", h.group(0)) \
                and not re.search(rf"vot|favour|those|members|{_OBJ}", h.group(0), re.I) \
                and not re.fullmatch(r"(?-i:Abstentions?|Abstenions?|Against)\s+", h.group(0)) \
                and not (re.fullmatch(r"(?-i:For|Against|Abstain|Abstentions?)\s+", h.group(0))
                         and re.match(r"(?:councillors|cllrs)\b", flat[h.end():], re.I)) \
                and not re.match(r"\s*(?:none|nil)\b", flat[h.end():], re.I):
            # "For Councillor Gordon": a heading needs a colon unless it says "voting" or names the question
            continue
        if re.match(r"^\s*councill?or\s+[\w' .-]{1,40}?\s*(?:\(\s*\d+\s*votes?\s*\))?\s*:", raw, re.I) or \
                re.search(r"\bfor\s+(?:councillor|cllr)\b", h.group(0), re.I):
            sides.append((h, side, None, names_end, None))   # "FOR COUNCILLOR SHOOB: ...": an election of a person
            continue
        if re.match(r"^\s*(?:none|nil)\b(?!\s*\.)", raw, re.I) and split_names(re.sub(r"^\s*(?:none|nil)\b", "", raw, flags=re.I)):
            sides.append((h, side, None, names_end, None))   # names after "None": a column layout that can't be read reliably
            continue
        lead = re.match(r"^\s*(\d+)\b\s*(?:votes?|members|councillors)?(?![:\w])", raw)
        stated = _stated(h.group(0))
        before = None if stated is not None else _COUNT_BEFORE.search(flat[max(0, h.start() - 30):h.start()])
        if before:
            stated = _number(before.group(1))     # "carried with 55 voting in favour:-", "And 13 Members voting against"
        if lead and stated is None:
            stated, raw = int(lead.group(1)), raw[lead.end():]     # "For - 65 Against - 0 ..."
        names = [x for name in split_names(raw) for x in _resplit(name, matcher)]
        if not raw.strip(" .:-–"):
            if stated == 0:
                sides.append((h, side, [], names_end, 0))     # "AGAINST the Amendment (0)."
            elif stated is not None:
                tallies.append((side, stated))           # "Those voting FOR – 56": a total after the names
                tallied.append((h.start(), side, stated))
            else:
                sides.append((h, side, None, names_end, None))   # "FOR: AGAINST: ABSTAIN:" across columns
            continue
        if re.match(r"^\s*(?:for|against|abstain\w*)\s+(?:for|against|abstain\w*)\b", raw, re.I):
            sides.append((h, side, None, names_end, None))   # "FOR AGAINST ABSTAIN ASHTON, Tony ...": a table's columns lost
            continue
        if "block vote" in raw.lower():
            sides.append((h, side, None, names_end, None))   # "Labour block vote of 15 votes": not a vote by name
            continue
        if strict:
            among, tails[id(h)] = _unread(raw, names)
            if among:
                # read by OCR, and words among the names were not read as a name ("Carter Agalnst the motion Dyer,
                # Ellis"): a heading or a name was misread, so the list can't be trusted and its vote is left out
                log.debug("words not read as names: %s", among)
                unclear = True
                sides.append((h, side, None, names_end, None))
                continue
        if stated and before and len(names) > stated:
            sides.append((h, side, names, names_end, stated))   # "And 1 abstention:- Councillor Bewick Guy, Heron, ...":
            continue                                             # the columns ran together: the count check drops it
        if stated and len(names) > stated * 1.5 + 2:
            # far more names than the count, as when both lists follow both headings ("For the Motion (31)
            # Against the Motion (13) Councillors ..."), or the list runs on into the text: leave this side out
            if strict:
                sides.append((h, side, names, names_end, stated))   # ... and its vote: the count check drops it
            continue
        if stated == 0 and names:
            # "For - 65 Against - 0 Abstentions - 0 Avis, Banks, ...": the names belong to the side with that count
            # (a zero count followed by anything else, "Abstentions (0) RESOLVED that ...", is just zero)
            owner = [s for s, c in tallies[-3:] if (c == len(names) if strict else abs(c - len(names)) <= 2)]
            if strict and not owner:
                unclear = True
                sides.append((h, side, None, names_end, None))   # names after a count of none, and no side's count is theirs
                continue
            sides.append((h, owner[-1] if owner else side, names if owner else [], names_end, None))
            continue
        if side == "for" and not names:
            continue                     # "for" used in passing, with no names after it
        if stated is None and (tail := _TAIL_COUNT.search(raw)):
            stated = int(tail.group(1) or tail.group(2))
        elif stated is None and re.search(r"\btotal\s*[:=-]?\s*$", raw, re.I) and \
                (after := re.match(r"\s*(\d+)\b", flat[names_end:])):
            stated = int(after.group(1))                 # "L Williams – total 20.": the list stopped at "20."
        sides.append((h, side, names, names_end, stated))
    # Scotland's divisions are between a motion and an amendment ("For the motion: ... For the amendment: ..."):
    # the amendment's supporters are the vote's second side, and the question says so (MOTION_OR_AMENDMENT)
    # A division with more than two options (a motion and amendments 1, 2 and 3) can't be shown as two sides: it's
    # left out (found in Edinburgh's minutes, where all the options' supporters were otherwise read as "for").
    scottish: set[int] = set()
    many_options = False
    i = 0
    option = re.compile(r"\b(?:motion|amendment)\b", re.I)
    while i < len(sides):
        h, side = sides[i][0], sides[i][1]
        if side == "for" and option.search(h.group(0)):
            j = i + 1
            while j < len(sides) and sides[j][1] == "for" and re.search(r"\bamendment\b", sides[j][0].group(0), re.I) \
                    and not re.search(r"\bmotion\b", sides[j][0].group(0), re.I):
                j += 1                  # a new "For the motion" starts the next division (Edinburgh lists them twice)
            first_is_motion = not re.search(r"\bamendment", h.group(0), re.I)
            second_is_amendment = j - i == 2 and re.search(r"\bamendment\b", sides[i + 1][0].group(0), re.I)
            if j - i == 2 and first_is_motion and second_is_amendment:
                sides[i + 1] = (sides[i + 1][0], "against", *sides[i + 1][2:])
                scottish.add(id(sides[i + 1][0]))
            elif j - i >= 2:     # more than two options, or two amendments with no motion
                log.debug("a division with %d options: left out", j - i)
                many_options = True
                for k in range(i, j):
                    sides[k] = (sides[k][0], sides[k][1], None, *sides[k][3:])
            i = max(j, i + 1)
        else:
            i += 1
    blocks: list[list[tuple]] = []
    for entry in sides:
        # a side named again starts a new vote, and so does one far from the last list (another vote's lists)
        if not blocks or entry[1] in {e[1] for e in blocks[-1]} or \
                entry[0].start() - blocks[-1][-1][3] > 200 and not _is_trailing(entry[0]):
            blocks.append([])
        blocks[-1].append(entry)

    # A real named vote gives at least two sides, or is announced just before ("a recorded vote was taken").
    blocks = [entries for entries in blocks if all(e[2] is not None for e in entries)]
    # A side whose printed count differs from the names read was misread (a name lost or taken from another list):
    # leave the vote out rather than risk a member on the wrong side (docs/PILOT.md).
    misread = False                              # a vote found but left out: don't read the text another way
    for entries in blocks:
        if "for" not in {e[1] for e in entries}:
            log.debug("no for side: %s", [(e[1], e[2]) for e in entries])
            misread = True
    blocks = [entries for entries in blocks if "for" in {e[1] for e in entries}]
    for entries in blocks:
        for e in entries:
            if e[4] is not None and e[4] != len(e[2]):
                log.debug("count %s for %s, %s names read: %s", e[4], e[1], len(e[2]), e[2])
                misread = True
    blocks = [entries for entries in blocks if all(e[4] is None or e[4] == len(e[2]) for e in entries)]
    blocks = [entries for entries in blocks
              if len({e[1] for e in entries}) >= 2
              or _ANNOUNCED.search(flat[max(0, entries[0][0].start() - 400):entries[0][0].start()])]
    # Totals in a sentence after the lists ("With 37 in favour and 3 voting against") must agree with them too.
    kept = []
    for entries in blocks:
        tally = _TALLY.search(flat[entries[-1][3]:entries[-1][3] + 250])
        counts = {e[1]: len(e[2]) for e in entries}
        if tally and (int(tally.group(1)) != counts.get("for", 0) or int(tally.group(2)) != counts.get("against", 0)
                      or tally.group(3) and int(tally.group(3)) != counts.get("abstain", 0)):
            log.debug("tally %s, names read %s", tally.group(0), counts)
            misread = True
            continue
        kept.append(entries)
    blocks = kept
    if strict:
        kept = []
        for entries in blocks:
            start, end = begins.get(id(entries[0][0]), entries[0][0].start()), entries[-1][3]
            # a side given only as a count beside this vote ("Those voting FOR – 56") must equal the names read
            counts = {side: sum(len(e[2]) for e in entries if e[1] == side) for side in ("for", "against", "abstain")}
            wrong = [(side, c) for at, side, c in tallied if start - 100 <= at <= end + 250 and counts.get(side) != c]
            # and nothing but a count may lie between one side's list and the next: words there are a list, or a
            # heading, that was not read ("... and Carter. Agamst the motion: Councillors Dyer and Ellis. Abstentions:")
            between = [w for a, b in zip(entries, entries[1:], strict=False)
                       for w in [x for x in tails.get(id(a[0]), []) if len(x) > 1]
                       + _between(flat, a[3], begins.get(id(b[0]), b[0].start()), heads)]
            if wrong or between:
                log.debug("left out: counts %s, unread words between the sides %s", wrong, between)
                misread = True
                continue
            kept.append(entries)
        blocks = kept
    if not blocks:
        # "for the next 3-5 years:" was the only heading
        return [] if misread or many_options or unclear else _parse_alternative(flat, matcher, strict)
    out: list[Vote] = []
    for b, entries in enumerate(blocks):
        start = entries[0][0].start()
        names_end = entries[-1][3]
        prev_end = blocks[b - 1][-1][3] if b else 0
        next_start = blocks[b + 1][0][0].start() if b + 1 < len(blocks) else len(flat)
        outcome = _outcome_near(flat, start, names_end, prev_end, next_start)
        excerpt = clip(flat, max(prev_end, start - 200), min(next_start, names_end + 150), 1500)
        question = MOTION_OR_AMENDMENT if any(id(e[0]) in scottish for e in entries) else \
            next((q for q in (_question(e[0].group(0)) for e in entries) if q), "")
        seen: dict[tuple[str, str], str] = {}
        listed = [(side, names) for _, side, names, *_ in entries]
        listed += [(side, [name]) for side, name in _stragglers(flat, names_end, next_start)]
        for side, names in listed:
            for name in names:
                member_id = matcher.match(name)
                if (side, member_id) in seen:
                    if seen[(side, member_id)] == name or _ROLE.fullmatch(name.strip()):
                        continue             # "the Deputy Mayor, Councillor Foley" counted once
                    member_id = ""           # two names written differently matched one member: keep both, unmatched
                elif member_id:              # (a member on both sides is left for extract.py to drop)
                    seen[(side, member_id)] = name
                out.append(Vote(b, side, name, member_id, outcome, question, excerpt))
    return out


_QUESTION = r"(?:\s+(?:of\s+)?(?:the\s+)?(?:motion|amendment|recommendations?|budget|proposals?|resolutions?|report))?"
# A table's heading for each side: "For", "Votes For", "For the motion" (Gravesham), "Against the motion"
_COLUMNS = {"for": re.compile(rf"^(?:votes?\s+|voting\s+)?(?:for|in favour|in support|yes|aye){_QUESTION}\s*:?$", re.I),
            "against": re.compile(rf"^(?:votes?\s+|voting\s+)?(?:against|no|nay){_QUESTION}\s*:?$", re.I),
            "abstain": re.compile(rf"^(?:abstain(?:ed|ing)?|abstentions?){_QUESTION}\s*:?$", re.I)}
# A heading for members who didn't vote, which ends the columns of one side's group before the next member's name
_NOT_VOTING_COLUMN = re.compile(r"^(?:not voting|did not vote|absent|apologies|not present|present not voting)\s*:?$",
                                re.I)
# A member's vote written in a cell beside their name: "Mayor Lutfur Rahman | Against" (Tower Hamlets), "Adams
# Christine | APOLOGIES | Hussain Junaid | AGAINST" (Oldham). "none": no vote cast.
_WORD_SIDES = {"for": re.compile(r"^(?:for|in favour)$", re.I), "against": re.compile(r"^against$", re.I),
               "abstain": re.compile(r"^(?:abstain(?:ed|ing)?|abstentions?)$", re.I),
               "none": re.compile(r"^(?:apologies|absent|not voting|did not vote|not present|left the meeting)$", re.I)}
_TOTAL_ROW = re.compile(r"^(?:sub[- ]?)?totals?\b", re.I)
# Totals given in the minutes' own words beside their tables: "15 VOTES were cast in FAVOUR of the AMENDMENT with 36
# VOTES cast AGAINST and there were 0 ABSTENTIONS" (Oldham), "with 19 for, 25 against and 3 abstentions", "agreed
# unanimously with 47 in favour" (Mid Sussex)
_TABLE_TALLY = re.compile(
    r"\bunanimous\w*\b[^.]{0,40}?\bwith\s+(?P<all>\d+)\s+(?:votes?\s+)?in\s+favour"
    r"|\b(?P<for>\d+)\s+(?:votes?\s+)?(?:were\s+)?(?:cast\s+)?(?:in\s+favour|for)\b[^.]{0,80}?\b(?P<against>\d+)\s+"
    r"(?:votes?\s+)?(?:were\s+)?(?:cast\s+)?against\b(?:[^.]{0,60}?\b(?P<abstain>\d+)\s+(?:abstentions?|abstained|abstaining))?",
    re.I)


def _tallies(text: str) -> list[tuple[int, int, int | None]]:
    out: list[tuple[int, int, int | None]] = []
    for m in _TABLE_TALLY.finditer(flatten(text)):
        if m.group("all"):
            out.append((int(m.group("all")), 0, 0))
        else:
            out.append((int(m.group("for")), int(m.group("against")),
                        int(m.group("abstain")) if m.group("abstain") else None))
    return out


def _agrees(found: list[tuple[str, str]], tallies: list[tuple[int, int, int | None]]) -> bool:
    """Whether a table's names agree with one of the totals the minutes give in words, where they give any: a table
    whose sides number other than every total given was set out or read wrongly (Oldham's minutes give 31 for and 4
    abstentions beside a table marking 32 and 3)."""
    if not tallies:
        return True
    n = {side: sum(1 for _, s in found if s == side) for side in ("for", "against", "abstain")}
    return any(f == n["for"] and a == n["against"] and (ab is None or ab == n["abstain"]) for f, a, ab in tallies)


def _cell(text: str) -> str:
    return " ".join(text.replace("’", "'").split())


def _heading(rows: list[list[str]]) -> tuple[int, list[tuple[int, str]]] | None:
    """The heading row of a table set out by side (its index, and each side's columns), from its first four rows: a
    row with a "For" and an "Against" cell."""
    for n, row in enumerate(rows[:4]):
        cols = [(i, side) for i, cell in enumerate(row) for side, rx in _COLUMNS.items() if rx.match(_cell(cell))]
        if {"for", "against"} <= {side for _, side in cols} and len(row) >= 3:
            return n, cols
    return None


def _is_mark(cell: str) -> bool:
    """A tick, a cross or a letter in a member's row ("X", "Y", "✓", a tick lost as "?"), not a name."""
    return 0 < len(_cell(cell)) <= 3


def _shift(row: list[str], head: list[str]) -> int:
    """Rows with more cells than the heading: the heading's first cell spanned the cells of the name ("Councillor"
    over a number, first name, surname and party: Barnet), so the side columns sit that many cells further on."""
    return max(0, len(row) - len(head))


def _groups(head: list[str], cols: list[tuple[int, str]]) -> list[tuple[list[int], list[tuple[int, str]]]]:
    """A heading row's groups of a member's name and their side columns: one group usually; two where the members
    are set out in two halves side by side ("Name | For | Against | Abstain | Name | For | Against | Abstain": Mid
    Sussex). Each is (the cells of the name, the side columns)."""
    starts = [i for i, side in cols if side == "for"]
    out = []
    for g, f in enumerate(starts):
        end = starts[g + 1] if g + 1 < len(starts) else len(head)
        sides = [(i, side) for i, side in cols if f <= i < end]
        names, i = [], f - 1
        while i >= 0 and not any(i == j for j, _ in cols) and not _NOT_VOTING_COLUMN.match(_cell(head[i])) \
                and not (out and i <= max(j for j, _ in out[-1][1])):
            names.insert(0, i)
            i -= 1
        out.append((names, sides))
    return out


def _row_name(cells: list[str]) -> str:
    """A member's name from the cells before their marks: "1 | Ernest | AMBE | L" -> "Ernest AMBE" (a number and a
    party's letter dropped), "Avery, Malcolm" -> "Malcolm Avery"."""
    parts = [_cell(c) for c in cells if _cell(c) and not re.fullmatch(r"\d+\.?", _cell(c))]
    if len(parts) >= 2 and re.fullmatch(r"[A-Z]{1,3}", parts[-1]) and len(" ".join(parts[:-1]).split()) >= 2:
        parts = parts[:-1]                      # the party: "L", "C", "LD"
    # a role after the name: "Councillor Saif Uddin Khaled (The Speaker of the Council)", "Chauhan Zahid (MAYOR)"
    name = re.sub(r"\s*\([^()]*\b(?:speaker|mayor|chair\w*|leader|presiding|civic)\b[^()]*\)\s*$", "",
                  " ".join(parts), flags=re.I)
    one = re.fullmatch(r"([A-Z][\w'’-]+(?: [A-Z][\w'’-]+)?),\s*([A-Z][\w'’.-]+(?: [A-Z][\w'’.-]+)?)", name)
    return f"{one.group(2)} {one.group(1)}" if one else name


def _word_columns(rows: list[list[str]]) -> list[int]:
    """The columns of a table that give a member's vote as a word, each beside the member's name: such words are most
    of what each column holds, and there are at least five of them in the table."""
    width = max((len(r) for r in rows), default=0)
    out, count = [], 0
    for j in range(1, width):
        cells = [_cell(r[j]) for r in rows if j < len(r) and _cell(r[j])]
        words = [c for c in cells if any(rx.match(c) for rx in _WORD_SIDES.values())]
        if len(words) >= 2 and len(words) >= 0.6 * len(cells) and \
                any(not _WORD_SIDES["none"].match(c) for c in words):
            out.append(j)
            count += len(words)
    return out if count >= 5 else []


def is_vote_table(rows: list[list[str]]) -> bool:
    """Whether a table could hold a named vote: a heading row with a "For" and an "Against" column, or a column of
    each member's vote as a word beside their name."""
    return _heading(rows) is not None or bool(_word_columns(rows))


def continues(table: list[list[str]], rows: list[list[str]]) -> bool:
    """Whether a table with no heading row goes on with the members of the vote table before it, as when a long
    table is split by a page break (Barnet): its rows are as wide as the first table's members' rows, and have its
    marks in its side columns."""
    found = _heading(table)
    if not found or _heading(rows) or _word_columns(rows):
        return False
    n, cols = found
    body = [r for r in table[n + 1:] if any(_cell(c) for c in r)]
    width = max((len(r) for r in body), default=0)
    members = [r for r in rows if any(_cell(c) for c in r) and not (r and _TOTAL_ROW.match(_cell(r[0])))]
    if not width or not members or sum(1 for r in members if len(r) == width) < 0.8 * len(members):
        return False
    shift = _shift(body[0], table[n]) if body else 0
    first = min(i for i, _ in cols) + shift       # the first side's column: marks lie from there on
    marked = [r for r in members if len(r) == width and any(_is_mark(c) for c in r[first:])]
    return len(marked) >= 3


def parse_tables(tables: list[list[list[str]]], members: list[Member], first_block: int = 0,
                 context: str = "", text: str = "") -> list[Vote]:
    """Named votes set out as a table:

    * a heading row "Name | For | Against | Abstain | Absent" and a row per member with a mark (a tick, often lost as
      "?", or an X) in one column; the name may take several cells ("1 | Ernest | AMBE | L": Barnet), and the members
      may be set out in two halves side by side (Mid Sussex);
    * a column per side, the names listed in its cells ("For the motion | Against the motion": Gravesham);
    * a member's name and their vote as a word beside it, with no heading ("Mayor Lutfur Rahman | Against": Tower
      Hamlets), two members to a row (Oldham).

    A row of totals, where the table has one, must agree with the marks read, or the table is left out; and so must
    the totals the item's minutes (``text``) give in words, where they give any."""
    matcher = Matcher(members)
    tallies = _tallies(text)
    out: list[Vote] = []
    block = first_block
    for rows in tables:
        found = []
        # a column of votes as words comes first: one of its rows can look like a heading ("Al-Hamdani Sam | FOR |
        # Ibrahim Nyla | AGAINST")
        words = _word_columns(rows)
        heading = None if words else _heading(rows)
        if heading is None:
            for j in words:
                for row in rows:
                    if j >= len(row) or not (word := _cell(row[j])):
                        continue
                    side = next((s for s, rx in _WORD_SIDES.items() if rx.match(word)), None)
                    name = _row_name([row[j - 1]])
                    if side and side != "none" and name and not re.search(r"\d", name) and looks_like_name(name):
                        found.append((name, side))
            if len({n for n, _ in found}) < len(found):
                log.debug("a name with two votes in one table: %s", found)
                found = []
            if found and not _agrees(found, tallies):
                log.debug("no total in the minutes agrees with the table: %s", tallies)
                found = []
            if found:
                outcome = _outcome(context)
                excerpt = "Name | Vote … (" + str(len(found)) + " members)"
                for name, side in found:
                    written = " ".join(_HONOURS.sub(" ", name).split())
                    out.append(Vote(block, side, written, matcher.match(written), outcome, "", excerpt))
                block += 1
            continue
        start, cols = heading
        head = [_cell(c) for c in rows[start]]
        body = [r for r in rows[start + 1:] if any(_cell(c) for c in r)]
        side_cells = [_cell(r[i + _shift(r, head)]) for r in body for i, _ in cols if i + _shift(r, head) < len(r)
                      and _cell(r[i + _shift(r, head)])]
        if not side_cells or sum(1 for c in side_cells if _is_mark(c)) < 0.8 * len(side_cells):
            # a column per side, the names listed in its cells
            nested = any("\n" in cell for row in rows[start + 1:] for cell in row)
            for row in rows[start + 1:]:
                if nested and len(row) < len(head):
                    continue        # a table inside a cell, its rows repeated after it (found by the 100-vote check)
                for i, side in cols:
                    if i < len(row) and row[i].strip():
                        # a line of its own is a name of its own ("The Worshipful the Mayor\nThe Deputy Mayor\n
                        # Cllrs: D Ashenden, H Ashenden, ..."), unless the line before ends the list's own way
                        cell = re.sub(r"(?<![,;&])(?<!\band)\s*\n\s*(?=\S)", ", ", row[i].strip())
                        cell = _cell(cell)
                        # "ASHTON, Tony": one member written surname first, not two names
                        one = re.fullmatch(r"([A-Z][A-Z'’-]+(?: [A-Z][A-Z'’-]+)?),\s*([A-Z][\w'’-]+(?: [A-Z][\w'’-]+)?)", cell)
                        names = [f"{one.group(2)} {one.group(1).title()}"] if one else split_names(cell)
                        found += [(n, side) for n in names]
            found = list(dict.fromkeys(found))
            if len({n for n, _ in found}) < len(found):
                log.debug("a name in two columns: %s", found)
                found = []                  # one name in two columns: the table was misread, leave it out
            if found and not _agrees(found, tallies):
                log.debug("no total in the minutes agrees with the table: %s", tallies)
                found = []
            if found:
                outcome = _outcome(context)
                excerpt = " | ".join(head) + " … (" + str(len(found)) + " members)"
                for name, side in found:
                    out.append(Vote(block, side, name, matcher.match(name), outcome, "", excerpt))
                block += 1
            continue
        totals: dict[str, int] = {}
        for row in body:
            shift = _shift(row, head)
            for names, sides in _groups(head, cols):
                if names and names[0] == 0:
                    cells = row[:names[-1] + shift + 1]      # the heading's first cell spans the name's cells
                else:
                    cells = [row[i + shift] for i in names if i + shift < len(row)]
                name = _row_name(cells)
                marks = {side: _cell(row[i + shift]) for i, side in sides if i + shift < len(row)}
                if _TOTAL_ROW.match(name):
                    for side, mark in marks.items():
                        if mark.isdigit():
                            totals[side] = totals.get(side, 0) + int(mark)
                    continue
                written = " ".join(_HONOURS.sub(" ", name).split())
                if not written or re.search(r"\d", written) or not looks_like_name(written):
                    continue
                marked = [side for side, mark in marks.items() if mark]
                if len(marked) == 1:
                    found.append((written, marked[0]))
        if not found:
            continue
        counts = {side: sum(1 for _, s in found if s == side) for side in ("for", "against", "abstain")}
        if any(counts[side] != n for side, n in totals.items()):
            log.debug("totals %s, marks read %s", totals, counts)
            continue                        # the marks read differ from the table's own totals: misread
        if len({n for n, _ in found}) < len(found):
            log.debug("a name marked twice: %s", found)
            continue
        if not _agrees(found, tallies):
            log.debug("no total in the minutes agrees with the table: %s", tallies)
            continue
        outcome = _outcome(context)
        excerpt = " | ".join(head) + " … (" + str(len(found)) + " members)"
        for written, side in found:
            out.append(Vote(block, side, written, matcher.match(written), outcome, "", excerpt))
        block += 1
    return out


# What the minutes say of a side that has no names: "Against: None", "Against (0)", "Abstain 0 votes", "Members
# voting against the motion: 0", "Against: (0 total) - No votes"; "There were no votes against or abstentions",
# "with no abstentions", "nobody voted against" (in lower case: "Against 0 votes Abstain Councillor Neall" is not
# "0 votes abstain"); "carried unanimously", "nem con".
_NO_VOTES = r"(?:(?:none|nil|no\s+(?:votes?|members?|councill?ors?|one))\b|0(?!\d|[.,]\d))"
_SIDE_WORDS = {"for": r"for|in\s+favour(?:\s+of)?", "against": r"against|againt",
               "abstain": r"abstentions?|abstain(?:ed|ing)?(?:\s+from\s+voting)?"}
# a side's word, then a colon, a bracket or a dash before the nothing ("For" always needs one: "for none of"; the
# others may be followed by the nothing straight away: "Against 0 votes")
_BARE = r"|(?=(?:0|none|nil)\b)"
_ZERO_AFTER = {side: re.compile(
    rf"\b(?:{words})(?:\s+(?:the\s+)?{_OBJ})?\s*(?:[:=(–—-]{'' if side == 'for' else _BARE})"
    rf"[\s:=(–—-]*{_NO_VOTES}", re.I) for side, words in _SIDE_WORDS.items()}
_ZERO_BEFORE = re.compile(
    r"\b(?:no|nil|none|nobody|no\s+one|zero|0)\s+(?:(?:votes?|members?|councill?ors?)\s+)?(?:(?:were|was)\s+)?"
    r"(?:(?:cast|recorded|voted|voting)\s+)?(?-i:(?P<side>against|in\s+favour|abstentions?|abstained|abstaining))\b", re.I)
_NONE_AGAINST_OR_ABSTAINING = re.compile(
    r"\bno\s+votes?\s+(?:(?:were|was)\s+)?(?:cast\s+)?against\s*(?:,|or|nor|and)\s*(?:no\s+)?abstentions?\b", re.I)
# the count a side's heading gives: "For (40):", "FOR – 71 Members", "For: (33 total)"
_SIDE_COUNT = {side: re.compile(rf"\b(?:{words})(?:\s+(?:the\s+)?{_OBJ})?\s*[:=(–—-]?\s*\(?\s*(\d+)\s*"
                                rf"(?:\)|members?\b|votes?\b|councill?ors?\b|total\b)", re.I)
               for side, words in _SIDE_WORDS.items()}
_UNANIMOUS = re.compile(r"(?<!\bnot\s)\bunanimous(?:ly)?\b|\bnem\.?\s*con\b|\bwithout\s+dissent\b", re.I)
_ABSTAIN_WORD = re.compile(r"\babst\w*|\babsent\w*ions?\b", re.I)


def is_table_excerpt(excerpt: str) -> bool:
    """Whether a vote's excerpt is the one made for a vote read from a table (``parse_tables``)."""
    return " | " in excerpt and excerpt.rstrip().endswith("members)")


def sides_said_empty(excerpt: str, counts: dict[str, int]) -> set[str]:
    """The sides of a vote with no names read that its minutes say had no votes, from the vote's ``excerpt`` and
    the number of names read on each side. A vote read from a table has a column for every side, so a side with no
    marks had no votes. Otherwise the minutes must say so: after the first of the vote's lists begins (a sentence
    before it can be about another vote), or in totals given in words whose count for the motion is the number of
    names read ("78 for and 0 against with no abstentions")."""
    empty = {side for side in ("for", "against", "abstain") if not counts.get(side)}
    if not empty or is_table_excerpt(excerpt):
        return empty
    flat = flatten(excerpt)
    said: set[str] = set()
    for f, a, ab in _tallies(flat):
        if f and f == counts.get("for"):
            said |= {side for side, n in (("against", a), ("abstain", ab)) if n == 0}
    first = HEADING.search(flat)
    if first is not None:
        begins = flat.rfind(". ", 0, first.start())
        lists = flat[begins + 1 if begins >= 0 else 0:]
        # a count the minutes give for a side whose names were read must be the number read: "FOR – 71 Members"
        # beside one name read is a vote read wrongly, which says nothing about the other sides
        if any(int(n) != counts.get(side, 0) for side in ("for", "against", "abstain") if counts.get(side)
               for n in _SIDE_COUNT[side].findall(lists)):
            return set()
        said |= {side for side, rx in _ZERO_AFTER.items() if rx.search(lists)}
        for m in _ZERO_BEFORE.finditer(lists):
            word = m.group("side").lower()
            said.add("against" if word == "against" else "for" if word.startswith("in") else "abstain")
        if _NONE_AGAINST_OR_ABSTAINING.search(lists):
            said |= {"against", "abstain"}
        if _UNANIMOUS.search(lists):
            said.add("against")
    return empty & said


def all_sides_read(excerpt: str, counts: dict[str, int]) -> bool:
    """Whether every side of a vote was read: each side either has names, or the minutes say it had no votes
    (``sides_said_empty``). Abstentions the minutes don't mention at all are taken to be none, as they are for a
    vote with names on two sides; abstentions mentioned but not read leave the vote with sides unread."""
    empty = {side for side in ("for", "against", "abstain") if not counts.get(side)}
    if not empty:
        return True
    unread = empty - sides_said_empty(excerpt, counts)
    if unread == {"abstain"} and not is_table_excerpt(excerpt):
        first = HEADING.search(flatten(excerpt))
        return first is None or not _ABSTAIN_WORD.search(flatten(excerpt)[first.start():])
    return not unread
