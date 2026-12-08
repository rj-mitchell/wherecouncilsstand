"""Turn ranked minutes passages into numbered, citable sources (adapted from Where Countries Stand).

Each source's title tells the model where the passage comes from and who it names, using only facts from the record:
the council, the meeting and its date, the agenda item, the party in overall control of the council on the date, and
the councillors the passage names with their party on the date. Where the item has a named vote, the vote is given as
a further block: who voted which way, and their parties on the date.

Control is a fact about the council, not about who spoke (decision 27). So a councillor whose party on the date is not
the party in control is marked so ("Councillor Hannah Kitching (Liberal Democrats; not the party in control)"), and
where the council has a directly elected mayor (reference/people.py) and the passage speaks of a mayor, the title
gives the mayor and their party too: a Labour mayor's point at a council under Reform UK control is then never read
as Reform UK's. At a strategic authority the mark is "not the mayor's party".

The passage's text and its item's title go through scrub.py again here, as they were when indexed, so that a rule
or an entry on the suppression list added since the index was built applies to what the model is given and the
page shows at once.

A passage of minutes read by OCR from a scanned document is marked (``scanned`` on its card, given only when true),
so that the page says so beside it (decision 40).

A passage that isn't minutes but the council's published record of a decision, read where a meeting has no minutes
(decision 42), is titled "Decision record of ..." and not "Minutes of ...", so the model reports it as that
(rag/prompts.py), and is marked (``decision_record`` on its card, given only when true) so the page says so too.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from councils import scrub, store, suppress
from councils.api import titles
from councils.config import Settings
from councils.parse.votes import plain_name
from councils.rank.evidence import evidence_group, group_label
from councils.reference import people

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"“(])")
_MAYOR = re.compile(r"\bmayor", re.I)
BLOCK_WORDS = 70
BEFORE = 300        # characters of the minutes' words just before a named vote given with it (B3)
# How the title of a source that is a decision record begins, where a source from minutes begins "Minutes" (decision
# 42). The briefing instructions name these words (rag/prompts.py).
DECISION_TITLE = "Decision record"
KIND_LABEL = {"council": "full council", "cabinet": "cabinet", "policy": "policy committee",
              "board": "strategic authority's board", "mayor": "mayor's decisions",
              "scrutiny": "overview and scrutiny committee"}
SIDE_LABEL = {"for": "For", "against": "Against", "abstain": "Abstained"}
# a Scottish division is between a motion and an amendment: its sides are each for something (parse/votes.py)
SCOTTISH_SIDE_LABEL = {"for": "For the motion", "against": "For the amendment", "abstain": "Abstained"}


@dataclass
class Source:
    n: int                      # 1-based number shown as [Source n]
    kind: str                   # "minutes"
    title: str
    url: str
    blocks: list[str]           # citable text, verbatim from the minutes (other people's names removed)
    meta: dict[str, Any] = field(default_factory=dict)

    def search_result(self) -> dict[str, Any]:
        return {
            "type": "search_result",
            "source": self.url,
            "title": self.title,
            "content": [{"type": "text", "text": b} for b in self.blocks],
            "citations": {"enabled": True},
        }

    def card(self) -> dict[str, Any]:
        return {"n": self.n, "kind": self.kind, "title": self.title, "url": self.url, **self.meta}


def fmt_date(iso: str | date) -> str:
    d = date.fromisoformat(iso) if isinstance(iso, str) else iso
    return f"{d.day} {d.strftime('%B %Y')}"


def blocks_for(text: str, words: int = BLOCK_WORDS) -> list[str]:
    """Lines, with long ones split into runs of whole sentences, so a citation points at a few sentences."""
    out: list[str] = []
    for para in [p.strip() for p in text.split("\n") if p.strip()]:
        if len(para.split()) <= words:
            out.append(" ".join(para.split()))
            continue
        buf: list[str] = []
        n = 0
        for sent in _SENTENCE.split(para):
            buf.append(" ".join(sent.split()))
            n += len(sent.split())
            if n >= words:
                out.append(" ".join(buf))
                buf, n = [], 0
        if buf:
            out.append(" ".join(buf))
    return out or [text]


class Lookup:
    """Councillors' names and parties, and named votes, for the councils in a set of records (read once)."""

    # the items whose minutes were read by OCR from a scanned document (decision 40); none until they are read
    scanned: frozenset[str] | set[str] = frozenset()
    # the items whose text is the published decision, not minutes (decision 42)
    decisions: frozenset[str] | set[str] = frozenset()

    def __init__(self, settings: Settings, gss_codes: set[str], without_votes: Sequence[str] = ()):
        root = settings.parquet_dir
        left_out = set(without_votes)
        self.people: dict[str, people.Council] = {}
        self.votes: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.surnames: dict[str, set[str]] = {}
        self.suppressions = suppress.load(settings.data_dir)
        self.scanned, self.decisions = set(), set()
        for gss in gss_codes:
            self.scanned |= store.parquet.scanned_items(root, gss)
            self.decisions |= store.parquet.decision_items(root, gss)
            att = store.parquet.read(root, "attendance", gss)
            self.surnames[gss] = scrub.surnames(root, gss)
            meetings = store.parquet.read(root, "meetings", gss)
            self.people[gss] = people.build(att, meetings).get(gss) or people.Council(gss)
            for v in store.parquet.read(root, "votes", gss):
                if v["vote_id"] not in left_out:
                    self.votes[v["item_id"]].append(v)

    def member(self, key: str, d: date, control: str = "") -> str:
        """"Councillor Name (Party)", with the party on the date, and marked where it is not the party in control
        (``control``, the council's on the date): see ``not_in_control``."""
        gss, _, mid = key.partition(":")
        c = self.people.get(gss)
        if not c:
            return ""
        name = plain_name(c.name_of(mid))          # without a role title written with it (PAR-FC-07)
        code = c.party_on(mid, d)
        party = people.party_name(code, gss) if code else "party not recorded"
        return f"Councillor {name} ({party}{not_in_control(code, control)})"

    def elected_mayor(self, gss: str, d: date, control: str = "") -> tuple[str, str, str]:
        """A council's directly elected mayor on the date, as (member id, name, "(Party)" marked as ``member``
        marks it), or empty strings if it has none recorded (reference/people.py). Not for a strategic authority,
        whose mayor is given as its control."""
        c = self.people.get(gss)
        mid = c.mayor_on(d) if c else ""
        if not c or not mid:
            return "", "", ""
        code = c.party_on(mid, d)
        party = people.party_name(code, gss) if code else "party not recorded"
        return mid, plain_name(people.mayor_name(c.name_of(mid))), f"({party}{not_in_control(code, control)})"

    def vote_blocks(self, item_id: str, gss: str, d: date) -> list[str]:
        """Each named vote recorded at an item, as the model is given it: what it was on (its label, as on its page),
        the minutes' own words just before it, which say what was put to the vote and who moved it, its result only
        where that agrees with the counts, and each side's names with their parties on the date (the research plan
        of 8 December 2026, B3 and K5)."""
        rows = self.votes.get(item_id) or []
        if not rows:
            return []
        c = self.people.get(gss)
        out = []
        for vote_id in sorted({r["vote_id"] for r in rows}):
            vs = [r for r in rows if r["vote_id"] == vote_id]
            sides: dict[str, list[str]] = defaultdict(list)
            for r in vs:
                party = people.party_name(c.party_on(r["member_id"], d), gss) if c and r["member_id"] and \
                    c.party_on(r["member_id"], d) else ""
                sides[r["vote"]].append(f"{r['name']} ({party})" if party else r["name"])
            question = vs[0]["question"] or ""
            counts = {s: len(sides.get(s, [])) for s in ("for", "against", "abstain")}
            result = titles.outcome({"outcome": vs[0]["outcome"], "counts": counts, "question": question,
                                     "partial": len(sides) == 1})
            head = "Named vote recorded in these minutes" + (
                " between a motion and an amendment" if question == titles.MOTION_OR_AMENDMENT
                else f" on the {question}" if question else "")
            label = self._label(vs[0], gss)
            if label and label.lower().rstrip("s") != question.rstrip("s"):
                head += f" ({label})"      # "Amendment 2 by Cllr Lyon"; not "(Motion)" after "on the motion"
            head += f", {result}" if result else ""
            labels = SCOTTISH_SIDE_LABEL if question == titles.MOTION_OR_AMENDMENT else SIDE_LABEL
            before = self._words_before(vs[0], gss)
            text = head + "." + (f" The minutes just before it: “{before}”" if before else "") + " " + " ".join(
                f"{labels[s]} ({len(names)}): {', '.join(names)}." for s, names in sides.items())
            if len(sides) == 1:
                # a vote with one side read may be incomplete; say so rather than let it read as the whole vote
                text += (" Only this side is recorded here: the minutes may give the others in a form that could "
                         "not be read, or record none.")
            out.append(text)
        return out

    def _label(self, row: dict[str, Any], gss: str) -> str:
        """What the vote was on, from its extract ("Amendment 2 by Cllr Lyon"), as its page labels it; who moved it
        only where they are a councillor and nothing removes the name (as ``Data._labels``)."""
        excerpt = row.get("excerpt") or ""
        label = titles.derive_label(titles.before_vote(excerpt), row.get("question") or "",
                                    titles.headings(excerpt)) or ""
        if " by Cllr " in label:
            who = label.split(" by Cllr ", 1)[1]
            surname = re.sub(r"[^\w-]", "", who.split()[-1]).lower()
            if surname not in self.surnames.get(gss, set()) or \
                    scrub.minutes_text(label, self.surnames.get(gss, set()), self.suppressions, gss,
                                       row["item_id"]) != label:
                label = label.split(" by Cllr ")[0]
        return label

    def _words_before(self, row: dict[str, Any], gss: str) -> str:
        """The minutes' last sentences before the vote's first list of names, at most ``BEFORE`` characters, cut at
        a sentence's start, with the names of anyone who isn't a councillor removed as everywhere else: "The
        amendment moved by Councillor Smith was put to the vote." Says what was voted on, which may only have been
        proposed."""
        words = titles.before_vote(row.get("excerpt") or "").strip()
        if len(words) > BEFORE:
            cut = words[-BEFORE:]
            start = re.search(r"(?<=[.;:!?])\s+(?=[A-Z])", cut)
            words = cut[start.end():] if start else "…" + cut.split(" ", 1)[-1]
        words = scrub.minutes_text(words, self.surnames.get(gss, set()), self.suppressions, gss, row["item_id"])
        return words.strip()


def not_in_control(party: str, control: str) -> str:
    """The mark on a named person whose party on the date is not the party in control (decision 27): "; not the party
    in control" at a council under one party's control, "; not the mayor's party" at a strategic authority with a
    mayor. Nothing where the party isn't recorded, or no single party is in control."""
    if not party or not control or control in (people.NOC, people.NO_SINGLE_PARTY, people.JOINT_COMMITTEE):
        return ""
    if control.startswith(people.MAYOR):
        return "; not the mayor's party" if party != control[len(people.MAYOR):] else ""
    return "; not the party in control" if party != control else ""


def record_source(n: int, r: dict[str, Any], lookup: Lookup, group_by: str = "control") -> Source:
    d = date.fromisoformat(r["date"])
    names, sup = lookup.surnames.get(r["gss"], set()), lookup.suppressions
    r = {**r, "item_title": scrub.item_title(r.get("item_title") or "", names, sup, r["gss"], r["record_id"]),
         "heading": scrub.item_title(r.get("heading") or "", names, sup, r["gss"], r["record_id"]),
         "text": scrub.minutes_text(r["text"], names, sup, r["gss"], r["record_id"], r.get("item_title") or "")}
    control = people.party_name(r["control"], r["gss"]) if r.get("control") else "not recorded"
    if r.get("council_type") == "strategic_authority":
        # a strategic authority has no party in control; its mayor's party is shown as that (decision 19)
        control_bit = ("strategic authority; its mayor on the date: " + control.removeprefix("Mayor: ")
                       if (r.get("control") or "").startswith(people.MAYOR) else
                       # one of Wales's corporate joint committees (decision 38): never called a strategic authority
                       "corporate joint committee of councils in Wales: no single party in control"
                       if r.get("control") == people.JOINT_COMMITTEE else
                       "strategic authority with no mayor on the date: no single party in control")
    else:
        control_bit = f"party in overall control of the council on the date: {control}"
    # a joint committee's own meeting is stored as a "board", but isn't a strategic authority's (decision 38)
    kind_label = ("the joint committee's own meeting" if r.get("control") == people.JOINT_COMMITTEE
                  and r["kind"] == "board" else KIND_LABEL.get(r["kind"], r["kind"]))
    # the council's directly elected mayor, where it has one and the passage speaks of a mayor or names them
    mayor_id, mayor, mayor_party = ("", "", "") if r.get("council_type") == "strategic_authority" else \
        lookup.elected_mayor(r["gss"], d, r.get("control") or "")
    member_ids = r.get("members") or []
    if mayor and not (_MAYOR.search(r["text"]) or f"{r['gss']}:{mayor_id}" in member_ids):
        mayor = ""
    named = [x for x in (lookup.member(m, d, r.get("control") or "") for m in member_ids
                         if not (mayor and m == f"{r['gss']}:{mayor_id}")) if x]
    # not minutes but the published record of the item's decision, read for want of minutes (decision 42)
    decision_record = r["record_id"] in lookup.decisions
    title_bits = [
        f"{DECISION_TITLE if decision_record else 'Minutes'} of {r['council_name']}, {r['committee']} "
        f"({kind_label}), {fmt_date(d)}",
        f"item {r['item_number']} {r['item_title']}".strip() if r.get("item_number") else r["item_title"],
        control_bit,
    ]
    if mayor:
        title_bits.append(f"directly elected mayor of the council on the date: {mayor} {mayor_party}")
    if named:
        title_bits.append("councillors named in this passage: " + "; ".join(named))
    title = " — ".join(b for b in title_bits if b)
    votes = lookup.vote_blocks(r["record_id"], r["gss"], d)
    blocks = blocks_for(r["text"]) + votes
    meta = {k: r.get(k) for k in ("record_id", "date", "gss", "council_name", "committee", "kind", "item_title",
                                  "item_number", "control", "parties", "heading", "ranking")}
    meta["group"] = group_label(evidence_group(r, group_by), group_by, r)
    meta["text"] = r["text"]
    if r["record_id"] in lookup.scanned:
        meta["scanned"] = True       # read from a scanned document: the page says so beside the passage
    if decision_record:
        meta["decision_record"] = True      # not minutes: the page says so beside the passage
    # who the passage is about, each with their own party on the date, for the page to show beside the group's
    # heading, which names only the council's control (decision 27)
    meta["named"] = ([f"{mayor}, the directly elected mayor {mayor_party}"] if mayor else []) + named
    # the named votes recorded at this item, for the page to show and link to (/votes/<id>)
    meta["votes"] = [{"vote_id": vid, "text": text} for vid, text in
                     zip(sorted({v["vote_id"] for v in lookup.votes.get(r["record_id"], [])}), votes, strict=False)]
    return Source(n, "minutes", title, r["url"], blocks, meta)


def build_sources(settings: Settings, records: list[dict[str, Any]], group_by: str = "control",
                  without_votes: Sequence[str] = ()) -> list[Source]:
    """``without_votes``: named votes to leave out (hidden while a concern about them is decided): the item's
    minutes are still a source, without the site's reading of who voted which way."""
    lookup = Lookup(settings, {r["gss"] for r in records}, without_votes)
    return [record_source(i, r, lookup, group_by) for i, r in enumerate(records, 1)]
