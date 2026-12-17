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
import unicodedata
from dataclasses import dataclass

from councils.parse.clean import clip

log = logging.getLogger(__name__)
_OBJ = r"(?:original |substantive |amended |revised |above )?(?:motion|amendment|recommendations?|resolutions?|budget|proposals?|report|substantive motion|item|objection)"
_TRAIL = rf"(?:\s+(?:the\s+)?amendment\s+(?:\d{{1,2}}|[A-Z])\b|\s+the\s+(?:first|second|third|fourth|fifth|sixth|1st|2nd|3rd|4th|5th|6th)\s+amendment\b|\s+(?:the\s+)?{_OBJ}\s*\(\w{{1,3}}\)(?:\s*(?:,|and)\s*\(\w{{1,3}}\))*|\s+(?:the|this|that)\s+(?!following\b)(?:(?!\b(?:are|were|was|is|be|been|recorded|follows|below|vot\w+|none|nil|abstain\w*|abstention\w*|absent|against|councill?ors?|cllrs?)\b)[^:;.()]){{1,90}}?(?=\s*:(?!\d))|\s+(?:on\s+|from\s+)?(?:the|this|that|these|those)\s+{_OBJ}(?:\s+(?:to|for|on|relating to|in respect of)\s[^:;.()]{{1,90}}?(?=\s*:))?)?(?:\s+as amended)?(?:\s*\(as (?:adjusted|amended)\))?(?:\s+below)?(?:,?\s+(?:being\s+)?present at the time of (?:the )?vot(?:e|ing))?(?:\s+were)?"
# "Abstentions – 16 being:-", "Abstentions – 1 vote being:" (Dumfries and Galloway): "being" after the count, before
# the names
_COUNT = r"(?:\s*\(\s*\d+\s*(?:total|votes?|members)?\s*\))?(?:\s*[-–]?\s*\d+\s*(?:members|councillors|votes?)?(?:\s+being)?)?"
# A Scottish division's options named with their counts, with no "for": "Motion – 17 votes being:- Katie Hagmann,
# ...", "Amendment – 10 votes being:- ...", "Counter Amendment – 22 votes being:- ..." (Dumfries and Galloway). Each is
# the side of those voting for that option, as "For the motion:" is; only with the count and "votes being", since
# "Motion" alone begins many a sentence. ("Motion – 13 being:-": "votes" left out)
_OPTION_VOTES = r"(?:counter[- ])*(?:motion|amendment(?:\s+(?:\d{1,2}|[A-Z])\b)?)\s*(?:[–—-]|:-?)\s*\d+\s+(?:votes?\s+)?being"
DIVISION_ONE_OPTION = "one option of a division read, and not the other"
# "Those voting", "Members who voted", "Those Members voting" (Staffordshire)
_WHO = r"(?:(?:those\s+(?:members\s+|councillors\s+)?|members\s+|councillors\s+)(?:who\s+)?)?"
SIDES = {
    # "Those Members voting in support of the recommendations:" (Staffordshire): "in support" only after "voting"
    "for": rf"(?<!\bnot\s)(?:{_WHO}(?:(?:votes?\s+|voting\s+|voted\s+)?(?:in\s+favour(?:\s+of)?|for)|(?:voting|voted)\s+in\s+support"
           rf"(?:\s+of)?){_TRAIL}{_COUNT}|{_OPTION_VOTES})",
    # "Members Not in Favour of the Recommendations (37)" (Newham)
    "against": rf"{_WHO}(?:votes?\s+|voting\s+|voted\s+)?(?:against|againt|not\s+in\s+favour(?:\s+of)?){_TRAIL}{_COUNT}",
    "abstain": rf"{_WHO}(?:voting\s+to\s+)?(?:abstentions?|abtentions?|absentions?|abstenions?|abstensions?|astentions?|abstained|abstaining|abstain|abstained from voting)(?:\s+(?:from|on)\s+(?:the\s+vote|voting))?{_TRAIL}{_COUNT}",
    # not a side: ends the list before it ("Not voting: Councillors Bailey ..."; "Absent: ..."; "Absent/Did not vote:
    # (1)", Plymouth)
    "none": rf"{_WHO}(?:(?:present\s+)?not\s+voting|did\s+not\s+vote|no\s+vote|absent|not\s+present)(?:\s*/\s*(?:did\s+not\s+vote|not\s+voting))?(?:\s+(?:from|in)\s+the\s+(?:vote|meeting|chamber|room))?{_COUNT}",
}
HEADING = re.compile(
    # a heading ends with a colon or dash, or runs straight into "Councillors ..."
    # not a total ("Total in favour: 20", Gosport), the reasons for a decision ("Reason for the decision:", Dartford)
    # nor what was recorded ("the names of Members voting for and against recommendation (iv) were recorded", Gosport)
    "|".join(rf"(?P<{side}>(?<![\w-])(?<!total\s)(?<!reason\s)(?<!reasons\s)(?<!for\sand\s){pattern}(?:\s*(?::-|:|–(?!\d)|—|-(?!\d))\s*|\.?\s+(?=councill?ors?\b|cllrs?\b|alderm[ae]n\b)|(?<=\))\s*\.?(?:\s+|$)"
             rf"|(?:(?<=(?-i:Abstentions))|(?<=(?-i:Abstention))|(?<=(?-i:Abstenions))|(?<=(?-i:Absentions))"
             rf"|(?<=(?-i:ABSTENTIONS))|(?<=(?-i:ABSTENTION))|(?<=(?-i:ABSENTIONS))|(?<=(?-i:Against))|(?<=(?-i:AGAINST)))"
             rf"\s+(?=(?-i:[A-Z][a-z]))"
             rf"|\s+(?=(?:none|nil)\b)"
             # "Abstention – 1 being John Denerley." (Dumfries and Galloway): "being" and a name, with no colon
             rf"|(?<=\bbeing)\s+(?=(?-i:[A-Z][a-z]))"
             # "Those abstaining were Prof J W Raine (1)" (Worcestershire): "were" and a title, with no colon
             rf"|(?<=\bwere)\s+(?=(?-i:Mr|Mrs|Ms|Miss|Dr|Prof)\.?\s+(?-i:[A-Z]))))"
             for side, pattern in SIDES.items()),
    re.I,
)
# Where a list of names ends: the end of a sentence followed by something that isn't a name.
_STOP = re.compile(
    r"\.\s+(?=[(\d])|^\s*(?=(?:motion|amendment|recommendations?|proposals?|objection)s? (?:was |were )?(?:carried|lost|fell|defeated|agreed)\b)"
    r"|(?:\.\s+|\s+)(?=(?:upon|on being|the (?:motion|amendment|original|substantive|recommendations?|mayor declared|chair declared)"
    r"|resolved|it was|accordingly|there (?:were|was)|therefore|this was|having|following|\d+ (?:members?|councillors) having\b|interests? (?:were|was) declared|(?-i:As)\s|in accordance|councillor \w+ (?:then|moved|asked|requested|abstained|voted)"
    r"|the (?:(?:lord|deputy|civic) )*mayor (?:abstained|did|announced|ruled|then|voted)"
    # "The Chair, Councillor McPeake declared ..." (Mid Ulster), but a list runs on past "the chair" in lower case before a
    # comma or semicolon: "The Mayor (Councillor Dean Fitzpatrick) in the chair; Deputy Mayor ..." (Rotherham),
    # "Hocking, Jones, the Chairman, Lake, ..." (Teignbridge)
    r"|the (?:vote|result|following|council|meeting|lord mayor|leader|amended|recommendations)\b"
    r"|(?-i:The)\s+chair(?:man)?\b|the\s+chair(?:man)?\b(?!\s*[;,])"
    r"|one abstention|decisions?:"
    r"|(?:(?-i:COUNCIL)\s+)?decision\s+(?-i:[A-Z])"   # "... and Reid. Decision Council agreed the amendment."
    r"|decision\s+\d{1,3}(?:\.\d{1,3})+\s+(?-i:[A-Z])"   # "... and John Young. Decision 3.4 AGREED ..." (Dumfries and Galloway)
    r"|a recorded vote|a named vote|(?<!,\s)\(\w\)\s|\d+\.\s"     # "(b) ...", not "Hayes, (G) Hook, (J) Hook" (Teignbridge)
    r"|(?:motion|amendment|recommendations?|proposals?|objection)s? (?:was |were )?(?:carried|lost|fell|defeated|agreed)\b"
    r"|total (?:equals|votes|number|for|against|abstain\w*|abstentions?|in favour)\b|totals?\s*[:=]\s*\d))"
    # a count in brackets that ends a list, before what follows it: "... Smith and Tolland (14); Bailies Keenan ..."
    # (Dundee), "... and Richardson (6) - Lord Provost Borthwick ... being absent"; never a count before the names
    # ("FOR: (8) – Cllrs Cane, Dupré, ...", East Cambridgeshire)
    r"|(?:(?<=[^\W\d_]\s\(\d\))|(?<=[^\W\d_]\(\d\))|(?<=[^\W\d_]\s\(\d\d\))|(?<=[^\W\d_]\(\d\d\))"
    r"|(?<=[^\W\d_]\s\(\d\d\d\))|(?<=[^\W\d_]\(\d\d\d\)))\s*(?=[;–—-]\s)"
    # a new sentence that isn't a name: "Councillor Gill. The proposed motion therefore FELL."
    r"|(?<=\w\w)(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bDr)(?<!\bSt)\.\s+(?=(?-i:[A-Z][a-z]+\s+(?!and\b)[a-z]))",
    re.I,
)
_OUTCOME = re.compile(r"\b(carried|lost|defeated|fell|was not carried|not carried|agreed|approved|rejected)\b", re.I)
# Not "MA", which is as often a member's initials ("McKillop MA", Causeway Coast and Glens) as a degree, nor "Ma"
# "Alderman" and "Ald" only before a name: "Alderman J Smith", but "Steve Alderman" is a member's whole name
# (Pembrokeshire; the research plan's K9)
_HONOURS = re.compile(r"\b(?:(?-i:AM)|BEM|OBE|MBE|CBE|JP|J\.P|DL|KC|QC|MP|MSc|BSc|BA|PhD|FRSA|Dr|Mr|Mrs|Ms|Miss|Cllr|Cllrs|"
                      r"Councill?ors?|Cynghorydd|Cynghorwyr|Sir|Dame|Rev|Revd|Prof)\b\.?"
                      r"|\b(?:Alderm[ae]n|Ald)\b\.?(?=\s*(?-i:[A-Z]))", re.I)
# Letters after a member's full name, as Barnet's list gives them ("Stephen Sowerby MA", "Melvin Cohen LLB", "Dean
# Cohen BSc (Hons)", "Alex Prager BA (Hons) ACA"): taken off only after two words of a name or more, so that "MA" is
# never taken from a name it is part of ("McKillop MA", where they are initials: decision 68; the research plan's K8)
_LETTERS = (r"MA|LLB|LLM|BA|BSc|MSc|MBA|PhD|BEd|MEd|BEng|MEng|CEng|ACA|FCA|ACCA|FCCA|CIPFA|MRTPI|FRICS|MRICS|FRSA"
            r"|BEM|OBE|MBE|CBE|JP|DL|KC|QC|MP")
_AFTER_NAME = re.compile(rf"^(?P<name>(?:[A-Z][\w'’.-]*\s+){{1,4}}?[A-Z][\w'’-]*[a-z][\w'’-]*)"
                         rf"(?P<letters>(?:,?\s+(?:(?-i:{_LETTERS})\b|\(\s*Hons\.?\s*\)|Hons\b))+)\s*$")


def without_letters(name: str) -> str:
    """A name without the letters after it, where they follow a whole name: "Councillor Stephen Sowerby MA" ->
    "Councillor Stephen Sowerby"; "Dean Cohen BSc (Hons)" -> "Dean Cohen"; "McKillop MA" stays as it is."""
    lead = re.match(r"^\s*(?:(?:councill?or|cllr\.?|cynghorydd|alderman|ald\.?)\s+)?", name, re.I)
    rest = name[lead.end():]
    m = _AFTER_NAME.match(rest.strip())
    return f"{name[:lead.end()]}{m.group('name')}" if m else name


_ROLE = re.compile(r"\b(?:the\s+|elected\s+)(?:(?:civic|lord|deputy|worshipful(?:\s+the)?)\s+)*(mayor|chair(?:man|woman|person)?|presiding member|vice[- ]chair)\b", re.I)
# "the Deputy Mayor, Councillor Ed Foley"; "His Worshipful the Mayor Councillor Salim Chowdhury" -> one name
_ROLE_THEN_NAME = re.compile(
    r"\b(?i:(?:(?:his|her)\s+)?(?:worshipful\s+)?(the\s+(?:(?:civic|lord|deputy|worshipful(?:\s+the)?)\s+)*"
    r"(?:mayor|chair(?:man|woman|person)?)(?:\s+of\s+(?:the\s+)?council)?)),?\s+(?i:councill?or|cllr)\.?\s+((?:[A-Z][\w'.-]*\s+){0,3}?[A-Z][\w'-]+)"
    r"(?=\s*(?:,|;|\band\b|&|\(|\.|$))")
_ROLE_BEFORE_COUNCILLOR = re.compile(r"\b(?:the (?:deputy )?mayor|the (?:vice[- ])?chair(?:man)?),?\s*(?=councillor)", re.I)
# "the Mayor of Doncaster, Ros Jones": an elected mayor, who isn't a councillor
_ELECTED_MAYOR = re.compile(r"\b(?i:(the\s+mayor\s+of\s+[a-z]+(?:\s+[a-z]+)?)),\s+([A-Z][a-z'-]+\s+[A-Z][\w'-]+)"
                            r"(?=\s*(?:,|;|\band\b|&|\.|$))")
# A role title a council writes with a member's name, in its lists or its minutes: the office, never the name
# (the research plan of 8 December 2026, K7: PAR-FC-07). Not a peer's title: "Lord Bailey" is his name.
_ROLE_NOUN = r"(?:mayor|provost|conven[eo]r|chair(?:man|woman|person)?|presiding\s+member)"
_ROLE_TITLE = (r"(?:(?:lord|deputy|depute|vice|civic|elected|directly\s+elected|executive|city|ceremonial)[\s-]+)*"
               rf"{_ROLE_NOUN}")
_TITLE_FIRST = re.compile(
    r"^\s*(?:(?:his|her)\s+)?(?:the\s+)?(?:(?:right\s+|rt\.?\s+)?(?:hon(?:ourable)?\.?|worshipful)\s+)*(?:the\s+)?"
    rf"{_ROLE_TITLE}(?:\s+of\s+(?:the\s+)?council)?\s*[,:]?\s*(?=(?:councill?or|cllr)\b|(?-i:[A-Z]))", re.I)
_TITLE_AFTER = re.compile(
    rf"\s*(?:,\s*(?:the\s+)?{_ROLE_TITLE}(?:\s+of\s+(?:the\s+)?council)?|,\s*(?:councill?or|cllr)\.?"
    rf"|\(\s*(?:the\s+)?{_ROLE_TITLE}\s*\)"
    r"|\s[-–—]\s+[^-–—]*\b(?:leader|cabinet|member|mayor|chair\w*|provost|conven[eo]r|portfolio|spokes\w*|executive"
    r"|lead|deputy|champion|whip|speaker)\b.*)\s*$", re.I)
# a name that is only a role title: "Lord Provost", "the Depute Provost", "Mayor", "The Worshipful the Mayor"
_ONLY_ROLE = re.compile(
    r"(?:(?:his|her)\s+)?(?:the\s+)?(?:(?:right\s+|rt\.?\s+)?(?:hon(?:ourable)?\.?|worshipful)\s+)*(?:the\s+)?"
    rf"{_ROLE_TITLE}(?:\s+of\s+(?:the\s+)?council)?|vice[- ]chair(?:man|woman|person)?", re.I)


def plain_name(name: str) -> str:
    """A member's name without the role title a council writes with it, which is an office, not a name, and is often
    the one they hold now rather than on a meeting's date: "The Right Worshipful the Lord Mayor Councillor Gemma
    Rolstone", "David Cameron, the Lord Provost", "Provost Lorraine Cameron", "Elected Mayor, Gordon Oliver",
    "Barry Rawlings - Leader of the Council and Cabinet Member for ...", "Lord Sahota, Councillor" -> the name
    alone (and "Councillor" before it dropped). A peer keeps their title ("Lord Bailey"); a name that is only a role
    ("Lord Mayor") is kept as it is."""
    out = name.strip()
    for _ in range(2):
        out = _TITLE_FIRST.sub("", out)
        # ... and "County Councillor" (Pembrokeshire), whose "County" is no first name
        out = re.sub(r"^(?:county\s+)?(?:councill?or|cllr\.?|cynghorydd)\s+(?=\S)", "", out, flags=re.I)
        out = _TITLE_AFTER.sub("", out).strip(" ,")
    return out if re.search(r"[A-Za-z]", out) else name.strip()


def only_role(written: str) -> bool:
    """Whether a name as written is only a role title ("Lord Provost", "The Mayor"), which only the meeting's record
    of who held that role can say who it is."""
    return bool(_ONLY_ROLE.fullmatch(" ".join(written.replace(".", " ").split())))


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
    if words[0].lower() in _NOT_NAME_STARTS:
        return False                                # "That the United Kingdom abstained on this vote" (Renfrewshire)
    return all(w[0].isupper() or w.lower() in _PARTICLES or w.lower() in ("the", "councillor", "cllr")
               for w in words)


_NOT_NAME_ENDINGS = {"the", "one", "members", "councillors", "following", "under", "resolved", "motion", "amendment",
                     "a", "an", "of", "to", "and", "votes", "vote"}
_NOT_NAME_STARTS = {"that", "this", "these", "it", "there", "which", "we", "they"}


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
    """"The Worshipful the Lord Mayor", "Lord Mayor" -> "mayor"; "Chairman of the Council" -> "chair council";
    "Depute Provost" -> "deputy provost"; "Convenor" -> "convener"."""
    role = re.sub(r"\bdepute\b", "deputy", re.sub(r"\bconvenor\b", "convener", role.lower()))
    words = re.sub(r"\b(?:chair(?:man|woman|person))\b", "chair", role).replace("-", " ").replace(".", " ").split()
    return " ".join(w for w in words if w not in {"the", "his", "her", "worshipful", "civic", "lord", "elected", "of",
                                                  "right", "rt", "hon", "honourable"})


class Matcher:
    def __init__(self, members: list[Member]):
        # each member by their name without a role title the council wrote with it ("David Cameron, the Lord
        # Provost"): a role is matched only by who held it at the meeting (``Member.role``), never by a title in a
        # name, which is often the one they hold now (PAR-FC-07)
        self.members = [Member(m.member_id, without_letters(plain_name(m.name)), m.role) for m in members]
        members = self.members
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

    def how_well(self, written: str, member_id: str) -> int:
        """How closely a name as written fits the member it was matched to: 4 their whole name; 3 their first name, or
        its first letter, written first ("T Rowley" for Tony Rowley); 2 a long or short form of it ("A M Rowley" for
        Tony, Anthony); 1 only another of their names or initials ("M.S. Choudhary" for Sophia Choudhary), or the
        surname alone."""
        member = next((m for m in self.members if m.member_id == member_id), None)
        if member is None:
            return 0
        if " ".join(_HONOURS.sub(" ", written).split()).lower() == " ".join(_HONOURS.sub(" ", member.name).split()).lower():
            return 4
        given, theirs = _given(written), _given(member.name)
        if not given or not theirs:
            return 1
        first = given[0]
        if _INITIALS.match(first) or len(first.strip(".")) == 1:
            if _letters(first)[:1] == _plain(theirs[0])[:1]:
                return 3
        elif _plain(first) == _plain(theirs[0]):
            return 3
        return 2 if _first_fits(first, member.name) else 1

    def without(self, *member_ids: str) -> Matcher:
        """The same members but these, to match again a name that another name in the same vote fits better, or that
        fits more than one member and only one who isn't another name in the vote."""
        return Matcher([m for m in self.members if m.member_id not in member_ids])

    def by_role(self, written: str) -> str:
        """The one member the meeting's record gives the role written ("the Lord Mayor", "Depute Provost"), or ""."""
        want = _role_key(written)
        hits = [m for m in self.members if m.role and _role_key(m.role).startswith(want)
                and ("deputy" in want) == ("deputy" in _role_key(m.role))
                and ("vice" in want) == ("vice" in m.role.lower())]
        return hits[0].member_id if len(hits) == 1 else ""

    def match(self, written: str) -> str:
        w = without_letters(written.strip())
        if len(_HONOURS.sub(" ", re.sub(r"\([^)]*\)?", " ", w)).split()) > 6 or w.count(",") >= 2:
            return ""      # a list read as one name ("( I Bastable, Mrs S Bayford, ... S D T Woodward": Fareham)
        if only_role(w):
            # only a role title: the member recorded in that role at the meeting, never anyone whose name or
            # surname looks like it ("Lord Provost" is not a member listed as "..., the Depute Provost": PAR-FC-07)
            return self.by_role(w)
        role = _ROLE.search(w)
        w = re.sub(r"\s*\((?:the\s+)?(?:(?:lord|deputy|civic|city|elected)\s+)*(?:mayor|chair\w*)\)\s*$", "", w,
                   flags=re.I) if not _ROLE.search(w.split("(")[0]) else w   # "Roy Emmett (Mayor)" -> "Roy Emmett"
        w = re.sub(r"^([A-Z][\w'-]+)\s+([A-Z])\.?$", r"\2 \1", w)    # "Barratt R" -> "R Barratt"
        w = re.sub(r"^([A-Z][\w'-]*[a-z][\w'-]*)\s+([A-Z]{2})$", r"\2 \1", w)   # "McKillop MA" -> "MA McKillop"
        inner = re.search(r"\(([^)]*)\)", w)
        rest = _HONOURS.sub(" ", w[:role.start()] + w[role.end():]).strip(" ,") if role else ""
        if inner and re.search(r"[A-Z]", inner.group(1)):
            w = inner.group(1)                      # "The Mayor (Councillor Markham)" -> "Councillor Markham"
        elif role and re.search(r"[A-Z]", rest):
            w = rest                                # "The Lord Mayor Shabir Hussain" -> "Shabir Hussain"
        elif role:
            return self.by_role(role.group(0))
        clean = " ".join(_HONOURS.sub(" ", w).split()).lower()
        if clean in self.by_full:
            return self.by_full[clean].member_id
        words = clean.split()
        if not words:
            return ""
        surname = words[-1]
        two = " ".join(words[-2:])
        given = _given(w)
        if len(words) >= 2 and two in self.by_surname and len(self.by_surname[two]) == 1 and \
                _fits([g for g in given if g.lower() not in two.split()], self.by_surname[two][0].name):
            return self.by_surname[two][0].member_id
        hits = self.by_surname.get(surname, [])
        if given:
            # a first name or initials given: only a member whose own names fit them, never another member who
            # only shares the surname ("Dean Cohen" is not Councillor Philip Cohen, "K Berberi" not Mark Berberi)
            hits = [m for m in hits if _fits(given, m.name)]
            if len(hits) > 1:
                # more than one fits ("M.S. Choudhary" fits Sophia Choudhary by its second initial): the member whose
                # first name the first word or initial written is, if only one is
                first = [m for m in hits if _first_fits(given[0], m.name)]
                hits = first if len(first) == 1 else hits
            if len(hits) > 1:
                # ... or whose initials all the initials written are, in order ("E M Giles" is Elaine Mary Giles,
                # not Elizabeth Ann Giles)
                every = [m for m in hits if _initials_fit(given, m.name)]
                hits = every if len(every) == 1 else hits
        if len(hits) > 1 and (title := _TITLE.search(written)):
            # "Mrs Callow": the one of the members it fits whose own record has the same title ("Councillor Mrs
            # Maxine Callow JP"), as Blackpool tells her from the other Callow, written "Callow"
            same = [m for m in hits if (theirs := _TITLE.search(m.name)) and _female(theirs) == _female(title)]
            hits = same if len(same) == 1 else hits
        if len(hits) == 1:
            return hits[0].member_id
        # surname first, with no comma ("Adams Christine", "Islam Mohammed Nazrul": Oldham's tables): only a member's
        # whole name, word for word, so that a first name is never taken for someone's surname
        if len(words) >= 2 and all(len(x) > 1 for x in words):
            turned = " ".join(words[1:] + words[:1])
            if turned in self.by_full:
                return self.by_full[turned].member_id
        return ""


# Short forms of first names that don't begin as the full name does, both ways: "Bob" for Robert, "Liz" for Elizabeth
_SHORT_FORMS: dict[str, str | tuple[str, ...]] = {
    "bob": "robert", "rob": "robert", "bobby": "robert", "bill": "william", "billy": "william", "will": "william",
    "dick": "richard", "rick": "richard", "rik": "richard", "joe": "joseph", "jacqui": "jacqueline",
    "jackie": "jacqueline", "trina": "katrina", "matty": "matthew", "angie": "angela", "ellie": ("eleanor", "elizabeth"),
    "tricia": "patricia", "vicki": "victoria", "jacky": "jacqueline", "vinnie": "vincent", "ted": "edward", "ned": "edward", "eddie": "edward", "harry": ("henry", "harold"),
    "jack": "john", "jim": "james", "jimmy": "james", "peggy": "margaret", "maggie": "margaret", "meg": "margaret",
    "liz": "elizabeth", "beth": "elizabeth", "betty": "elizabeth", "lisa": "elizabeth", "sandy": "alexander",
    "alex": "alexander", "sasha": "alexander", "tony": "anthony", "terry": "terence",
    "katie": ("catherine", "katherine"), "cathy": "catherine", "kath": ("catherine", "katherine", "kathleen"),
    "kathy": ("katherine", "catherine", "kathleen"), "kate": ("catherine", "katherine"), "sue": "susan", "di": "diana", "chuck": "charles",
    "charlie": "charles", "chas": "charles", "polly": "mary", "molly": "mary", "nick": "nicholas", "mick": "michael",
    "mike": "michael", "steve": "stephen", "dave": "david", "andy": "andrew", "drew": "andrew", "pat": "patrick",
    "patsy": "patricia", "trish": "patricia", "jenny": "jennifer", "jo": "joanne", "tom": "thomas", "gerry": "gerald",
    "fred": "frederick", "freddie": "frederick", "sam": "samuel", "dan": "daniel", "danny": "daniel", "ben": "benjamin",
    "matt": "matthew", "chris": "christopher", "pete": "peter", "phil": "philip", "greg": "gregory", "tim": "timothy",
    "ken": "kenneth", "ray": "raymond", "ron": "ronald", "don": "donald", "len": "leonard", "les": "leslie",
    "nat": "nathan", "tess": "teresa", "val": "valerie", "viv": "vivienne", "vicky": "victoria", "nell": "eleanor", "bev": "beverley",
    "ali": "alison", "mandy": "amanda", "mel": "melanie", "hal": "henry", "ian": "iain", "sean": "shaun", "steven": "stephen", "jon": "john",
    "kev": "kevin", "vince": "vincent", "jamie": "james", "jock": "john", "hamish": "james", "gill": "gillian",
    "nikki": "nicola", "becky": "rebecca", "debbie": "deborah", "deb": "deborah", "sandra": "alexandra",
}
# A title that says whether a member is a man or a woman, as some councils write a member's name ("Mrs Scott")
_TITLE = re.compile(r"\b(?-i:Mrs|Ms|Miss|Mr|MRS|MISS|MR)\b\.?")


def _female(title: re.Match) -> bool:
    return title.group(0).rstrip(".").lower() != "mr"


_INITIALS = re.compile(r"^(?:[A-Z]\.?\s*){1,4}$|^[A-Z]{2,4}$|^(?:[A-Z][a-z]?\.){2,4}$|^[A-Z](?:-[A-Z])+$")
# words of a role or title written beside a name, which are no first name: "Bailie Scott", "Provost L Cameron"
_TITLE_WORDS = {"bailies", "baillie", "baillies", "convener", "councillor", "leader", "chairman", "chairwoman",
                "chairperson", "speaker", "cyng", "cynghorydd", "ald", "alderman", "aldermen", "county", "borough",
                "city", "district", "town"}
# ... of which these are written only before a name, so that the last word of a name is its surname: "J Baillie"
# (Southampton has two), "Steve Alderman", "Derek Town"
_BEFORE_A_NAME = {"baillie", "alderman", "town"}


def _given(written: str) -> list[str]:
    """The first names or initials a name as written gives before the surname, without titles, honours, roles and
    what is in brackets: "Dean Cohen" -> ["Dean"]; "Cllr P. Birkinshaw" -> ["P."]; "Provost L Cameron" -> ["L"];
    "Bailie Scott" -> []; "Abdul Khan (Mayor)" -> ["Abdul"]; "the Mayor of Doncaster (Ros Jones)" -> ["Ros"]."""
    written = written.replace("’", "'")
    written = re.sub(r"^([A-Z][\w'-]*[a-z][\w'-]*)\s+([A-Z]{1,2})\.?$", r"\2 \1", written.strip())   # "Barratt R"
    inner = re.search(r"\(([^)]*[A-Za-z][^)]*)\)", written)
    if inner and _ROLE.search(written[:inner.start()]) and not _ROLE.search(inner.group(1)):
        written = inner.group(1)                    # "The Mayor (Councillor Markham)": the name is in the brackets
    written = re.sub(r"\([^)]*\)?", " ", written)  # "Tony Arbour AM (Deputy Chairman)": a role, not a name
    words = _HONOURS.sub(" ", written).replace(",", " ").split()
    words = [x for i, x in enumerate(words) if (x.lower().strip(".") not in _ROLE_WORDS | _TITLE_WORDS
             or (i == len(words) - 1 and x.lower() in _BEFORE_A_NAME)) and x.lower() not in _PARTICLES
             and re.search(r"[A-Za-z]", x)]
    return words[:-1] if len(words) >= 2 else []


def _letters(token: str) -> str:
    """"J.K." -> "jk", "MA" -> "ma", "A-M" -> "am", "Ll.M." -> "lm" (Welsh "Ll" is one letter)."""
    return "".join(p[0] for p in re.split(r"[.\s-]+", token.lower()) if p) if re.search(r"[.-]", token) \
        else token.lower()


def _one_apart(a: str, b: str) -> bool:
    """The same name with one letter more or less ("Tracy", "Tracey"; "Alan", "Allan"), one letter different in a
    long name ("Louise", "Louisa"; "Muhammed", "Muhammad"), or two letters swapped ("Ashgar", "Asghar"); never for
    names so short that this would make another name ("Dan", "Dean"; "Karen", "Karin")."""
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        if len(diff) == 1:
            return len(a) >= 6
        return len(a) >= 5 and len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and \
            a[diff[1]] == b[diff[0]]
    short, long_ = sorted((a, b), key=len)
    return len(short) >= 4 and len(long_) == len(short) + 1 and \
        any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def _forms(name: str) -> set[str]:
    """A first name and the full names it is a short form of: "harry" -> {"harry", "henry", "harold"}."""
    full = _SHORT_FORMS.get(name, ())
    return {name, *((full,) if isinstance(full, str) else full)}


def _plain(word: str) -> str:
    """Lower case, without accents: "Siân" -> "sian", "Léonie" -> "leonie"."""
    return "".join(c for c in unicodedata.normalize("NFKD", word.lower()) if not unicodedata.combining(c)).strip(".'")


def _compatible(written: str, theirs: str) -> bool:
    """One first name written in the minutes against one of a member's own: the same, one the start of the other
    ("Rob", "Robert"; "Jo", "Joanne"), one letter apart (``_one_apart``), or a short form of the other ("Bob",
    "Robert"; "Liz", "Elizabeth")."""
    a, b = _plain(written), _plain(theirs)
    if not a or not b:
        return True
    if "-" in a or "-" in b:
        # a double first name: either part ("Katherine-Ann" for Kathy, Wigan; the research plan's K8)
        return any(_compatible(x, y) for x in a.split("-") if x for y in b.split("-") if y)
    if a == b or len(a) >= 2 and len(b) >= 2 and (a.startswith(b) or b.startswith(a)) or _one_apart(a, b):
        return True
    return any(x == y or _one_apart(x, y) for x in _forms(a) for y in _forms(b))


def _fits(given: list[str], member_name: str) -> bool:
    """Whether the first names or initials written before a surname fit a member's own names. Initials fit where one
    of them is the first letter of one of the member's names or their short forms ("R A Overton" fits Richard
    Overton; "J.M. Charles" fits Mansel Charles, as Welsh members are often known by a second name; "EPJ Harvey" fits
    Liz Harvey, Elizabeth); first names written out fit where one of them is one of the member's (``_compatible``).
    A member recorded with no first name ("Dr Kumar") fits any."""
    theirs = _given(member_name)
    if not theirs:
        return True
    names = [g for g in given if not (_INITIALS.match(g) or len(g.strip(".")) == 1)]
    if names:
        # a first name written out decides, and initials beside it are middle names ("Rachael I Lake")
        return any(_compatible(g, t) for g in names for t in theirs) or \
            any(len(t.strip(".")) == 1 and _plain(t)[0] == _plain(g)[0] for g in names for t in theirs)
    initials = {f[0] for t in theirs for f in _forms(_plain(t)) if f}
    return any(x in initials for g in given for x in _letters(g))


def _initials_fit(given: list[str], member_name: str) -> bool:
    """Whether the initials written before a surname are the first letters of the member's first names, in order."""
    theirs = "".join(_plain(t)[0] for t in _given(member_name) if t)
    written = "".join(_letters(g) if _INITIALS.match(g) or len(g.strip(".")) == 1 else _plain(g)[0] for g in given)
    return len(written) > 1 and theirs.startswith(written.lower())


def _first_fits(written: str, member_name: str) -> bool:
    """Whether the first word or initial written before a surname is the member's first name, or its first letter."""
    theirs = _given(member_name)
    if not theirs:
        return False
    if _INITIALS.match(written) or len(written.strip(".")) == 1:
        return _letters(written)[:1] in {f[0] for f in _forms(_plain(theirs[0])) if f}
    return _compatible(written, theirs[0])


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


# Two names written with initials and no comma between them, as a PDF's columns lose it: "T. Venson C. Watkins",
# "R. Smith T. Venson" (Nuneaton and Bedworth; the research plan's K8). Only initials with full stops, each before one
# surname, so that no one member's name ("J.A. Jackson", "Mrs S Walker") is ever split.
_DOTTED = r"(?:[A-Z]\.\s?){1,3}[A-Z][a-z][\w'’-]*"
_TWO_DOTTED = re.compile(rf"({_DOTTED})\s+({_DOTTED})")
_SENTENCE_END = re.compile(r"(?<=\w\w)(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bDr)(?<!\bSt)(?<!\bCllr)\.\)?\s")


_LIST_HEADING = re.compile(r"(?:total|totals|none|nil|for|against|abstain\w*|absent|apologies|carried|lost|motion|"
                           r"amendment|resolved|note|the|voting|votes?)\b", re.I)


def split_names(segment: str) -> list[str]:
    """"The Mayor (Councillor Markham), and Councillors Barnard, D Birkinshaw and Smith." -> names."""
    # a count in brackets after the last name ends the list: "... White and Young (11) With no Councillors voting"
    segment = re.sub(r"(?<=[A-Za-z.])\s*[(\[]\s*\d+\s*[)\]]\s+(?=[A-Z][a-z]+(?:\s+[a-z]|\s*$)).*$", "", segment)
    # ... and so does a bracket of prose: "... McCullough and Power (During the debate on the motion the Lord Mayor
    # adjourned the meeting ...)" (Manchester), "... and Michael Williams [22] [Councillors Di Clements and Sam Kurtz
    # were not present ...]" (Pembrokeshire), never a role ("Smith (Deputy Mayor)"); a bracket the list's end cut
    # short ("Power (During the debate on") needs fewer words to be prose
    for bracket in re.finditer(r"\s*[(\[]([^()\[\]]*)([)\]]|$)", segment):
        prose = [w for w in re.findall(r"\b[a-z]{2,}\b", bracket.group(1)) if w not in _PARTICLES and w != "and"]
        if len(prose) >= (4 if bracket.group(2) else 2):
            segment = segment[:bracket.start()]
            break
    s = re.sub(r"\s*[(\[]\s*\d+\s*(?:votes?|members?|total)?\s*[)\]]", " ", segment, flags=re.I)
    s = re.sub(r"\s+\.(?=\s|$)", ".", s)                                                # "Stainton [24]. No"
    s = re.sub(r"\s*[(\[]\s*total\s*[:=-]?\s*\d+\s*[)\]]", " ", s, flags=re.I)                 # "Daws (Total: 1)"
    s = re.sub(r"\s*[-–—]?\s*\btotal\s*[:=-]?\s*(?:\d+\b|$)", " ", s, flags=re.I)          # "Mrs Wright - total 36"
    s = re.sub(r"(?<=[A-Za-z.])\s+[-–—]\s*\d+\s*$", "", s)                               # "... and Watson - 11"
    s = re.sub(r"(?<=[A-Za-z.])\s*=\s*\d+\s*(?:votes?)?\s*\.?\s*$", "", s, flags=re.I)        # "... E Winstanley = 26 votes"
    s = re.sub(r"^\s*\d+\s*(?:votes?)?\s*(?::-|:|-|–|as follows;?-?)\s*", " ", s)      # "FOR: 40:- Bawn, ..."
    s = re.sub(r"^\s*\d+\s+(?=cllrs?\b|councill?ors\b)", " ", s, flags=re.I)              # "12 Cllrs. Bawn, ..."
    s = s.replace("?", " ").replace("~", " ").strip().rstrip(".;")                          # ticks lost as "?"
    while s.endswith(")") and s.count("(") < s.count(")"):     # "... Ward and Kohler.)": the minutes' own bracket
        s = s[:-1].rstrip(" .;")
    s = re.sub(r"\)\s+in\s+the\s+chair\b", ")", s, flags=re.I)       # "The Mayor (Councillor Dean Fitzpatrick) in the chair"
    # "Councillor Tim Anderson Councillor Jon Askew ...": each "Councillor" starts a name (Guildford), the comma of a
    # role before one no separator of the list's ("... Councillor Paul Abbey The Mayor, Councillor Marsha Moseley")
    each = len(re.findall(r"\bcouncillor\b", s, re.I))
    per_councillor = each >= 2 and len(re.findall(r",|;|\band\b", _ROLE_BEFORE_COUNCILLOR.sub("", s))) < each - 1
    if not per_councillor:
        s = _ROLE_THEN_NAME.sub(lambda m: f"{m.group(1)} (Councillor {m.group(2)})", s)
    s = _ELECTED_MAYOR.sub(lambda m: f"{m.group(1)} ({m.group(2)})", s)
    if per_councillor:
        s = _ROLE_BEFORE_COUNCILLOR.sub("", s)
        s = re.sub(r"\bcouncillor\b", ",", s, flags=re.I)
    # "R. Baxter – Payne", "R. Baxter- Payne" (Nuneaton): a double-barrelled name, spaced; not a role after a name
    s = re.sub(r"(?<=[a-z])(?:\s+[-–]\s*|\s*[-–]\s+)(?=[A-Z][a-z]+\b)"
               r"(?!(?:Chair|Chairman|Vice|Deputy|Mayor|Lord|Leader|Cabinet|Provost|Group|Labour|Conservative)\b)",
               "-", s)
    s = re.sub(r"\b(?-i:(Councill?ors?|Cllrs?))(?=[A-Z][a-z])", r"\1 ", s)    # "CouncillorThavathuray Jeyaranjan"
    s = re.sub(r"(?<=[a-z]{3})(?=[A-Z]\.\s)", ", ", s)     # "N. ZammettG. Williams": "G." starts the next name
    # aldermen: Northern Ireland, and the City of London; but "Steve Alderman" is a name (Pembrokeshire)
    s = re.sub(r"\bcouncill?ors?\b:?|\bcllrs?\b\.?|\balderm[ae]n\b:?(?=\s*(?-i:[A-Z]))", "", s, flags=re.I)
    # "Black (Matthew) Black (Phillip)": two members of one surname, told apart by their first names in brackets, the
    # separator between them left out (Lancaster; the research plan's K11)
    s = re.sub(r"\)\s+(?=[A-Z][\w'’-]+\s*\()", "), ", s)
    parts = re.split(r",|;|\band\b|&", s)
    if len(parts) == 1 and len(parts[0].split()) > 4 and all(w[0].isupper() for w in parts[0].split()):
        unrun = _unrun(parts[0])
        # ... but initials on their own are no name: "A W G A Stockwell" (Broxtowe) is one member's name
        if not any(re.fullmatch(r"[A-Z]\.?(?:\s+[A-Z]\.?)*", u) for u in unrun):
            parts = unrun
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
        if two := _TWO_DOTTED.fullmatch(p):
            names += [two.group(1), two.group(2)]   # "T. Venson C. Watkins": two members, the comma lost
            continue
        names.append(p)
    # a role title written after the only name, with no "the": "Councillor Jason Fazackarley, Lord Mayor" is one
    # member (Portsmouth; the research plan's K8), where "..., the Mayor and Brown" is the mayor besides, and so is
    # the role in a longer list ("Chairman, Mark Turner, ..., Tim Gwilliam, Vice Chairman": Forest of Dean)
    joined: list[str] = []
    for n in names:
        if (len(names) == 2 and joined and only_role(n) and not re.match(r"\s*the\b", n, re.I) and looks_like_name(joined[-1])
                and len(joined[-1].split()) >= 2 and not only_role(joined[-1])):
            joined[-1] = f"{joined[-1]} ({n.strip()})"
        else:
            joined.append(n)
    names = joined
    # "The Mayor (Councillor Markham)" splits inside the brackets only if they held a comma; rejoin unbalanced brackets
    # ... but not a list that opens with a bracket, which is the list's own ("( I Bastable, Mrs S Bayford, ...":
    # Fareham, whose bracket never closes): each of its names is one
    out: list[str] = []
    for n in names:
        if out and out[-1].count("(") > out[-1].count(")") and not out[-1].lstrip().startswith("(") \
                and ")" in n:
            out[-1] = f"{out[-1]}, {n}"
        else:
            out.append(n)
    return [re.sub(r"^\(\s*", "", n) if n.lstrip().startswith("(") and ")" not in n else n for n in out]


MOTION_OR_AMENDMENT = "motion or amendment"   # a Scottish division: "for" is the motion, "against" the amendment


def _is_amendment(heading: str) -> bool:
    """A heading for an amendment's supporters, not the motion's: "For Amendment 1", "voted for the amendment"."""
    return bool(re.search(r"\bamendment", heading, re.I)) and not re.search(r"\bmotion\b", heading, re.I)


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
# The count, the side, then the names in brackets: "With 26 voting in favour (Councillors Bradford, ... and Waters) and
# 7 against (Councillors Ackroyd, ...) and no abstentions", "with 6 members voting in favour (Councillors ...) and 27
# members voting against (Councillors ...)" (Norwich; 16 December 2026). Read as "namely" is.
COUNTED = re.compile(
    r"\b(?P<count>\d{1,3})\s+(?:members?\s+|councillors?\s+)?(?:(?:voting|voted)\s+)?"
    r"(?P<side>in favour|for|against|abstaining|abstained|abstentions?)"
    r"\s*\(\s*(?:councill?ors?|cllrs?)\.?\s+(?P<names>[^()]*(?:\([^()]*\)[^()]*)*)\)",
    re.I,
)
# "(Councillors K Barton, I J Bastable ... voting in favour and Councillors X and Y voting against)"
# In lower case: "... Wright and Zafar Voting against - Abstaining ..." is a list's headings, not sides after names
INLINE_SIDE = re.compile(r"\s+(?:voting\s+(?P<side>(?i:in favour|for|against))|(?P<abst>abstaining|abstained))\b")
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
            found = list(NAMELY.finditer(flat))
            found += [m for m in COUNTED.finditer(flat) if not any(m.start() < n.end() and n.start() < m.end()
                                                                   for n in found)]
            found.sort(key=lambda m: m.start())
            hits = [(m.start(), m.end(), "abstain" if m.group("side").lower().startswith("abst")
                     else _SIDE_WORD[" ".join(m.group("side").lower().split())],
                     [] if m.groupdict().get("none") else split_names(m.group("names") or "")) for m in found]
            if strict and any(m.group("count") and (_number(m.group("count").lower()) != len(names)
                                                    or any(_unread(m.group("names") or "", names)))
                              for m, (_, _, _, names) in zip(found, hits, strict=True)):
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


def _said_of(text: str, m: re.Match) -> str:
    """What a result is said of, where the words say: "The amendment was carried" -> "amendment"; "Council agreed the
    motion" -> "motion"; "" where they name neither, or something else ("the recommendations were carried")."""
    # the nearest: "... 5 members having voted for the first amendment and 13 members having abstained, the motion was
    # declared carried" is said of the motion (Renfrewshire)
    before = re.search(r"^.*\b(motion|amendment|recommendations?|proposals?|budget|report|resolutions?)\b"
                       r"(?!\s+(?:\d|[A-Z]\b|no\.?\s*\d))[^.;:]{0,60}$", text[max(0, m.start() - 80):m.start()],
                       re.I | re.S)
    if re.search(r"\bamendments?\s+(?:\d|[A-Z]\b|no\.?\s*\d)[^.;:]{0,60}$", text[max(0, m.start() - 80):m.start()]):
        return ""                                  # "Amendment 2 fell": one of several, not the amendment of a division
    if before:
        return before.group(1).lower() if before.group(1).lower() in ("motion", "amendment") else ""
    after = re.match(r"\s+(?:to\s+)?(?:the\s+)?(?:(?:original|substantive|amended|first|second|third|\w+'s)\s+)?"
                     r"(motion|amendment)\b", text[m.end():m.end() + 40], re.I)
    return after.group(1).lower() if after else ""


def _result(text: str, question: str, last: bool = False) -> tuple[str, bool]:
    """The result a sentence gives (its first, or ``last``) for a vote on ``question``, and whether it gives one for
    another question instead (PAR-FC-10): "carried" or "lost"; for a Scottish division (MOTION_OR_AMENDMENT), "motion
    carried" or "amendment carried" where the words say which, as "carried" alone does not; nothing from "The
    substantive motion was carried" after a vote on an amendment, which is the next question's result. (A heading
    "For the motion" is often a vote on an amendment's, so a result said of an amendment after it is not refused.)"""
    found = list(_OUTCOME.finditer(text))
    if not found:
        return "", False
    m = found[-1] if last else found[0]
    said = _outcome(m.group(0))
    of = _said_of(text, m)
    if question == MOTION_OR_AMENDMENT:
        if not of:
            return "", False
        won = of if said == "carried" else ("amendment" if of == "motion" else "motion")
        return f"{won} carried", False
    if question == "amendment" and re.search(r"\b(?:substantive|original)\s+motion\b[^.;:]{0,60}$",
                                             text[max(0, m.start() - 80):m.start()], re.I):
        return "", True
    return said, False


_CASTING = re.compile(r"\bcasting\s+vote\b", re.I)
_NOT_CAST = re.compile(r"\b(?:declined|did\s+not|not\s+to|chose\s+not|without)\b[^.]{0,40}\bcasting\s+vote\b"
                       r"|\bcasting\s+vote\b[^.]{0,30}\bnot\s+(?:used|exercised|cast)\b", re.I)


def _casting(sentence: str, question: str) -> str:
    """The side a chair's casting vote was given to, where a sentence says ("the Mayor elected to use their casting
    vote in favour of the amendment"; "The Mayor had the casting vote and voted against"), as a result: "carried" or
    "lost", or for a Scottish division which of the two was carried; "" where it doesn't say, or says of another
    question (PAR-FC-04)."""
    if not _CASTING.search(sentence) or _NOT_CAST.search(sentence):
        return ""
    side = re.search(r"\b(?:(?P<for>in\s+favour|for|supported|support)|(?P<against>against|opposed|oppose))\b"
                     r"(?:\s+(?:of\s+)?(?:the\s+)?(?:(?:original|substantive|amended)\s+)?(?P<of>motion|amendment)\b)?",
                     sentence[_CASTING.search(sentence).end():], re.I)
    if not side:
        return ""
    of = (side.group("of") or "").lower()
    if question == MOTION_OR_AMENDMENT:
        if not of:
            return ""
        won = of if side.group("for") else ("amendment" if of == "motion" else "motion")
        return f"{won} carried"
    if of and question in ("motion", "amendment") and of != question:
        return ""
    return "carried" if side.group("for") else "lost"


# A resolution that gives a result in its first words, with nothing quoted or set out first: "RESOLVED that the motion
# was carried" (Nuneaton and Bedworth), "It was therefore RESOLVED that the amendment in the name of Councillor ...
# was declared LOST" (Portsmouth), "RESOLVED - (a) The updates ... be approved" (Darlington), "RESOLVED: Council
# AGREED:" (Cardiff); never "RESOLVED as follows: “... the motion was lost ...”" (PAR-FC-03)
_RESOLVED_RESULT = re.compile(
    r"^\s*(?:[:–—-]\s*)?(?:\(?[a-z0-9]{1,3}[.)]\s+)?(?:that:?\s+)?(?:\(?[a-z0-9]{1,3}[.)]\s+)?"
    r"(?:(?:the\s+)?(?:council|committee|cabinet)\s+(?P<agreed>agreed|approved)\b"
    r"|[^.:;“”\"]{0,160}?\b(?:was|were|is|be|been)\s+(?:therefore\s+)?(?:declared\s+)?(?:to\s+(?:have\s+been|be)\s+)?"
    r"(?:as\s+)?(?P<word>carried|lost|defeated|fell|rejected|agreed|approved|adopted)\b)", re.I)
# "The Lord Mayor declared the recommendations in part 1 of the Cabinet report as ADOPTED" (Westminster)
_ADOPTED = re.compile(r"\bdeclared\b[^.;:]{0,120}?\b(?:as\s+)?adopted\b", re.I)
# Words after a result given before a vote's lists that move on to another question: the result was that question's
# ("The amendment was lost. The original proposals then became the substantive motion and the voting was recorded as
# follows"; "As a vote on the amendment was not carried the Deputy Lord Mayor called for a vote on the
# recommendations": the research plan's K8)
# ... "then", "substantive" and the like only in a sentence after the result's own: "this amendment was carried and
# formed part of the substantive motion. Those in favour ..." (Worcestershire) is the amendment's vote and result
_MOVES_TO = re.compile(r"\bput\s+(?:\w+\s+){0,3}to\s+(?:the\s+)?vote\b|\bcalled\s+for\s+a\s+vote\b|\bvoted\s+upon\b"
                       r"|\bupon\s+being\s+put\b", re.I)
_NEXT_QUESTION = re.compile(r"\b(?:then|thereupon|subsequently|next|substantive|original|became)\b", re.I)


def _moves_to(words: str) -> bool:
    """Whether the words from a result given before a vote's lists ("fell. A recorded vote was taken on the
    substantive motion ...") move on to another question (``_MOVES_TO``)."""
    own = _SENTENCE_END.search(words)
    return bool(_MOVES_TO.search(words) or own and _NEXT_QUESTION.search(words[own.end():]))


def _resolved(words: str, question: str) -> str:
    """The result a resolution gives in its first words (``_RESOLVED_RESULT``), or ""."""
    m = _RESOLVED_RESULT.match(words)
    if not m:
        return ""
    if question == "amendment" and not re.search(r"\bamendment\b", words[:m.end()], re.I):
        return ""        # "RESOLVED (1) That the following ... be approved" after a vote on an amendment: the motion's
    if m.group("agreed"):
        return "" if question == MOTION_OR_AMENDMENT else "carried"
    word = m.group("word").lower()
    if word == "adopted":
        word = "carried"
    return _result(words[:m.end()].replace(m.group("word"), word), question)[0]


_NEITHER = re.compile(r"\bneither\s+the\s+(?:motion|amendment)\b|\bboth\s+fell\b", re.I)


def _outcome_near(flat: str, start: int, names_end: int, prev_end: int, next_start: int, question: str = "",
                  tied: bool = False, sizes: tuple[int, int] | None = None) -> str:
    """The result given in the sentences straight after the names ("Amendment Lost."; "Following the vote, the
    motion was declared LOST."; "RESOLVED that the motion was carried"), up to one that moves on to another question;
    else the last one given just before the vote ("... was put to the vote and was lost. The votes were recorded as
    follows: ..."), unless the words after it move on to another question ("The amendment was lost. The original
    proposals then became the substantive motion and the voting was recorded as follows", the research plan's K8). A
    result said of the other question (the motion's, after a vote on an amendment) is not this vote's (``_result``).
    Where the sides are equal (``tied``) and the chair's casting vote decided it, the result says so: "carried on the
    casting vote"; where the casting vote and the result the minutes give disagree, there is none (PAR-FC-04)."""
    after = flat[names_end:min(next_start, names_end + 300)].lstrip(" .;?")
    found, cast = "", ""
    for sentence in _SENTENCE_END.split(after):
        if re.search(r"\b(?:then|put to|moving to|original|subsequently|next)\b", sentence, re.I):
            break                                    # the result of the next question, not this one
        if _NEITHER.search(sentence):
            return ""                                # "neither the motion nor amendment received the required
                                                     # two-thirds majority and both fell" (Renfrewshire): no result
        if tied and not cast:
            cast = _casting(sentence, question)
        # a motion moved, or a resolution set out, is another question's, or this one's words: what follows it isn't
        # this vote's result ("It was therefore RESOLVED as follows: “... the motion was lost ...”": PAR-FC-03),
        # unless the resolution's first words give it ("RESOLVED that the motion was carried")
        moved = re.search(r"\b(?:moved|resolved)\b", sentence, re.I)
        said, other = _result(sentence[:moved.start()] if moved else sentence, question)
        if not said and not other and (adopted := _ADOPTED.search(sentence[:moved.start()] if moved else sentence)):
            said = _result("carried" + sentence[adopted.end():], question)[0] if question == MOTION_OR_AMENDMENT \
                else "carried"
        if other:
            break
        if said and not found:
            found = said
            if not tied:
                break
        if moved:
            if not found and moved.group(0).lower() == "resolved":
                found = _resolved(sentence[moved.end():], question)
                # a resolution the names read contradict ("RESOLVED: That the Council agreed the Budget" after 24
                # for and 32 against: Merton) is the next question's: the result before the lists is looked for
                if sizes and (found == "carried" and sizes[0] < sizes[1] or found == "lost" and sizes[0] > sizes[1]):
                    found = ""
            break
    if not found and not cast:
        text = flat[max(prev_end, start - 300):start]
        results = list(_OUTCOME.finditer(text))
        last = results[-1] if results else None
        if last and not _moves_to(text[last.start():]):
            found = _result(text, question, last=True)[0]
    if cast:
        if found and found != cast:
            return ""                                # the minutes' result and the casting vote disagree: say neither
        return f"{cast} on the casting vote"
    return found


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
# "... and Councillors Cruickshank and Scullin declining to vote" (Dundee): they abstained
# A side written in capitals after its names and a dash: "Councillors Hugh Evans ... and Mark Young – IN FAVOUR"
_DASH_SIDE = re.compile(r"[A-Za-z.]\s*[–—-]\s*(?-i:IN FAVOUR|FOR|AGAINST|ABSTAINED|ABSTAINING|ABSTENTIONS?)\b")
_TRAILING_HEAD = re.compile(r"\b(?:(?:voted|voting|were|was)\s+(?P<against>against)|(?:voted|voting|were|was)\s+"
                            r"(?P<for>for|in\s+favour)|(?P<abstain>abstained|(?<!\d\s)(?<!\d)(?<!members\s)(?-i:abstaining)(?=\s*\)|\.\s|\.?$)|declin(?:ing|ed)\s+to\s+vote))\b"
                            r"[^.;:()\[\]]{0,80}?(?:[(\[]\s*\d+\s*[)\]])?\s*(?:\.\s+|\.?$|;\s*|,\s+(?=it\b)|(?=\s+(?-i:[A-Z]))"
                            # "... voting against and Councillor Mrs C Heneghan abstaining)." (Fareham): the end of a
                            # bracketed list
                            r"|(?=\)\s*(?:\.|$|\s+(?-i:[A-Z]))))",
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


@dataclass(frozen=True)
class _Forward:
    """A heading that _TRAILING would take for a side given after its names, which heads the names after it instead:
    "The following members voted in favour Councillor Matthew Atkins ..." (Portsmouth)."""
    m: re.Match

    def start(self) -> int:
        return self.m.start()

    def end(self) -> int:
        return self.m.end()

    def group(self, n: int = 0) -> str:
        return self.m.group(n)

    @property
    def lastgroup(self) -> str | None:
        return self.m.lastgroup


def _is_trailing(h) -> bool:
    """A side given after its names: found by _TRAILING_HEAD, or a heading like "Councillor Gunner voted against"."""
    return isinstance(h, _Head) or not isinstance(h, _Forward) and bool(_TRAILING.match(h.group(0)))


def _forward(flat: str, h):
    """``h``, or ``h`` marked as heading the names after it (``_Forward``), where it follows "the following members"
    or "those members", or runs straight into "Councillor(s)" with no stop."""
    if not _TRAILING.match(h.group(0)):
        return h
    if re.search(r"\b(?:following|those)\s+(?:members?|councill?ors?)\s*$", flat[max(0, h.start() - 30):h.start()], re.I) \
            or not re.search(r"[.;:)\]]\s*$", h.group(0)) and \
            re.match(r"\s*(?:councill?ors?|cllrs?|alderm[ae]n)\b", flat[h.end():], re.I):
        return _Forward(h)
    return h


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
# where the names before a side given after them start: after a sentence, a bracket ("(14); Bailies Keenan ...",
# "(6) - Lord Provost ..."), a colon, or members said to be absent ("... being absent when the vote was taken and")
_LEAD_SPLIT = re.compile(r"(?<=\w\w)(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bDr)(?<!\bSt)(?<!\bCllr)\.\s"
                         r"|[)\]]\s*[.;]?\s+(?:[-–—]\s+)?(?=[A-Z])|[:?]\s"
                         r"|\bbeing\s+absent\b[^;()]{0,60}?(?:;|\band\b)\s+(?=[A-Z])")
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
# ... or after a dash: "... Terry Knowles and Watson - 11" (East Lindsey)
# ... or after an equals sign: "... and E Winstanley = 26 votes" (Bridgend)
_TAIL_COUNT = re.compile(r"(?:[(\[]\s*(\d+)\s*[)\]]|\btotal\s*[:=-]?\s*(\d+)|\s[-–—]\s*(\d+)|(?<![=:])=\s*(\d+)\s*(?:votes?)?)"
                         r"\s*\.?(?:\s+[A-Z]\w*)?\s*$", re.I)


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
        short, wide = max(0, h.start() - 4), max(0, h.start() - 20)
        if re.match(r"(?:councillors|members)\b", h.group(0), re.I) and \
                (no := re.search(r"\bno\s*$", flat[short:h.start()], re.I)):
            at = short + no.start()
        elif no := re.search(r"\bno\s+(?:councillors|members)\s*$", flat[wide:h.start()], re.I):
            at = wide + no.start()
        else:
            at = -1
        if at >= 0:
            # "No Councillors voted against the recommendations.": the list before ends before "No" ("... Councillor
            # Benedict Swann No members voted against", Portsmouth, where the last name was lost: the research plan's K8)
            leads[n] = (at, [])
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


# A page's number at the foot or head of a page of a PDF's text, on a line of its own, perhaps after what the page
# prints beside it: "Page 21", "Agenda Item 7 - page 15", "CM_180626_EMC Page 9 of 15", "The City of Edinburgh
# Council – 19 September 2019 Page 4 of 46"
# ... or the number alone between dashes, as Nuneaton and Bedworth prints it: "- 73 -" (the research plan's K8)
_PAGE_LINE = re.compile(r"^\s*(?P<before>.{0,80}?)[\s,|–—-]*\bpage\s+\d{1,4}(?:\s+of\s+\d{1,4})?\s*$"
                        r"|^\s*(?P<dashes>[-–—]\s*\d{1,4}\s*[-–—])\s*$", re.I)
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
# a year may have the page's own number run into it: "Addendum - Council - 17th April 202414" (page 14)
_DATE = rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH},?\s+\d{{4}}\d{{0,3}}\b"


def _printed(words: str) -> bool:
    """Whether words beside a page's number are only what the page prints there: a date, a reference ("200224 Council
    Mins", "CM_180626_EMC"), the agenda item or "Minutes"; never a name, nor a heading."""
    s = " ".join(words.split()).strip(" ,|–—-")
    if not s:
        return True
    if HEADING.search(s) or len(s) > 80:
        return False
    return bool(re.search(_DATE, s, re.I)) or "," not in s and (
        bool(re.fullmatch(r"\S*[\d_]\S*", s)) or bool(re.fullmatch(r"agenda\s+item\s+\d+\w?", s, re.I))
        or bool(re.search(r"\d{4,}", s)) and bool(re.search(r"\b(?:min(?:ute)?s|council|committee)\b", s, re.I)))


def without_page_marks(text: str) -> str:
    """A PDF's text without what each page prints at its head or foot, which a list of names running over a page
    break would otherwise take in ("FOR: (9) Cllrs ... Wade and Wilson\\n\\nPage 21\\n\\n200224 Council Mins\\n\\n
    AGAINST: (14) ...": East Cambridgeshire; the research plan of 8 December 2026, K7: PAR-FC-11): a line that is a
    page's number, with what the page prints beside it (``_printed``), and the line just before or after it, blank
    lines aside, where that is only what the page prints. Words on a page-number line that might be part of a list
    stay, without the number. Nothing else is touched."""
    lines = text.split("\n")
    out = list(lines)
    found = False
    for i, line in enumerate(lines):
        m = _PAGE_LINE.match(line)
        if not m or re.search(r"\bpage\s+\d+\s+of\s+the\b", line, re.I):
            continue
        found = True
        out[i] = "" if m.group("dashes") or _printed(m.group("before")) else m.group("before").rstrip(" ,|–—-")
        for step in (-1, 1):
            j = i + step
            while 0 <= j < len(lines) and not lines[j].strip():
                j += step
            if 0 <= j < len(lines) and not _PAGE_LINE.match(lines[j]) and lines[j].strip() and \
                    _printed(lines[j]) and not re.fullmatch(r"\s*\d{1,3}\s*", lines[j]):
                out[j] = ""
    return "\n".join(out) if found else text


# what someone would or wouldn't do, said in the debate, is no side of a vote: "Councillor Charlie Davis ... said that
# they would not be voting for the proposals" (Greenwich; the research plan's K8)
# in lower case only: "... Wade, and Will Not voting:" (Kensington and Chelsea) is a name and a heading
_INTENT = re.compile(r"\b(?:not|never|would|will|could|should|might|intend(?:ed|s)?\s+to)(?:\s+be)?\s+$")
_SPOKE = re.compile(r"\b(?:spoke|spoken|speaking|speak|moved|moving|seconded|seconding|argued|arguing)\s*$", re.I)


def _heads_names_after(flat: str, t: _Head) -> bool:
    """Whether a side found by _TRAILING_HEAD ("voted against") is a heading for the names after it, not the side of
    the names before it: "The following members voted in favour Councillor Matthew Atkins ... The following members
    voted against Councillor Dave Ashmore ..." (Portsmouth), "... Wright and Zafar Voting against - Abstaining from
    the vote Councillors: ..." (Manchester). It is, where it follows "the following members" or "those members", or
    runs on without a stop into a name or a dash, or is written with a capital, as a heading is."""
    if re.search(r"\b(?:following|those)\s+(?:members?|councill?ors?)\s*$", flat[max(0, t.at - 30):t.at], re.I):
        return True
    if not re.fullmatch(r"(?:voted|voting)\s+(?:against|for|in\s+favour)(?:\s+of\s+the\s+\w+)?|abstained"
                        r"(?:\s+from\s+voting)?|declin(?:ing|ed)\s+to\s+vote", t.text.strip(" -–—"), re.I):
        return False      # "... voted against the recommendation (1). Councillors ..."; "... voting in favour and ..."
    return bool(re.match(r"\s*(?:councill?ors?\b|cllrs?\b|alderm[ae]n\b|[-–—]\s)", flat[t.to:], re.I)) or \
        t.text[:1].isupper()


ELECTION = "a vote between nominees (an election), which has no for and against"
# where the side heading is a nominee's: "The following members voted in favour of Councillor Payter-Harris
# Councillor Yinka Adeniran ..." (Portsmouth), "Votes for Cllr Mrs Barker-Milan" (North Kesteven), "For Councillor
# Cliff Waterman: Councillors ..." (West Suffolk), "the Chairman voted for Councillor Jordan" and "the Chair's casting
# vote was exercised in favour of Councillor George Finch" (Isle of Wight, Warwickshire): one councillor, not "Councillors"
# ... or a nominee's surname before the list: "voted in favour of Ashmore Councillor Dave Ashmore, ..." (Portsmouth)
_NOMINEE = re.compile(r"\s*(?:(?:councill?or|cllr)\b\.?\s+(?=[A-Z])|(?!(?:the|this|that|these|those|motion|amendment|"
                      r"recommendations?|resolutions?|proposals?|report|budget|item|councill?ors|cllrs|members)\b)"
                      r"(?-i:[A-Z][\w'’-]+)\s+(?:(?:councill?or|cllr)\b|[A-Z]\w*\s+(?:councill?or|cllr)\b))", re.I)


def _for_a_person(flat: str, h, raw: str) -> bool:
    """Whether a "for" heading is for a person, not for the question: a vote between nominees, which is not a vote
    for and against (the research plan of 8 December 2026, K8). Such a vote is left out, and counted."""
    if h.lastgroup != "for":
        return False
    head = h.group(0)
    if re.search(r"\bfor\s+(?:councill?or|cllr)\b(?!s)", head, re.I):
        return True                                  # "FOR COUNCILLOR SHOOB:"
    if re.match(r"^\s*(?:councill?or|cllr)\.?\s+(?-i:(?:[A-Z][\w'’.-]*\s*){1,4})(?:\(\s*\d+\s*votes?\s*\))?\s*:", raw,
                re.I):
        return True     # "For Councillor Cliff Waterman: Councillors ...", not "for Councillor R. Roze responded as follows:"
    return bool(re.search(r"(?:\bvot\w*|\bfavour)\b[^:;]*?(?:\bfor|\bfavour\s+of)\s*$", head, re.I)) and \
        bool(_NOMINEE.match(flat[h.end():]))


# "for the" in lower case and words up to a colon, where it isn't "for the motion" (or amendment and the like): a
# side's heading only where it follows a word about voting or a stop ("voted for the proposal to refuse:"),
# not "members to be drawn for the Appeals Panel as undernoted:- Bursaries and Endowments Appeals Panel ..."
# (Renfrewshire), which is no vote
_FOR_THE = re.compile(rf"(?-i:for)\s+the\s+(?!{_OBJ}s?\b)", re.I)
_VOTE_WORD = re.compile(r"(?:\b(?:vot\w*|members?|councill?ors?|cllrs?|those|who|and)|[^\w\s,])\s*$|^\s*$", re.I)
# ... and "for:" alone, in lower case, after a word that is not about voting: "The growth bid for Council Plan and
# Change Programme £2.2m be used instead for: 2.1 Domestic Abuse Reserve - £50,000 2.2 ..." (Stratford-on-Avon, whose
# votes, set out "For the proposal 10 votes (namely, Councillors ...)", it hid; the research plan's K9). After a comma,
# a colon or the like it is still a heading ("... as follows, for: ...").
_BARE_FOR = re.compile(r"(?-i:for)\s*:")
# A count in words before it is a vote's too: "three for :– Councillors Klein, ..." (Hackney).
_NOT_VOTE_WORD = re.compile(r"\b(?!(?:vot\w*|members?|councill?ors?|cllrs?|those|who|and|were|was|are|is|none|nil|one|two|"
                            r"three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|\w+ty)\b)[a-z]{2,}\s+$")


def _aside_for(flat: str, h: re.Match) -> bool:
    """``h`` is "for the ...:" or "for:" in the middle of a sentence about something else, not a side's heading."""
    before = flat[max(0, h.start() - 25):h.start()]
    if _BARE_FOR.fullmatch(h.group(0).strip()):
        return bool(_NOT_VOTE_WORD.search(before))
    return bool(_FOR_THE.match(h.group(0))) and not _VOTE_WORD.search(before)


# Each nominee's supporters after their name and a dash: "Councillor Anderson – Councillors Ali, Allen, ... (26)
# Councillor Tostevin - Councillors Bartch, ... (18) ... Councillor Anderson was duly elected" (Darlington)
_NOMINEE_DASH = re.compile(r"\b(?:councill?or|cllr)\.?\s+(?-i:[A-Z][\w'’.-]*(?:\s+[A-Z][\w'’.-]*){0,3})\s*[-–—]\s*"
                           r"(?:councill?ors|cllrs)\b", re.I)


def _dash_elections(flat: str) -> int:
    """How many elections a named vote sets out as each nominee's name, a dash and their supporters (Darlington; the
    research plan's K9): one for each run of such lists, a run ending at the sentence saying who was elected. None
    unless the text announces a named vote and speaks of an election, and an election has two nominees or more."""
    if not (_ANNOUNCED.search(flat) and re.search(r"\belect", flat, re.I)):
        return 0
    runs: list[int] = []
    last = None
    for m in _NOMINEE_DASH.finditer(flat):
        if last is None or re.search(r"\belected\b", flat[last:m.start()], re.I):
            runs.append(0)
        runs[-1] += 1
        last = m.end()
    return sum(1 for n in runs if n >= 2)


# A roll call written one member to a line, each with their vote after a dash or a colon: "Cllr Apel – Abstain",
# "Cllr Bangert – For", "The Chair (Cllr Apel): For", "Cllr Burkhart – Absent", "Mr Wilding - Against" (Chichester)
_ROLL_NONE = (r"absent(?:\s+(?:for|from)\s+(?:the\s+)?(?:vote|meeting|room))?|apologies|not present|did not vote|not voting"
              r"|left the meeting")
_ROLL_LINE = re.compile(
    r"^\s*(?P<name>(?-i:[A-Z])[\w'’.-]*(?:\s+\(?[\w'’.-]+\)?){0,5}?)\s*(?:[–—-]|:)\s*"
    rf"(?P<word>for|in favour|against|abstain(?:ed|ing)?|abstentions?|{_ROLL_NONE})\s*\.?\s*$", re.I)
# Part of such a line, the rest of it on the next: "Mrs Apel –" above "Against", "Cllr Apel" above "– For", "Cllr"
# above "Ballantyne – For", "Cllr Donna" above "Johnson – For" (Chichester, minutes whose lines wrap in narrow columns)
_ROLL_PART = re.compile(r"^\s*(?:(?:cllr|councill?or|mr|mrs|ms|miss|dr|rev|the)\.?\s+|(?:cllr|councill?or)\.?$)*"
                        r"(?:(?-i:[A-Z])[\w'’.-]*\s*){0,3}(?:[–—-]\s*)?$", re.I)
_ROLL_TITLE_FIRST = re.compile(r"^\s*(?:cllr|councill?or|mr|mrs|ms|miss|dr|rev)\.?(?:\s+(?-i:[A-Z])[\w'’-]*)?\s*$", re.I)
# The roll call's own totals after it: "For = 22", "Against = 7"; "Total votes – 29 For, 4 Abstain, 3 Absent";
# "Totals = 21 For, 6 Abstain, 9 Absent."; "27 Members voted in favour, 1 Member abstained and 8 Members were absent.";
# "The vote was not carried 22 against, 12 for and 2 absent."; "Totals of 22 for, 9 against, 4 abstained and 1 no vote."
# Or as a sentence of the two sides' counts: "The vote was carried by 30 votes to 4 with two absent members.", "The
# vote was carried 20 votes to 15 with one absent member.", "The vote was carried unanimously by 35 votes with one
# absent member."
_ROLL_SIDE = r"(?P<{g}>in\s+favour|favour|for|against|abst\w*|absent|apologies)"
_ROLL_COUNT = re.compile(
    rf"\b{_ROLL_SIDE.format(g='side')}\s*[=:–—-]\s*(?P<n>\d+)\b"
    rf"|\b(?P<m>\d+)\s+(?:(?:members?|councill?ors?|votes?)\s+)?(?:(?:were|was|having|voted|voting)\s+)*(?:in\s+)?"
    rf"{_ROLL_SIDE.format(g='side2')}\b", re.I)
# The words a line of those totals is made of, besides its numbers
_ROLL_TOTAL_WORDS = {"total", "totals", "vote", "votes", "voting", "voted", "for", "in", "favour", "against", "abstain",
                     "abstained", "abstaining", "abstention", "abstentions", "abst", "absent", "apologies", "member",
                     "members", "councillor", "councillors", "were", "was", "and", "the", "with", "not", "carried",
                     "lost", "agreed", "defeated", "result", "results", "of", "no", "by", "to", "as", "follows",
                     "unanimous", "unanimously", "one", "two", "three", "four", "five"}
_ROLL_VOTES_TO = re.compile(r"\b(\d+)\s+votes?\s+to\s+(\d+)\b", re.I)
_ROLL_UNANIMOUS = re.compile(r"\bunanimous(?:ly)?\s+(?:by|with)\s+(\d+)\s+votes?\b", re.I)
ROLL_TOTALS = "the roll call’s names don’t add up to the totals printed after it"
ROLL_NO_TOTALS = "a roll call with no totals printed after it"


def _roll_side(word: str) -> str:
    w = " ".join(word.lower().split())
    return "for" if w in ("for", "in favour", "favour") else "against" if w == "against" \
        else "none" if re.fullmatch(_ROLL_NONE, w) else "abstain"


def _is_total_line(line: str) -> bool:
    words = re.findall(r"[^\W\d_]+|\d+", line)
    return bool(words) and all(w.isdigit() or w.lower() in _ROLL_TOTAL_WORDS for w in words)


def _roll_calls(text: str, members: list[Member], refused: list[str]) -> tuple[list[Vote], str]:
    """Named votes set out as a roll call, one member to a line with their vote after a dash or a colon, and the
    text with them taken out (so that ``_parse`` doesn't read each "– For" as a side's heading). Five such lines or
    more make a roll call, a page's furniture or up to three other lines between them allowed; a line wrapped in two
    is joined where the first is the start of a name (``_ROLL_PART``); every member is listed, those absent too. Its
    totals must be printed straight after it, in lines of nothing but counts and the words of totals, and each
    side's count there must be the number of members listed with that vote (absent members' too, where it is
    given); a side with votes and no count, or a member listed twice, leaves it out. A roll call left out is counted
    (``refused``)."""
    lines = text.split("\n")
    found: dict[int, tuple[int, re.Match]] = {}      # first line -> (last line, the entry)
    k = 0
    while k < len(lines):
        if k + 1 < len(lines) and lines[k].strip() and not _ROLL_LINE.match(lines[k]) and \
                _ROLL_PART.match(lines[k]) and (both := _ROLL_LINE.match(f"{lines[k].strip()} {lines[k + 1].strip()}")) \
                and (not _ROLL_LINE.match(lines[k + 1]) or _ROLL_TITLE_FIRST.match(lines[k])):
            found[k] = (k + 1, both)
            k += 2
        elif m := _ROLL_LINE.match(lines[k]):
            found[k] = (k, m)
            k += 1
        else:
            k += 1
    runs: list[list[int]] = []
    for i in sorted(found):
        if runs and i - found[runs[-1][-1]][0] <= 4 and not any(
                _ROLL_COUNT.search(lines[k]) and not _FURNITURE.fullmatch(lines[k])
                for k in range(found[runs[-1][-1]][0] + 1, i)):
            runs[-1].append(i)
        else:
            runs.append([i])
    out: list[Vote] = []
    block = 0
    matcher = Matcher(members)
    for run in runs:
        entries = []
        for i in run:
            m = found[i][1]
            name = re.sub(r"^(?:councill?or|cllr)\.?\s+", "", m.group("name").replace("’", "'").strip(), flags=re.I)
            entries.append((name, _roll_side(m.group("word"))))
        voted = [(n, side) for n, side in entries if side != "none"]
        if len(entries) < 5 or len(voted) < 2 or not all(looks_like_name(n) for n, _ in entries):
            continue
        end = found[run[-1]][0] + 1                   # the line after the roll call
        # the totals: the lines straight after it made of nothing but counts and the words of totals ("Totals:",
        # "For =", "30", "Against =", "0", ...; "The vote was not carried 22", "against, 12 for and 2 absent.")
        after = []
        for line in lines[end:end + 12]:
            if not _is_total_line(line):
                break
            after.append(line)
        window = "\n".join(after)
        printed: dict[str, int] = {}
        for c in _ROLL_COUNT.finditer(window):
            side = _roll_side(c.group("side") or c.group("side2"))
            printed[side] = printed.get(side, 0) + int(c.group("n") or c.group("m"))
        if u := _ROLL_UNANIMOUS.search(window):
            printed.setdefault("for", int(u.group(1)))
            printed.setdefault("against", 0)
        pairs = [(int(a), int(b)) for a, b in _ROLL_VOTES_TO.findall(window)]
        counts = {side: sum(1 for _, s in entries if s == side) for side in ("for", "against", "abstain", "none")}
        printed_any = bool(printed or pairs)
        cut = end + (len(after) if printed_any else 0)
        lines[run[0]:cut] = [""] * (cut - run[0])
        if not printed_any:
            refused.append(ROLL_NO_TOTALS)
            block += 1
            continue
        # "carried by 30 votes to 4": the two sides' counts, in an order that follows the outcome, so only the pair
        if len({n.lower() for n, _ in entries}) < len(entries) or "for" not in printed and not pairs or any(
                printed.get(side) != n for side, n in counts.items() if n and side not in ("none", "for", "against")
                or n and side in ("for", "against") and not pairs) or any(
                counts[side] != n for side, n in printed.items()) or any(
                sorted(p) != sorted((counts["for"], counts["against"])) for p in pairs):
            log.debug("roll call: printed %s, listed %s", printed, counts)
            refused.append(ROLL_TOTALS)
            block += 1
            continue
        excerpt = "Name | Vote … (" + str(len(voted)) + " members)"
        # the sentence announcing it ("The recorded vote on the Amendment Motion was as follows:")
        before = re.split(r"(?<=[\w)])[.;]\s", flatten("\n".join(lines[max(0, run[0] - 3):run[0]])))[-1]
        # what was decided: said with the totals ("The vote was not carried 22 against, ..."), in the sentence after
        # them ("In a vote the Amendment Motion was carried."), or in the one announcing the vote ("In a recorded
        # vote the following resolution was agreed:")
        outcome = _outcome(window) or _outcome(re.split(r"(?<=\w)\.\s", flatten("\n".join(lines[cut:cut + 3])))[0][:200]) \
            or _outcome(before)
        for name, side in voted:
            out.append(Vote(block, side, name, matcher.match(name), outcome, _question(before), excerpt))
        block += 1
    return out, "\n".join(lines)


# A table of members and their votes whose two columns a PDF's text gives one after the other: "Name", a line for
# each member ("Cllr Adshead"), then "Vote" and a line for each member's vote ("For"), with the table's totals
# ("For:", "Against:", "Abstentions:" and "17", "5", "0") beside them (Rossendale)
_COLUMN_HEAD = {"names": re.compile(r"^\s*(?:names?|councill?ors?|members?)\s*:?\s*$", re.I),
                "words": re.compile(r"^\s*(?:votes?|voted|voting)\s*:?\s*$", re.I)}
_COLUMN_NAME = re.compile(r"^\s*(?:councill?or|cllr)\.?\s+(?-i:[A-Z])[\w'’.-]*(?:\s+[\w'’.-]+){0,3}\s*$", re.I)
_COLUMN_WORD = re.compile(r"^\s*(?:for|against|abstain(?:ed)?|abstention)\s*$", re.I)
_COLUMN_LABEL = re.compile(r"^\s*(?:(?P<side>for|against|abstentions?|abstain(?:ed)?)\s*:|total\s+(?P<total>for|against|"
                           r"abstentions?|abstain(?:ed)?)\s*:?)\s*$", re.I)
_COLUMN_NUMBER = re.compile(r"^\s*(\d{1,3})\s*$")
COLUMNS_APART = "a table’s column of names and column of votes don’t pair up, or don’t add up to its totals"


def _column_tables(text: str, members: list[Member], refused: list[str]) -> tuple[list[Vote], str]:
    """Named votes from a table whose column of names and column of votes the text gives one after the other
    (``_COLUMN_HEAD``), and the text with them taken out. From the table's heading ("Name", "Vote") on, only its own
    lines may follow: a councillor's name alone, a side alone, a label of the totals ("For:", "Total Against") or a
    count alone. The names and the votes come in runs, a run of names and a run of votes of the same length for each
    page the table spans, in either order ("Name", 13 names, "Vote", 13 votes, 12 names, 12 votes: Rossendale), and
    pair up line by line. The table's totals must be given, a label for each count in the same order, and each count
    must be the number of votes on its side. Anything else (runs of different lengths, as where a cell is empty or a
    name is over two lines, or no totals) leaves the vote out, counted in ``refused``."""
    lines = text.split("\n")
    out: list[Vote] = []
    block = 0
    matcher = Matcher(members)
    i = 0
    while i < len(lines):
        if not any(rx.match(lines[i]) for rx in _COLUMN_HEAD.values()):
            i += 1
            continue
        heads: set[str] = set()
        runs: list[tuple[str, list[str]]] = []       # ("names" or "words", the lines), in order
        labels: list[str] = []
        numbers: list[int] = []
        j = i
        last = ""                                     # the kind of the line before, blank lines aside
        while j < len(lines):
            line = lines[j]
            kind = next((k for k, rx in _COLUMN_HEAD.items() if rx.match(line)), None)
            if kind:
                if kind in heads:
                    break
                heads.add(kind)
                last = "head"
            elif not line.strip():
                pass
            elif _COLUMN_NAME.match(line) or _COLUMN_WORD.match(line):
                kind = "names" if _COLUMN_NAME.match(line) else "words"
                if last != kind:
                    runs.append((kind, []))
                runs[-1][1].append(line.strip())
                last = kind
            elif m := _COLUMN_LABEL.match(line):
                labels.append(_roll_side(m.group("side") or m.group("total")))
                last = "label"
            elif m := _COLUMN_NUMBER.match(line):
                numbers.append(int(m.group(1)))
                last = "number"
            else:
                break
            j += 1
        names = [n for kind, run in runs if kind == "names" for n in run]
        if heads != {"names", "words"} or len(names) < 5:
            i += 1
            continue
        lines[i:j] = [""] * (j - i)
        pairs = [(runs[k], runs[k + 1]) for k in range(0, len(runs) - 1, 2)]
        # each page's columns a run of three lines or more, but the last page's: a name and its vote one after the
        # other, row by row (Rossendale, 2019), come in an order that the text's tiny offsets decide, so which vote is
        # whose can't be told
        paired = len(runs) % 2 == 0 and all({a[0], b[0]} == {"names", "words"} and len(a[1]) == len(b[1])
                                            and (len(a[1]) >= 3 or n == len(pairs) - 1) for n, (a, b) in enumerate(pairs))
        rows = [(n, _roll_side(w)) for a, b in pairs if paired
                for n, w in zip(*(a[1], b[1]) if a[0] == "names" else (b[1], a[1]), strict=True)]
        counts = {side: sum(1 for _, s in rows if s == side) for side in ("for", "against", "abstain")}
        printed = dict(zip(labels, numbers, strict=False))
        written = [re.sub(r"^(?:councill?or|cllr)\.?\s+", "", n.replace("’", "'"), flags=re.I) for n, _ in rows]
        if not paired or len(labels) != len(numbers) or len(set(labels)) != len(labels) or \
                not {"for", "against"} <= set(labels) or any(counts[side] != n for side, n in printed.items()) or \
                any(n and side not in printed for side, n in counts.items()) or \
                len({n.lower() for n in written}) < len(written):
            log.debug("columns: runs %s, totals %s %s", [(k, len(r)) for k, r in runs], labels, numbers)
            refused.append(COLUMNS_APART)
            block += 1
            i = j
            continue
        excerpt = "Name | Vote … (" + str(len(written)) + " members)"
        before = re.split(r"(?<=[\w)])[.;]\s", flatten("\n".join(lines[max(0, i - 4):i])))[-1]
        outcome = _outcome(re.split(r"(?<=\w)\.\s", flatten("\n".join(lines[j:j + 3])))[0][:200]) or _outcome(before)
        for name, (_, side) in zip(written, rows, strict=True):
            out.append(Vote(block, side, name, matcher.match(name), outcome, _question(before), excerpt))
        block += 1
        i = j
    return out, "\n".join(lines)


def parse(text: str, members: list[Member], strict: bool = False, refused: list[str] | None = None) -> list[Vote]:
    """Every named vote in one agenda item's minutes (``_parse``), and an election set out as nominees and their
    supporters after a dash, which has no heading to find it by, left out and counted (Darlington). A roll call
    written one member to a line comes first (``_roll_calls``); the votes after it are numbered after it."""
    refused = refused if refused is not None else []
    left_out: list[str] = []
    rolls, text = _roll_calls(text, members, left_out)
    first = len(left_out) + len({v.block for v in rolls})     # a roll call left out keeps its number too
    columns, text = _column_tables(text, members, left_out)
    rolls += [Vote(v.block + first, v.side, v.name, v.member_id, v.outcome, v.question, v.excerpt) for v in columns]
    refused += left_out
    first = len(left_out) + len({v.block for v in rolls})
    before = refused.count(ELECTION)
    out = _parse(text, members, strict, refused)
    if refused.count(ELECTION) == before:
        refused += [ELECTION] * _dash_elections(flatten(without_page_marks(text)))
    return rolls + [Vote(v.block + first, v.side, v.name, v.member_id, v.outcome, v.question, v.excerpt) for v in out]


# A roll call printed as a table, each side's heading and count above its column of names, comes out of the PDF with
# the headings first and the columns after them, or the columns first ("For (16): Against (3): Councillors Akhtar,
# ... Yorkston Councillors Bruce, Collins, McGuire": East Lothian). ``_table_roll_calls`` puts each column back under
# its heading, only where every column's names are exactly as many as its heading's count.
_RC_SIDE = r"(?:For|FOR|In favour|IN FAVOUR|Against|AGAINST|Abstentions?|ABSTENTIONS?)"
_RC_BLOCK = re.compile(rf"(?<![\w-]){_RC_SIDE}(?:\s*(?::-?|[-–—])?\s*(?:\(\s*\d{{1,3}}\s*\)|\d{{1,3}}(?![\d/.:]))?\s*:?)"
                       rf"(?:\s*{_RC_SIDE}(?:\s*(?::-?|[-–—])?\s*(?:\(\s*\d{{1,3}}\s*\)|\d{{1,3}}(?![\d/.:]))?\s*:?))+"
                       r"(?:\s*\(?\s*\d{1,3}\s*\)?(?![\d/.:]))*")
_RC_NAME = r"(?:(?:Depute\s+|Deputy\s+)?Provost\s+)?[A-Z][\w'’-]*[a-z][\w'’-]*"
_RC_LIST = re.compile(rf"\s*\(?\s*(?:Councill?ors?|Cllrs?\.?)\s+({_RC_NAME}(?:\s*(?:,\s*and\s+|,\s*|\s+and\s+){_RC_NAME})*)\s*\)?")


def _rc_side(word: str) -> str:
    w = word.lower()
    return "for" if w in ("for", "in favour") else "against" if w == "against" else "abstain"


def _rc_heads(block: str) -> list[tuple[str, int]] | None:
    """The sides of a block of headings and their counts, in order: "For: Against: Abstentions: 4 10 7" and
    "For (16): Against (3):" alike. None unless each side has one count and no side comes twice."""
    sides = [_rc_side(m.group(0)) for m in re.finditer(_RC_SIDE, block)]
    counts = [int(n) for n in re.findall(r"\d{1,3}", block)]
    if len(sides) < 2 or len(set(sides)) != len(sides) or len(counts) != len(sides) or "for" not in sides:
        return None
    return list(zip(sides, counts, strict=True))


def _rc_lists(flat: str, start: int, k: int) -> tuple[list[tuple[int, int, int]], int] | None:
    """``k`` lists of names one after another from ``start``, with nothing but space between them, as (start, end,
    how many names) each, and where the last ends."""
    out, at = [], start
    for _ in range(k):
        m = _RC_LIST.match(flat, at)
        if not m or flat[at:m.start()].strip():
            return None
        names = len(re.findall(_RC_NAME, re.sub(r"\b(?:Depute|Deputy)\s+Provost\s+|\bProvost\s+", "", m.group(1))))
        out.append((m.start(), m.end(), names))
        at = m.end()
    return out, at


def _table_roll_calls(flat: str) -> str:
    places = []
    for b in _RC_BLOCK.finditer(flat):
        heads = _rc_heads(b.group(0))
        if heads is None:
            continue
        need = [n for _, n in heads if n]
        found = None
        after = _rc_lists(flat, b.end(), len(need))
        if after and [n for _, _, n in after[0]] == need:
            found = (b.start(), after[1], after[0])
        else:
            starts = [m.start() for m in re.finditer(r"\(?\s*(?:Councill?ors?|Cllrs?\.?)\s", flat[max(0, b.start() - 3000):b.start()])]
            for s0 in reversed(starts):
                s0 += max(0, b.start() - 3000)
                before = _rc_lists(flat, s0, len(need))
                if before and not flat[before[1]:b.start()].strip() and [n for _, _, n in before[0]] == need:
                    found = (s0, b.end(), before[0])
                    break
        if found:
            places.append((found, heads))
    spans = [(f[0], f[1]) for f, _ in places]
    out, last = [], 0
    for (start, end, lists), heads in places:
        if any(a < end and start < b for a, b in spans if (a, b) != (start, end)):
            continue                     # columns two blocks could each claim: neither is read this way
        columns = iter(lists)
        words = {"for": "For", "against": "Against", "abstain": "Abstentions"}
        parts = []
        for side, n in heads:
            if n:
                c = next(columns)
                parts.append(f"{words[side]} ({n}): {flat[c[0]:c[1]].strip().strip('()').strip()}.")
            else:
                parts.append(f"{words[side]} ({n}): None.")
        out.append(flat[last:start] + " " + " ".join(parts) + " ")
        last = end
    return "".join(out) + flat[last:]


def _parse(text: str, members: list[Member], strict: bool = False, refused: list[str] | None = None) -> list[Vote]:
    """Every named vote in one agenda item's minutes. ``strict`` is for minutes read by OCR from a scanned document
    (decision 40): a vote is left out unless every count the minutes print equals the names read, every word in its
    lists was read as part of a name, and nothing unread lies between its sides.

    A vote found and left out, because the names read don't add up to a count the minutes print or the text couldn't
    be read with confidence, is never read another way: ``refused``, where given, gets a reason for each, for the
    status page to count (the research plan of 8 December 2026, K2)."""
    refused = refused if refused is not None else []
    text = without_page_marks(text)
    flat = flatten(text if strict else member_lines(text, members))
    # "ForAmendment 2:", a lost space (Edinburgh): read as a heading, not as part of the list before it
    flat = re.sub(r"\b(For|Against)(?=(?:Amendment|Motion)\b)", r"\1 ", flat)
    flat = _table_roll_calls(flat)
    # "Councillors J Quinn and J Cook spoke in favour of the Amendment. Councillors P Molloy ... spoke against"
    # (Durham): who spoke, moved or seconded is no side of a vote
    heads = [_forward(flat, h) for h in HEADING.finditer(flat)
             if not _SPOKE.search(flat[max(0, h.start() - 25):h.start()])
             and not _INTENT.search(flat[max(0, h.start() - 25):h.start()])
             and not re.search(r"\b(?:first|second|third|last|next)\s+time\b", h.group(0), re.I)
             and not _aside_for(flat, h)]
    if not heads:
        return _parse_alternative(flat, Matcher(members), strict)
    # A side given after its names ("Councillor Gunner voted against") takes the names before it, and the list
    # before it ends where they start; one with no names before it says nothing about who voted.
    matcher = Matcher(members)
    trailing = [_Head(m.start(), m.end(), m.group(0), m.lastgroup or "") for m in _TRAILING_HEAD.finditer(flat)
                if not _INTENT.search(flat[max(0, m.start() - 25):m.start()])
                # "One nomination was for Councillor George Fielding and the other was for Councillor George Madgwick"
                and not (re.match(r"(?:was|were)\s", m.group(0), re.I) and _NOMINEE.match(flat[m.end():]))]
    accepted: list[_Head] = []
    trailing = [t for t in trailing if not _heads_names_after(flat, t)]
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
    elections: set[int] = set()              # sides for a nominee: a vote between people, not for and against
    dashed = False                           # sides given after their names, after a dash: not read (_DASH_SIDE)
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
        if _DASH_SIDE.search(flat[max(0, h.start() - 6):h.end()]) and len(_DASH_SIDE.findall(flat)) >= 2:
            # "(a) Councillors Hugh Evans, ... and Mark Young – IN FAVOUR Councillor Richard Mainon – AGAINST ..."
            # (Denbighshire): each side is given after its names, so the names after it are the next side's
            dashed = True
            sides.append((h, side, None, names_end, None))
            continue
        if _for_a_person(flat, h, raw):
            # a vote between nominees (an election), which has no for and against: the whole vote is left out
            elections.add(id(h))
            sides.append((h, side, None, names_end, None))
            continue
        if re.match(r"^\s*councill?or\s+[\w' .-]{1,40}?\s*(?:\(\s*\d+\s*votes?\s*\))?\s*:", raw, re.I):
            sides.append((h, side, None, names_end, None))   # "Councillor X: ...", a list that can't be read as a side's
            continue
        if not re.search(r"(?:[:\-–—)\d]|\)\.)\s*$", h.group(0)) \
                and not re.search(rf"vot|favour|those|members|{_OBJ}", h.group(0), re.I) \
                and not re.search(r"\d\s+being\s*$", h.group(0)) \
                and not re.fullmatch(r"(?-i:Abstentions?|Abstenions?|Absentions?|Against|ABSTENTIONS?|ABSENTIONS?"
                                     r"|AGAINST)\s+", h.group(0)) \
                and not (re.fullmatch(r"(?-i:For|FOR|Against|AGAINST|Abstain|ABSTAIN|Abstained|ABSTAINED|Abstentions?"
                                      r"|ABSTENTIONS?|Absentions?|ABSENTIONS?)\s+", h.group(0))
                         and re.match(r"(?:councillors|cllrs|alderm[ae]n)\b" if h.group(0)[:1] in "Ff" else
                                      r"(?:councill?ors?|cllrs?|alderm[ae]n)\b", flat[h.end():], re.I)) \
                and not re.match(r"\s*(?:none|nil)\b", flat[h.end():], re.I):
            # "For Councillor Gordon": a heading needs a colon unless it says "voting" or names the question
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
            elif re.search(r"[-–—]\s*$", h.group(0)) and sides and sides[-1][2] and sides[-1][1] != side \
                    and not strict:
                # "... Wright and Zafar Voting against - Abstaining from the vote Councillors: ..." (Manchester): a
                # dash for a side's names, after a side whose names were read, is none
                sides.append((h, side, [], names_end, 0))
            else:
                sides.append((h, side, None, names_end, None))   # "FOR: AGAINST: ABSTAIN:" across columns
            continue
        if stated and not names and not re.search(r"[^\W\d_]", raw):
            tallies.append((side, stated))               # "Resolved: (Against: 27, For: 17) That the amendment be
            tallied.append((h.start(), side, stated))    # lost." (South Ribble): a count, not a list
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
            stated = int(tail.group(1) or tail.group(2) or tail.group(3) or tail.group(4))
        elif stated is None and re.search(r"\btotal\s*[:=-]?\s*$", raw, re.I) and \
                (after := re.match(r"\s*(\d+)\b", flat[names_end:])):
            stated = int(after.group(1))                 # "L Williams – total 20.": the list stopped at "20."
        sides.append((h, side, names, names_end, stated))
    # Scotland's divisions are between a motion and an amendment ("For the motion: ... For the amendment: ..."):
    # the amendment's supporters are the vote's second side, and the question says so (MOTION_OR_AMENDMENT)
    # A division with more than two options (a motion and amendments 1, 2 and 3) can't be shown as two sides: it's
    # left out (found in Edinburgh's minutes, where all the options' supporters were otherwise read as "for").
    scottish: set[int] = set()
    divisions: set[int] = set()              # the first side of each division's options: it starts a vote
    many_options = False
    i = 0
    option = re.compile(r"\b(?:motion|amendment)\b", re.I)
    while i < len(sides):
        h, side = sides[i][0], sides[i][1]
        if side == "for" and option.search(h.group(0)):
            # the options of one division, in either order ("voted for the amendment: ... voted for the motion: ...":
            # Renfrewshire); a second "For the motion" starts the next division (Edinburgh lists them twice)
            motions = 0 if _is_amendment(h.group(0)) else 1
            j = i + 1
            while j < len(sides) and sides[j][1] == "for" and option.search(sides[j][0].group(0)):
                if not _is_amendment(sides[j][0].group(0)):
                    if motions:
                        break
                    motions += 1
                j += 1
            if j - i >= 2:
                divisions.add(id(h))
            if j - i == 2 and motions == 1:
                k = i if _is_amendment(h.group(0)) else i + 1      # the amendment's supporters: the second side
                sides[k] = (sides[k][0], "against", *sides[k][2:])
                scottish.add(id(sides[k][0]))
            elif j - i >= 2:     # more than two options, or two amendments with no motion
                log.debug("a division with %d options: left out", j - i)
                many_options = True
                refused.append(f"a division between {j - i} options")
                for k in range(i, j):
                    sides[k] = (sides[k][0], sides[k][1], None, *sides[k][3:])
            elif re.match(rf"\s*{_OPTION_VOTES}", h.group(0), re.I):
                # "Motion – 10 votes being:- ..." with the other option's list not read ("Amendment being 22 votes
                # being:-", "Amendment :- 13 votes being:-": Dumfries and Galloway): a vote with a side missing
                log.debug("one option of a division read: left out")
                many_options = True
                refused.append(DIVISION_ONE_OPTION)
                sides[i] = (h, side, None, *sides[i][3:])
            i = max(j, i + 1)
        else:
            i += 1
    blocks: list[list[tuple]] = []
    for entry in sides:
        # a side named again starts a new vote, and so does one far from the last list (another vote's lists)
        # (for a side given after its names, from where its names start: Fareham's "... voting in favour" is not
        # the side of a heading's vote 10,000 characters before)
        # A division's options start a vote of their own: "Counter Amendment – 16 votes being:- ..." read as the
        # side against, after the abstentions of a division left out, is the next vote's (Dumfries and Galloway)
        names_at = begins.get(id(entry[0]))
        if not blocks or entry[1] in {e[1] for e in blocks[-1]} or id(entry[0]) in divisions or \
                (names_at if names_at is not None else entry[0].start()) - blocks[-1][-1][3] > 200 \
                and (names_at is not None or not _is_trailing(entry[0])):
            blocks.append([])
        blocks[-1].append(entry)

    # A real named vote gives at least two sides, or is announced just before ("a recorded vote was taken").
    # counted once for each election, not for each nominee ("FOR COUNCILLOR W.J. HANCOX: ... FOR COUNCILLOR A.
    # SARGEANT: ...", Nuneaton): a nominee's list straight after another's is the same election
    last_election = None
    for entries in blocks:
        if any(id(e[0]) in elections for e in entries):
            if last_election is None or entries[0][0].start() - last_election > 250:
                refused.append(ELECTION)
            last_election = entries[-1][3]
    if dashed:
        refused.append("each side given after its names, after a dash, which is not read")
    blocks = [entries for entries in blocks if all(e[2] is not None for e in entries)]
    # A side whose printed count differs from the names read was misread (a name lost or taken from another list):
    # leave the vote out rather than risk a member on the wrong side (docs/PILOT.md).
    misread = False                              # a vote found but left out: don't read the text another way
    for entries in blocks:
        if "for" not in {e[1] for e in entries}:
            log.debug("no for side: %s", [(e[1], e[2]) for e in entries])
            misread = True
            if any(e[2] for e in entries):
                refused.append("names read for no side but " + " and ".join(sorted({e[1] for e in entries})))
    blocks = [entries for entries in blocks if "for" in {e[1] for e in entries}]
    for entries in blocks:
        wrong = [e for e in entries if e[4] is not None and e[4] != len(e[2])]
        for e in wrong:
            log.debug("count %s for %s, %s names read: %s", e[4], e[1], len(e[2]), e[2])
            misread = True
        if wrong:
            refused.append("; ".join(f"{e[1]}: {e[4]} printed, {len(e[2])} names read" for e in wrong))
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
            refused.append(f"“{tally.group(0)}”, and names read {counts}")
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
                refused.append("read from a scan: " + (f"counts {wrong}" if wrong else "words not read between sides"))
                continue
            kept.append(entries)
        blocks = kept
    if not blocks:
        # "for the next 3-5 years:" was the only heading. Where names were found under a heading, the text is never
        # read another way: the other reader would take the headings' words for sides given after names ("... Wright
        # and Zafar Voting against": Manchester)
        named = any(e[2] for e in sides) or bool(elections) or dashed
        if named and not misread and not many_options and not unclear and not elections and not dashed:
            refused.append("names found under headings, and no vote could be read from them")
        return [] if misread or many_options or unclear or named else _parse_alternative(flat, matcher, strict)
    out: list[Vote] = []
    for b, entries in enumerate(blocks):
        start = begins.get(id(entries[0][0]), entries[0][0].start())   # where the names start, for a side given after them
        names_end = entries[-1][3]
        prev_end = blocks[b - 1][-1][3] if b else 0
        next_start = blocks[b + 1][0][0].start() if b + 1 < len(blocks) else len(flat)
        excerpt = clip(flat, max(prev_end, start - 200), min(next_start, names_end + 150), 1500)
        question = MOTION_OR_AMENDMENT if any(id(e[0]) in scottish for e in entries) else \
            next((q for q in (_question(e[0].group(0)) for e in entries) if q), "")
        seen: dict[tuple[str, str], str] = {}
        listed = [(side, names) for _, side, names, *_ in entries]
        listed += [(side, [name]) for side, name in _stragglers(flat, names_end, next_start)]
        sizes = {side: sum(len(names) for s, names in listed if s == side) for side in ("for", "against")}
        outcome = _outcome_near(flat, start, names_end, prev_end, next_start, question,
                                tied=sizes["for"] == sizes["against"] > 0, sizes=(sizes["for"], sizes["against"]))
        found: list[Vote] = []
        twice: list[str] = []
        matched = _one_name_each(matcher, [name for _, names in listed for name in names])
        for side, names in listed:
            for name in names:
                member_id = matched[name]
                if (side, member_id) in seen:
                    if _ROLE.fullmatch(name.strip()) or only_role(name):
                        continue             # "The Mayor" beside the mayor's own name: counted once
                    # one member read twice on one side ("Scott" for Bailie Scott and for Councillor Scott, matched to
                    # the one Scott in the attendance; "C Cooke, (Elected Mayor)"): someone else's vote may be put on
                    # them, so the vote is left out (the research plan of 8 December 2026, K2)
                    twice.append(f"{seen[(side, member_id)]} and {name}")
                elif member_id:              # (a member on both sides is left for extract.py to drop)
                    seen[(side, member_id)] = name
                found.append(Vote(b, side, name, member_id, outcome, question, excerpt))
        if twice:
            log.debug("one member twice on one side: %s", twice)
            refused.append("one member twice on one side: " + "; ".join(twice))
            continue
        out.extend(found)
    return out


def _one_name_each(matcher: Matcher, names: list[str]) -> dict[str, str]:
    """Each name in one vote, matched; where two different names were matched to the same member, the member goes to
    the name that fits them best, and the others are matched again without them: "T Rowley" is Tony Rowley, so
    "Mrs A M Rowley" in the same vote is Margaret Rowley, not Tony (Anthony); "Sophia Choudhary" is Sophia, so "the
    Mayor (M.S. Choudhary)" is nobody listed. Where none fits best ("Scott" for Bailie Scott and for Councillor
    Scott), or the same name is written twice, the names are left as matched, for the checks after."""
    matched = {name: matcher.match(name) for name in names}
    claims: dict[str, list[str]] = {}
    for name, member_id in matched.items():
        if member_id and not _ROLE.fullmatch(name.strip()) and not only_role(name):
            claims.setdefault(member_id, []).append(name)
    for member_id, claimants in claims.items():
        if len(claimants) < 2:
            continue
        scores = {name: matcher.how_well(name, member_id) for name in claimants}
        top = max(scores.values())
        if sum(1 for v in scores.values() if v == top) != 1:
            continue
        others = matcher.without(member_id)
        for name in claimants:
            if scores[name] < top:
                matched[name] = others.match(name)
    # A name that fits more than one member is the one of them who isn't another name in the same vote: Blackpool
    # writes "Mrs Callow" for Maxine Callow and "Callow" for Peter Callow, and "D Scott, Mrs Scott, R Scott"
    while True:
        taken = {m for n, m in matched.items() if m and not _ROLE.fullmatch(n.strip()) and not only_role(n)}
        found = {n: matcher.without(*taken).match(n) for n, m in matched.items()
                 if not m and not _ROLE.fullmatch(n.strip()) and not only_role(n)}
        found = {n: m for n, m in found.items() if m and list(found.values()).count(m) == 1}
        if not found:
            return matched
        matched |= found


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


_COUNCILLOR_LINE = re.compile(r"^\s*councillor\b", re.I | re.M)
# A line of a cell that can't end a member's name, so the name goes on on the next line, as the minutes' own HTML
# wraps it (the research plan's K10): initials alone, after a title or not ("B C" above "Carr", "D D" above
# "Pringle": Broxtowe; "AS" above "Khan": Coventry; "Cllr D" above "Taylor": York), a particle ("M de" or "De" above
# "Whalley": King's Lynn), the first word of a role ("Lord" above "Mayor (Cllr Orrell)": York, Coventry) and a hyphen
# at the end ("Roberts-" above "Thomson")
_GOES_ON = re.compile(
    r"(?:(?:cllr|councillor|mr|mrs|ms|miss|dr)\.?\s+)?(?-i:(?:[A-Z]\.?\s*){1,4}|[A-Z]{2,3})"
    r"|(?:.*\s)?(?:de|da|van|von|der|le|la|du|di|del)"
    r"|(?:the\s+)?(?:(?:lord|lady|deputy|vice|civic|worshipful)\s*)+"
    r"|.*[A-Za-z]-", re.I)
_ONE_COUNCILLOR = re.compile(r"^\s*(?:councillor|cllr)\b\.?\s+\S", re.I)


def _goes_on(line: str, after: str) -> bool:
    """Whether a member's name on one line of a cell goes on on the next (``_GOES_ON``); not before a line that begins
    in lower case, nor after letters after a name ("MBE"). A bracket left open goes on, and a bracket on the next line
    is the name's: "Cllr Looker (Lord" above "Mayor)", "Lord\\nMayor" above "(Cllr\\nCullwick)" (York)."""
    if line.count("(") > line.count(")") or after.startswith("("):
        return True
    if re.fullmatch(r"[A-Z]{2,3}", line) and not re.search(r"[a-z]", after):
        return False            # "COX" above "DAY": two surnames in capitals, not initials and a surname
    return bool(_GOES_ON.fullmatch(line) and re.match(r"[A-Z]", after)
                and not re.fullmatch(rf"(?:{_LETTERS})", line))


_ONE_WORD = re.compile(r"[A-Z][\w'’-]+")


def _first_names_above(lines: list[str], names: set[str]) -> bool:
    """Whether a cell's lines are each a member's first name above their surname, the page's own wrapping having
    broken every name in two ("Cheryl" above "Briggs", "Patrick" above "O'Leary": Vale of White Horse; the research
    plan's K11): every line a single word, in pairs, each pair a member's name as ``names`` (the members the vote may
    be matched to, without titles, in lower case) give it, or a word that is no member's surname above one that is.
    Two surnames one above the other ("COX" above "DAY") are not; with no ``names``, no cell is."""
    if not names or len(lines) < 2 or len(lines) % 2 or not all(_ONE_WORD.fullmatch(line) for line in lines):
        return False
    surnames = {n.split()[-1] for n in names}
    low = [line.lower().replace("’", "'") for line in lines]
    return all(not written.isupper() and (f"{first} {last}" in names or (first not in surnames and last in surnames))
               for written, first, last in zip(lines[::2], low[::2], low[1::2], strict=True))


def _column_cell(raw: str, names: set[str] | None = None) -> str:
    """A cell of a table with a column per side, its lines made into one list of names.

    A line of its own is a name of its own ("The Worshipful the Mayor\\nThe Deputy Mayor\\nCllrs: D Ashenden, H
    Ashenden, ..."), unless the line before ends the list's own way (a comma, "and"), or:

    * the line before can't end a name (``_goes_on``): initials alone, after a title or not ("D\\nBagshaw", "B C\\n
      Carr": Broxtowe; "Cllr D\\nTaylor": York), a particle ("M de\\nWhalley"), a role's first word ("Lord\\nMayor
      (Cllr Orrell)"), an open bracket or a hyphen, which with the next line are one name;
    * the cell gives "Councillor" before every name, a name sometimes broken over two lines ("Councillor Ramsey\\n
      Nagaty", "The Deputy\\nMayor,\\nCouncillor Dennis\\nBooth": Guildford): there each "Councillor" begins a name,
      and the lines are joined as they stand (split_names then splits at each "Councillor"); but a role on a line of
      its own, with no "Councillor" on the line after it, is a member of its own ("The Mayor"), and is given its own
      "Councillor" for split_names to split at. Not where a line has separators of its own ("Councillor Smith, Jones
      and Brown"), but for a role's comma before "Councillor": those lines are read as before;
    * the cell begins "Cllr" or "Councillor", says it nowhere else, and has no separators and no line beginning
      "The": it is one member, however many lines it takes ("Cllr Kallum\\nTaylor", "Cllr Looker\\n(Lord\\nMayor)":
      York);
    * each line is a single word, a member's first name above their surname (``_first_names_above``, from ``names``,
      the members the vote may be matched to): "Patrick\\nO'Leary" (Vale of White Horse)."""
    text = raw.strip()
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    if _first_names_above(lines, names or set()):
        return _cell(", ".join(f"{first} {last}" for first, last in zip(lines[::2], lines[1::2], strict=True)))
    if len(_COUNCILLOR_LINE.findall(text)) >= 2 and not any(
            re.search(r"[,;&]|\band\b", _ROLE_BEFORE_COUNCILLOR.sub("", line).rstrip(" ,")) for line in lines):
        return _cell(" ".join(f"Councillor {line.strip(' ,')}" if only_role(line.strip(" ,")) and not (
            i + 1 < len(lines) and _COUNCILLOR_LINE.match(lines[i + 1])) else line for i, line in enumerate(lines)))
    if _ONE_COUNCILLOR.match(text) and len(re.findall(r"\b(?:councill?ors?|cllrs?)\b", text, re.I)) == 1 and not any(
            re.search(r"[,;&:]|\band\b", line) for line in lines) and not any(
            re.match(r"the\b", line, re.I) for line in lines[1:]):
        return _cell(" ".join(lines))
    joined: list[str] = []
    for line in lines:
        if joined and _goes_on(joined[-1], line):
            joined[-1] += line if joined[-1].endswith("-") else f" {line}"
        else:
            joined.append(line)
    return _cell(re.sub(r"(?<![,;&])(?<!\band)\s*\n\s*(?=\S)", ", ", "\n".join(joined)))


def _same_member_once(found: list[tuple[str, str]], sums: dict[str, int]) -> list[tuple[str, str]]:
    """A member listed twice in one column, once with their office beside their name ("Cllr Cullwick" and "Cllr
    Cullwick (Lord Mayor)": York), counted once, where the table's own totals count them once; else as it was (and a
    name twice is then refused)."""
    out = list(found)
    for side, n in sums.items():
        names = [name for name, s in found if s == side]
        extra = [name for name in names if (bare := re.sub(r"\s*\([^()]*\)$", "", name)) != name and bare in names]
        if extra and len(names) - len(extra) == n:
            out = [(name, s) for name, s in out if not (s == side and name in extra)]
    return out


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
    # a heading over two columns is in both ("For | For": ``minutes.tables``), one group's
    starts = [i for i, side in cols if side == "for" and (i - 1, "for") not in cols]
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
    if len(parts) == 2 and len(parts[0].split()) == 1 and len(parts[1].split()) >= 2:
        # "Townsend | Ani Townsend": a column of surnames, then one of whole names (Bristol: PAR-FC-13); the surname
        # column's spelling where the other has a letter more or less ("Malik | Abdul Mali")
        surname, last = parts[0].lower(), parts[1].split()[-1].lower()
        if last == surname or len(last) >= 3 and (_one_apart(last, surname) or surname.startswith(last)):
            parts = [" ".join(parts[1].split()[:-1] + [parts[0]])]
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


def _totals(row: list[str], cols: list[tuple[int, str]]) -> dict[str, int] | None:
    """A table's row of totals, as each side's count, or None: numbers alone under the columns ("4 5 | 0 | 1": York,
    its "45" set with a space), or with "Total" before them ("Total\\n30 | 11 | 2": Ipswich; "TOTAL | 35 | 12 |":
    King's Lynn)."""
    cells = [_cell(c) for c in row]
    filled = [c for c in cells if c]
    if not filled or not any(re.search(r"\d", c) for c in filled) or not all(_TOTALS_CELL.fullmatch(c) for c in filled):
        return None
    if any(re.match(r"(?:sub[- ]?)?total", c, re.I) for c in filled[1:]) and not all(
            re.fullmatch(r"total\s*:?\s*\d[\d ]*", c, re.I) for c in filled):
        return None         # but "Total: 23 | Total: 7 | Total: 0", the word in every cell, is one (Vale of White Horse)
    out: dict[str, int] = {}
    for i, side in cols:        # a side over two columns may give a count under each
        if i < len(cells) and re.search(r"\d", cells[i]):
            out[side] = out.get(side, 0) + int(re.sub(r"\D", "", cells[i]))
    return out


_TOTALS_CELL = re.compile(r"(?:(?:sub[- ]?)?totals?\b\s*[:=-]?\s*)?(?:\d[\d ]*)?", re.I)
# the heading of a table's column of names: "Name", "Councillor" (King's Lynn), or none
_NAME_LABEL = re.compile(r"(?:(?:member|councill?or|cllr|surname)s?\.?|names?|)\s*:?", re.I)
# Why a table's vote is left out, for the status page to count (the research plan's K10)
TABLE_TOTALS = "the table’s names don’t add up to its own totals"
TABLE_BLANK_COLUMN = "a side’s names run on into a column of the table with no heading"
TABLE_COLUMNS = "the table’s rows don’t line up with its heading"
TABLE_WORD_COLUMN = "a vote written under another side’s heading in the table"


def _double_barrelled(names: list[str], surnames: set[str]) -> list[str]:
    """A double-barrelled surname wrapped over two lines of a cell without its hyphen ("T Roberts" above "Thomson":
    Broxtowe) is one name, where a member's surname is the two words joined: one of ``surnames``, the hyphenated
    surnames of the members the vote is matched to."""
    out: list[str] = []
    for n in names:
        if out and re.fullmatch(r"[A-Z][\w'’]+", n) and f"{out[-1].split()[-1]}-{n}".lower() in surnames:
            out[-1] = f"{out[-1]}-{n}"
        else:
            out.append(n)
    return out


def _head_excerpt(head: list[str]) -> str:
    """A table's heading row for a vote's excerpt, a heading over two columns written once ("For | For": a cell
    spanning both, ``minutes.tables``)."""
    return " | ".join(c for i, c in enumerate(head) if not (i and c and c == head[i - 1]))


def is_heading_cell(cell: str) -> bool:
    """Whether a table's cell could be in its heading row: empty, a side's heading, a heading for members who didn't
    vote, or the label of the column of names ("Councillor", "Name")."""
    c = _cell(cell)
    return not c or is_side_heading(c) or bool(_NOT_VOTING_COLUMN.match(c.rstrip(":"))) or bool(_NAME_LABEL.fullmatch(c))


def is_no_vote(cell: str) -> bool:
    """Whether a cell says a member cast no vote: "Not present", "Apologies", "Absent", "Did not vote"."""
    return bool(_WORD_SIDES["none"].match(_cell(cell).rstrip(".:")))


def count_label(cell: str) -> str | None:
    """The side a table of counts gives a row to ("For | 22"): "for", "against" or "abstain"; "other" for absent
    members, those not voting and the total; None for any other word."""
    c = _cell(cell).rstrip(":")
    side = next((s for s, rx in _COLUMNS.items() if rx.match(c)), None)
    if side:
        return side
    return "other" if _NOT_VOTING_COLUMN.match(c) or _TOTAL_ROW.match(c) else None


def totals_row(table: list[list[str]], counts: dict[str, int]) -> list[str] | None:
    """A row of totals for a table of members' votes, from its counts given in a table of their own (Barnet): "Total"
    and each count under the first column of its side, as wide as the heading. None where the table has no heading by
    side, or has a row of totals of its own: Barnet sets a vote's counts before its table as often as after it, so
    the counts after a table that gives its own are the next vote's. A count for a side the table has no column for
    is not in it ("Abstain | 22" under a table whose column is "Not Voting": Barnet); the others are still checked."""
    found = _heading(table)
    if not found:
        return None
    n, cols = found
    if any(_TOTAL_ROW.match(next((_cell(c) for c in r if _cell(c) and not re.fullmatch(r"\d+\.?", _cell(c))), ""))
           for r in table[n + 1:]):     # "64. | | TOTAL: 63 | 30 | 21": the row's number before the word
        return None         # its own row of totals: the counts after it may be the next vote's (Barnet, 19 Oct 2021)
    row = ["Total"] + [""] * (len(table[n]) - 1)
    for side, count in counts.items():
        i = next((i for i, s in cols if s == side), None)
        if i is not None:
            row[i] = str(count)
    return row


def is_side_heading(cell: str) -> bool:
    """Whether a table's cell is the heading of a side ("For", "Against the motion", "Abstained")."""
    return any(rx.match(_cell(cell)) for rx in _COLUMNS.values())


def parse_tables(tables: list[list[list[str]]], members: list[Member], first_block: int = 0,
                 context: str = "", text: str = "", refused: list[str] | None = None,
                 pool: list[Member] | None = None) -> list[Vote]:
    """Named votes set out as a table:

    * a heading row "Name | For | Against | Abstain | Absent" and a row per member with a mark (a tick, often lost as
      "?", or an X) in one column; the name may take several cells ("1 | Ernest | AMBE | L": Barnet), and the members
      may be set out in two halves side by side (Mid Sussex);
    * a column per side, the names listed in its cells ("For the motion | Against the motion": Gravesham);
    * a member's name and their vote as a word beside it, with no heading ("Mayor Lutfur Rahman | Against": Tower
      Hamlets), two members to a row (Oldham), or under the heading of its side ("Name | For | Against | Abstain",
      "Coates |  | Against |": King's Lynn).

    A row of totals, where the table has one, must agree with the names or marks read, or the table is left out; and
    so must the totals the item's minutes (``text``) give in words, where they give any. ``refused``, where given,
    gets a reason for each table left out because its own totals or its layout can't be read with confidence
    (the research plan's K10), for the status page to count. ``pool``, where given, is everyone the names may be
    matched to in the end (the meeting's members and those of the year around it), whose double-barrelled surnames
    are known to be one name each."""
    refused = refused if refused is not None else []
    matcher = Matcher(members)
    surnames = {w.lower() for m in (pool or members) for w in _HONOURS.sub(" ", m.name).split()[-1:] if "-" in w}
    # each member's name without titles, for a first name above a surname in a cell (``_first_names_above``)
    full = {" ".join(_HONOURS.sub(" ", m.name).replace("’", "'").split()).lower() for m in (pool or members)} - {""}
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
            # a heading row over the words ("Name | For | Against | Abstain": King's Lynn) is no member, and its
            # side's column is where each word must be; a row of totals under it is checked
            over = _heading(rows) if words else None
            if over and not all(_NAME_LABEL.fullmatch(_cell(c)) for i, c in enumerate(rows[over[0]])
                                if i not in dict(over[1])):
                over = None                     # a member's row that looks like one ("Al-Hamdani Sam | FOR | ...")
            head_sides = dict(over[1]) if over else {}
            sums: dict[str, int] = {}
            wrong_column = False
            for j in words:
                # the member's name: the cell before the row's words ("Coates |  | Against": the name, not the
                # empty "For" cell)
                k = j - 1
                while k >= 0 and k in words:
                    k -= 1
                for r, row in enumerate(rows):
                    if over and r == over[0]:
                        continue
                    if over and k >= 0 and k < len(row) and _TOTAL_ROW.match(_cell(row[k])):
                        sums = _totals(row, over[1]) or sums
                        continue
                    if j >= len(row) or not (word := _cell(row[j])) or k < 0 or k >= len(row):
                        continue
                    side = next((s for s, rx in _WORD_SIDES.items() if rx.match(word)), None)
                    name = _row_name([row[k]])
                    if side and side != "none" and name and not re.search(r"\d", name) and looks_like_name(name):
                        if head_sides.get(j, side) != side:
                            wrong_column = True
                        found.append((name, side))
            if len({n for n, _ in found}) < len(found):
                log.debug("a name with two votes in one table: %s", found)
                found = []
            if found and not _agrees(found, tallies):
                log.debug("no total in the minutes agrees with the table: %s", tallies)
                found = []
            counts = {side: sum(1 for _, s in found if s == side) for side in ("for", "against", "abstain")}
            why = TABLE_WORD_COLUMN if found and wrong_column else TABLE_TOTALS if found and any(
                counts[side] != n for side, n in sums.items()) else ""
            if why:
                # left out, and counted; its number is kept, so that the votes after it keep theirs
                log.debug("%s: totals %s, words read %s", why, sums, counts)
                refused.append(why)
                block += 1
                continue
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
            sums = {}
            # a column with no heading after a side's: that side's names run on into it (Coventry), where the
            # table's own totals show so; columns before the first side's are not read
            first = min(i for i, _ in cols)
            run_on: dict[int, str] = {}
            for k in range(first + 1, len(head)):
                if not head[k] and k not in dict(cols):
                    left = run_on.get(k - 1) or dict(cols).get(k - 1)
                    if left:
                        run_on[k] = left
            carried = False
            short: list[str] = []
            past = False                # names in a cell past the heading's last
            longer = rows_read = 0      # rows with more cells than the heading, of the rows read
            for row in rows[start + 1:]:
                if nested and len(row) < len(head):
                    # a table inside a cell, its rows repeated after it (found by the 100-vote check); names in them
                    # that are read nowhere else are rows the heading doesn't fit (Broxtowe, cells over two columns)
                    short += [n for c in row if c.strip() and _totals([c], [(0, "for")]) is None
                              for n in split_names(_column_cell(c, full))]
                    continue
                if any(_cell(c) for c in row) and all(any(rx.match(_cell(c)) for rx in _COLUMNS.values())
                                                      for c in row if _cell(c)):
                    continue        # the heading again, after a page break: "For | Against | Abstained" (Test Valley)
                if (totals := _totals(row, cols + sorted(run_on.items()))) is not None:
                    # the totals, under each column: "4 5 | 0 | 1" (York, its "45" set with a space)
                    sums = totals
                    continue
                if any(_cell(c) for c in row):
                    rows_read += 1
                    longer += len(row) > len(head)
                    past = past or any(_cell(c) for c in row[len(head):])
                for i, side in cols + sorted(run_on.items()):
                    if i < len(row) and row[i].strip():
                        cell = _column_cell(row[i], full)
                        # "ASHTON, Tony": one member written surname first, not two names
                        one = re.fullmatch(r"([A-Z][A-Z'’-]+(?: [A-Z][A-Z'’-]+)?),\s*([A-Z][\w'’-]+(?: [A-Z][\w'’-]+)?)", cell)
                        names = [f"{one.group(2)} {one.group(1).title()}"] if one else \
                            _double_barrelled(split_names(cell), surnames)
                        found += [(n, side) for n in names]
                        carried = carried or (i in run_on and bool(names))
            found = _same_member_once(list(dict.fromkeys(found)), sums)
            if len({n for n, _ in found}) < len(found):
                log.debug("a name in two columns: %s", found)
                found = []                  # one name in two columns: the table was misread, leave it out
            if found and not _agrees(found, tallies):
                log.debug("no total in the minutes agrees with the table: %s", tallies)
                found = []
            counts = {side: sum(1 for _, s in found if s == side) for side in ("for", "against", "abstain")}
            agree = bool(sums) and all(counts[side] == n for side, n in sums.items())
            # rows the heading doesn't fit: names past its last cell, most rows longer than it (a heading cell over
            # two columns, stored before ``minutes.tables`` set it over both: Coventry), or names only in rows
            # shorter than it
            wide = past or longer * 2 > rows_read or bool(set(short) - {n for n, _ in found})
            why = "" if not found else TABLE_COLUMNS if wide else TABLE_BLANK_COLUMN if carried and not (
                agree and set(run_on.values()) <= set(sums)) else TABLE_TOTALS if sums and not agree else ""
            if why:
                # left out, and counted; its number is kept, so that the votes after it keep theirs
                log.debug("%s: totals %s, names read %s", why, sums, counts)
                refused.append(why)
                block += 1
                continue
            if found:
                outcome = _outcome(context)
                excerpt = _head_excerpt(head) + " … (" + str(len(found)) + " members)"
                for name, side in found:
                    out.append(Vote(block, side, name, matcher.match(name), outcome, "", excerpt))
                block += 1
            continue
        totals: dict[str, int] = {}
        for row in body:
            shift = _shift(row, head)
            gap = len(head) - len(row)
            if gap > 0 and row and _TOTAL_ROW.match(_cell(row[0])) and not any(_cell(c) for c in head[1:1 + gap]):
                # a row of totals whose first cell is narrower than the heading's, which spans the name's cells and
                # is set over each of them (``minutes.tables``: "Councillor" over four, "Total" over one: Barnet)
                shift = -gap
            for names, sides in _groups(head, cols):
                if names and names[0] == 0:
                    cells = row[:names[-1] + shift + 1]      # the heading's first cell spans the name's cells
                else:
                    cells = [row[i + shift] for i in names if i + shift < len(row)]
                name = _row_name(cells)
                marks = [(side, _cell(row[i + shift])) for i, side in sides if i + shift < len(row)]
                if _TOTAL_ROW.match(name):
                    for side, mark in marks:
                        if mark.isdigit():
                            totals[side] = totals.get(side, 0) + int(mark)
                    continue
                written = " ".join(_HONOURS.sub(" ", name).split())
                if not written or re.search(r"\d", written) or not looks_like_name(written):
                    continue
                # "APOLOGIES" or "Absent" written in a side's column is no vote (Breckland, 2019: three members
                # sending apologies read as voting for)
                marked = {side for side, mark in marks if mark and not is_no_vote(mark)}
                if len(marked) == 1:
                    found.append((written, marked.pop()))
        if not found:
            continue
        counts = {side: sum(1 for _, s in found if s == side) for side in ("for", "against", "abstain")}
        if any(counts[side] != n for side, n in totals.items()):
            log.debug("totals %s, marks read %s", totals, counts)
            refused.append(TABLE_TOTALS)
            continue                        # the marks read differ from the table's own totals: misread
        if len({n for n, _ in found}) < len(found):
            log.debug("a name marked twice: %s", found)
            continue
        if not _agrees(found, tallies):
            log.debug("no total in the minutes agrees with the table: %s", tallies)
            continue
        outcome = _outcome(context)
        excerpt = _head_excerpt(head) + " … (" + str(len(found)) + " members)"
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


# ---------- the guard: a vote whose names don't add up is never published (the research plan of 8 December 2026, K2)

_SIDE_W = (r"(?P<side>not\s+in\s+favour(?:\s+of)?|(?<!\bnot\s)(?:for|in\s+favour(?:\s+of)?)|against|againt|abstentions?"
           r"|absentions?|astentions?|abstain(?:ed|ing)?)")
_OBJ_W = (r"(?:\s+(?:of\s+)?(?:the\s+)?(?P<obj>(?:(?:first|second|third|fourth|1st|2nd|3rd|4th)\s+)?(?:original\s+|"
          r"substantive\s+|amended\s+)?(?:motion|amendment(?:\s+(?:\d{1,2}|[A-Z])\b)?|recommendations?|resolutions?|"
          r"proposals?|budget|report)))?")
_FAVOUR = r"(?P<side>for|favour(?:\s+of)?|against|againt|abstentions?|absentions?|astentions?|abstain(?:ed|ing)?)"   # after "voting in"
_PRINTED = (
    # "For (43)", "Votes for: (41)", "For the Motion (24) –", "AGAINST the Amendment (0)", "voted against the
    # recommendation (1)"; not the numbers of what was voted on ("for recommendations (1) and (2)")
    re.compile(rf"\b{_SIDE_W}{_OBJ_W}\s*[:=–—-]?\s*[(\[]\s*(?P<n>\d+)\s*(?:votes?|members?|total)?\s*[)\]]"
               r"(?!\s*(?:and|,|or|&)\s*[(\[]\s*\w{1,3}\s*[)\]])", re.I),
    # "FOR – 71 Members", "Those voting FOR – 56", "For - 65 Against - 0", "Against: 0"
    re.compile(rf"\b{_SIDE_W}{_OBJ_W}\s*[:=–—-]+\s*(?P<n>\d+)\b(?!\s*[-–/.:]\s*\d)(?!\s*(?:%|per\b|years?\b|months?\b))",
               re.I),
    # "11 members having voted for the amendment", "with 46 members voting for", "7 members having abstained", "12
    # votes were cast against"; not "no one voted against"
    # not "a request was made by five Members for a named vote" (Darlington), nor "... = 26 votes Against: ...", the
    # count that closes the list before the next side's heading (Bridgend)
    re.compile(rf"(?<!\bno\s)(?<!=)(?<!=\s)\b(?P<n>{_NUMBER})\s+(?:(?:members?|councill?ors?)\s+(?:having\s+|were\s+|was\s+)?"
               rf"(?:voted|voting|cast|recorded)\s+|votes?\s+(?:(?:were|was)\s+)?(?:(?:cast|recorded)\s+)?)"
               rf"(?:in\s+)?{_FAVOUR}{_OBJ_W}\b", re.I),
    # "(25 voting in favour, 3 against)", "41 voted for"
    re.compile(rf"(?<!\bno\s)\b(?P<n>{_NUMBER})\s+(?:having\s+)?(?:voted|voting)\s+(?:in\s+)?{_FAVOUR}{_OBJ_W}\b", re.I),
    # "31 for, 48 against and one abstention", "with 37 in favour and 3 voting against"; not "item 4 for information"
    re.compile(rf"(?<!\bno\s)\b(?P<n>{_NUMBER})\s+{_SIDE_W}(?=\s*(?:,|;|\)|\.|\band\b|\bwith\b|$))", re.I),
    # "For the proposal 19 votes (namely, ...)", "Abstentions 1 vote"
    re.compile(rf"\b{_SIDE_W}{_OBJ_W}\s+(?P<n>{_NUMBER})\s+votes?\b", re.I),
)
# a count in brackets at the end of a list, the side named by the heading before it: "for the amendment - ... Smith
# and Tolland (14);" (Dundee); "... and Michael Williams [22] [Councillors Di Clements and Sam Kurtz were not present
# ...]" (Pembrokeshire), a note in brackets after it
_LIST_COUNT = re.compile(r"[A-Za-z.')]\s*[(\[]\s*(?P<n>\d+)\s*[)\]](?=\s*(?:[;.,]|[-–—]\s|\band\b|[(\[]|$))")
# "carried by 4 votes to 2", "rejected by 47 votes to 7": the two sides' counts, in an order that varies with the
# outcome and the clerk, so only the pair is checked
_VOTES_TO = re.compile(rf"\bby\s+(?P<a>{_NUMBER})\s+votes?\s+to\s+(?P<b>{_NUMBER})\b", re.I)
_MOVES_ON = re.compile(r"\b(?:then|put to|moving to|subsequently|next|moved|resolved)\b", re.I)
# "Total For: 39", "Total Against: Nil": the count that closes the list before it
_CLOSING_TOTAL = re.compile(r"\btotal\s*$", re.I)
# "Abstentions 1 vote (namely, Councillor Bromwich)": a count that heads its own list of names
_OPENS_NAMELY = re.compile(r"\s*\(\s*namely\b", re.I)


def _side_of(word: str, obj: str | None, scottish: bool) -> str:
    word = word.lower()
    if word.startswith("ab"):
        return "abstain"
    if word.startswith(("again", "not")):
        return "against"
    if scottish and obj and _is_amendment(obj):
        return "against"         # a Scottish division: the amendment's supporters are the vote's second side
    return "for"


def _region(flat: str, block: list[Vote]) -> str:
    """The words of one vote in its extract: from the start of the sentence its first list is in, to the end of the
    sentences after its last name, up to one that moves on to another question."""
    return _region_at(flat, block)[0]


def _region_at(flat: str, block: list[Vote]) -> tuple[str, int]:
    """``_region``, and where in it the vote's first list starts: its heading, or its first name if it has none."""
    first = next((p for v in block if (p := flat.find(v.name)) >= 0), -1)
    if first < 0:
        return flat, 0
    last = first
    for v in block:              # each name after the one before it, so that the next vote's names are not this one's
        p = flat.find(v.name, last)
        last = p + len(v.name) if p >= 0 else last
    heads = [h for h in HEADING.finditer(flat) if h.lastgroup != "none" and h.start() <= first]
    at = heads[-1].start() if heads else first
    ends = [0] + [m.end() for m in re.finditer(r"(?<=[a-z)\]]{2})[.!?]\s+(?=[A-Z])", flat[:at + 1])]
    stop = ends[-1]
    if len(ends) >= 2 and _ANNOUNCED.search(flat[ends[-2]:stop]):
        stop = ends[-2]      # the sentence announcing this vote: "A recorded vote was taken by roll call and the
        #                      motion was declared defeated 31 for, 48 against and one abstention." (North Yorkshire)
    after = ""
    for sentence in _SENTENCE_END.split(flat[last:last + 400]):
        if _MOVES_ON.search(sentence):
            after += sentence[:_MOVES_ON.search(sentence).start()]
            break
        after += sentence + ". "
    return flat[stop:last] + after, max(0, at - stop)


def printed_counts(excerpt: str, block: list[Vote], scottish: bool = False) -> list[tuple[str, int, str]]:
    """Each count of a side the minutes print in a vote's extract, wherever it is: beside a heading ("For (43)",
    "FOR – 71 Members"), after a list ("... and Tolland (14);"), in a sentence ("11 members having voted for the
    amendment", "with 37 in favour and 3 voting against", "31 for, 48 against and one abstention") or before names
    ("For the proposal 19 votes (namely, ...)"): (side, count, the words)."""
    flat = flatten(excerpt).removeprefix("…").removesuffix("…").strip()
    text, heading = _region_at(flat, block)
    out: list[tuple[str, int, str]] = []
    taken: list[tuple[int, int]] = []
    for rx in _PRINTED:
        for m in rx.finditer(text):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            if m.end() <= heading and (_CLOSING_TOTAL.search(text[max(0, m.start() - 12):m.start()])
                                       or _OPENS_NAMELY.match(text, m.end())):
                # "... and Tom Tyson. Total For: 39 Total Against: Nil ... The recorded vote regarding resolutions (2)
                # ... was as follows: For: ..." (North Hertfordshire): a total that closes a list before this vote's
                # first heading is the list's before it, another vote's (the research plan's K9); and so is a count
                # that heads a list of its own there: "... Rolfe and Skinner) Abstentions 1 vote (namely, Councillor
                # Bromwich) Amendment 2.1 For the proposal 10 votes (namely, ...": Stratford-on-Avon, whose amendments
                # follow each other with no full stop between them
                taken.append((m.start(), m.end()))
                continue
            taken.append((m.start(), m.end()))
            out.append((_side_of(m.group("side"), m.groupdict().get("obj"), scottish), _number(m.group("n")),
                        m.group(0).strip()))
    heads = [h for h in HEADING.finditer(text) if h.lastgroup != "none"]
    for m in _LIST_COUNT.finditer(text):
        if any(a <= m.start("n") < b for a, b in taken):
            continue
        before = [h for h in heads if h.end() <= m.start()]
        if not before or not re.search(r"[A-Za-z]{2}", text[before[-1].end():m.start() + 1]):
            continue
        h = before[-1]
        if re.search(r"[(\[]\s*\d+\s*[)\]]|\d", text[before[-1].end():m.start()]):
            continue             # another count between the heading and this one: not this list's
        if re.search(r"\d", h.group(0)):
            continue             # the heading gives the count: "Abstain (4) ... Dr L Sullivan (33)", a paragraph's number
        if not any(text[:m.start() + 1].rstrip(" .").endswith(v.name) for v in block):
            # not after a name read: "Declined to vote (1)", "Total (36)". (Up to K10 this looked at the text before
            # the name's last letter, so that no count after a list was ever checked: the research plan's K10; up to
            # K11 a full stop between the name and the count did the same: "..., Toms, Wallis. (23)", Darlington)
            continue
        side = _side_of(h.lastgroup or "for", h.group(0) if _is_amendment(h.group(0)) else None, scottish)
        out.append((side, int(m.group("n")), f"{h.group(0).strip()} … ({m.group('n')})"))
    return out


def refusal(block: list[Vote], scottish: bool | None = None) -> str | None:
    """Why one named vote read from minutes text must not be published, or None (the research plan of 8 December
    2026, K2): any count of a side the minutes print, wherever it is (``printed_counts``), must equal the names read
    on that side, and no member may be on one side twice. A vote read from a table has its own checks of its counts
    (``parse_tables``), and the same check of the members: one member matched twice on one side, as by names split
    across a table's cells, leaves it out too (Guildford; the research plan's K8)."""
    if not block:
        return None
    ids = [(v.side, v.member_id) for v in block if v.member_id]
    twice = sorted({f"{side}: {mid}" for side, mid in ids if ids.count((side, mid)) > 1})
    if twice:
        return "one member twice on one side"
    if is_table_excerpt(block[0].excerpt):
        return None
    counts = {side: sum(1 for v in block if v.side == side) for side in ("for", "against", "abstain")}
    if scottish is None:
        scottish = block[0].question == MOTION_OR_AMENDMENT
    for side, n, words in printed_counts(block[0].excerpt, block, scottish):
        if counts[side] != n:
            return f"the minutes print “{words}”, and {counts[side]} names were read for {side}"
    region = _region(flatten(block[0].excerpt).removeprefix("…").removesuffix("…").strip(), block)
    for m in _VOTES_TO.finditer(region):
        if sorted((_number(m.group("a")), _number(m.group("b")))) != sorted((counts["for"], counts["against"])):
            return f"the minutes print “{m.group(0).strip()}”, and names were read {counts}"
    return None
