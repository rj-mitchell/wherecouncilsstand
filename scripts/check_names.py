#!/usr/bin/env python3
"""Check that the tests name nobody from real minutes but councillors (the charity's privacy plan of December 2026,
Part C, item 7; docs/DECISIONS.md, 59).

    uv run python scripts/check_names.py            # fails, listing each name that is not on the reviewed list
    uv run python scripts/check_names.py --list     # every name found, with where, for a review

The tests' fixtures are trimmed copies of real council pages and minutes (tests/fixtures), recorded answers on a
made-up record (tests/golden) and text typed into the tests themselves. Real minutes name council staff, members of
the public, applicants and objectors, and the repository is public: a fixture must not be the place their names
are published. So every personal name the tests hold is on a reviewed list, scripts/fixture-names.txt, each marked:

    councillor: a councillor, an elected mayor or an honorary alderman, named as one where the fixture has them
    invented:   made up for the tests, or put in the place of a real person who is not a councillor
    not-a-name: words the rules below take for a name, and are not one ("Tees Valley Review"); a single word
                ("Agenda") says that whatever holds it is not a name, so only a word no person is called goes there

and this check fails on any name-shaped text that is not on it. A name the text itself styles as a councillor's
("Councillor Ann Other", "Cllr", "Alderman", "Bailie", "Provost") needs no entry.

Name-shaped text is found three ways, in every tracked file under the test folders:

1. by the site's own rules for the names of people who aren't councillors (src/councils/parse/redact.py,
   ``found``), with no councillor known, so every name the site would remove is listed: a name with a title, a
   role, a verb of speaking, a description ("a local resident"), in a list of officers, in a question's header;
2. as a list gives them: a line, a table's cell, an attribute or a recorded value that is nothing but a name
   ("Julie Garside", "M Hadlow", "Edwards, Emyr"), which is how attendance lists and members' pages write them;
3. as a meetings system records them: the ``name`` of each attendee in a Modern.gov meeting, and the author in a
   PDF's own details.

A PDF is read as the site reads one. A file that cannot be read as text (the old search index, an image) must be
under a folder the list marks ``unread``, with what it holds and how that was checked.

What this cannot catch, said plainly: a name in running text with nothing around it that the rules know (as on the
site itself; docs/PILOT.md); a name spelt with words the list marks as not a name; a real person who shares a name
on the list; anything in a file marked ``unread``; and whether a name marked ``councillor`` is one, which rests on
the review that put it there (the fixture's own words, never a register).
"""

from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from councils.parse import redact  # noqa: E402

FOLDERS = ("tests", "web/src/__tests__", "eval")
LIST = ROOT / "scripts" / "fixture-names.txt"
KINDS = ("councillor", "invented", "not-a-name", "unread")
# files of fixtures: rules 2 and 3 are for these (a test's own code is full of capitalised words that are no list)
DATA = (".html", ".xml", ".txt", ".json", ".jsonl", ".sql", ".toml", ".csv", ".pdf")
TEXT = (*DATA, ".py", ".ts", ".tsx", ".md")
# a name the text itself gives to a councillor, an elected mayor or one of the civic titles councillors hold
ELECTED = (r"(?:Councillors?|Coun[c]?i+l+ors?|Coucillor|Cllrs?\.?|Cynghorydd|Alderm[ae]n|Bailies?|Baillie|"
           r"(?:Depute |Lord )?Provost|(?:GM |City |Elected |Deputy |Lord |Civic )?Mayor)")
_TITLE = (r"(?:Mr|Mrs|Ms|Miss|Mx|Dr|Prof|Professor|Sir|Dame|(?:(?:Right|Rt|Very)\.? )?(?:Reverend|Revd|Rev)|Canon)"
          r"\.?")
_WORD = r"[A-Z][a-z'’]+(?:[A-Z][a-z'’]+)?(?:-[A-Z][a-z'’]+)?"
_LETTERS = r"(?:,? (?:MBE|OBE|CBE|BEM|DL|JP|KC|MP))*"
# rule 2: nothing but a name. "Julie Garside", "Dr. John Doddy", "M Hadlow", "J. Eastcote", "R D Tate",
# "Edgar W Orton", "Anne Callaghan BEM"; and surname first, "Edwards, Emyr", "Berriman, Jake"
LISTED = re.compile(
    rf"(?:{_TITLE} )?(?:(?:[A-Z]\.? ){{1,3}}{_WORD}|{_WORD}(?: [A-Z]\.?)?(?: {_WORD}){{1,2}}){_LETTERS}|"
    rf"{_WORD}, {_WORD}(?: [A-Z]\.?)?")
# what the fixtures already use where a real name was taken out: "Person 3"
PLACEHOLDER = re.compile(r"Person \d+")
_STARTS_ELECTED = re.compile(rf"^{ELECTED}\b", re.I)
_TAG = re.compile(r"<[^>]+>")
_BLOCK = re.compile(r"(?is)<(script|style)\b.*?</\1>")
_ATTRIBUTE = re.compile(r"""[\w:-]+\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_COMMENT = re.compile(r"<!--(.*?)-->", re.S)
_ATTENDEE = re.compile(r"""<attendee\b[^>]*?\bname\s*=\s*"([^"]*)\"""")
_PDF_AUTHOR = re.compile(rb"/Author\s*\(([^)]*)\)|<dc:creator>.*?<rdf:li>([^<]*)</rdf:li>", re.S)


def tracked(root: Path = ROOT) -> list[Path]:
    """The files git tracks under the test folders (every file there, where git is not to be had)."""
    there = [folder for folder in FOLDERS if (root / folder).is_dir()]
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", *there], capture_output=True,
                             check=True).stdout.decode()
        names = [name for name in out.split("\0") if name]
    except (OSError, subprocess.CalledProcessError):
        names = [str(p.relative_to(root)) for folder in there for p in (root / folder).rglob("*") if p.is_file()]
    return [root / name for name in sorted(names) if "__pycache__" not in name]


def reviewed(path: Path = LIST) -> dict[str, dict[str, str]]:
    """The reviewed list: for each kind, each entry and its note. A line is ``kind: entry  # note``."""
    out: dict[str, dict[str, str]] = {kind: {} for kind in KINDS}
    if not path.is_file():
        return out
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        entry, _, note = line.partition("  #")
        kind, colon, name = entry.partition(":")
        if not colon or kind.strip() not in KINDS or not name.strip():
            raise ValueError(f"{path.name}, line {number}: write 'kind: name  # note', the kind one of {KINDS}")
        out[kind.strip()][tidy(name)] = note.strip()
    return out


def tidy(name: str) -> str:
    """A name as the list holds it: single spaces, straight apostrophes, no punctuation left on its ends."""
    return " ".join(name.replace("’", "'").split()).strip(" ,;:")


def _decode(raw: bytes) -> str | None:
    for encoding in ("utf-8", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return None


def _pdf(raw: bytes) -> tuple[str, list[str]]:
    """A PDF's text as the site reads it, and the authors its own details name."""
    from councils.sources import cmis, documents

    text = documents.pdf_text(raw)
    if len(text.strip()) < 200:      # one whose offsets the council's system got wrong (tests/test_cmis.py)
        text = cmis.pdf_text(raw)
    authors = [(a or b).decode("latin-1") for a, b in _PDF_AUTHOR.findall(raw)]
    return text, [a for a in authors if a.strip()]


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def read(path: Path) -> tuple[str, list[str], list[str]] | None:
    """What a file holds for the three rules: its text, the pieces that stand alone in it (lines, cells,
    attributes, recorded values), and the names a meetings system or a PDF records. None: it is not text."""
    raw = path.read_bytes()
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        text, authors = _pdf(raw)
        return text, text.splitlines(), authors
    if suffix not in TEXT:
        return None
    text = _decode(raw)
    if text is None:
        return None
    pieces: list[str] = []
    recorded: list[str] = []
    if suffix in (".html", ".xml"):
        recorded = [html.unescape(name) for name in _ATTENDEE.findall(text)]
        inner = html.unescape(text) if suffix == ".xml" else text      # a meeting's minutes are HTML inside the XML
        outside = [html.unescape(a or b) for source in {text, inner} for a, b in _ATTRIBUTE.findall(source)]
        outside += [html.unescape(c) for c in _COMMENT.findall(inner)]
        shown = html.unescape(_TAG.sub("\n", _BLOCK.sub("\n", _COMMENT.sub("\n", inner))))
        text = shown + "\n" + "\n".join(outside)
        pieces = shown.splitlines() + [v for v in outside if len(v) < 200]
    elif suffix in (".json", ".jsonl"):
        for line in ([text] if suffix == ".json" else text.splitlines()):
            try:
                pieces += [p for s in _strings(json.loads(line)) for p in s.splitlines()]
            except ValueError:
                pieces += line.splitlines()
        text = "\n".join(pieces)
    elif suffix in DATA:
        pieces = text.splitlines()
    return text, pieces, recorded


def names_in(path: Path) -> list[tuple[str, str]] | None:
    """(name, the rule that found it) for each name-shaped piece of a file, in order; None if it cannot be read."""
    held = read(path)
    if held is None:
        return None
    text, pieces, recorded = held
    out = []
    for a, b in redact.found(text, set()):
        # the rules read across a line's end in a list ("Professor Paul Crosby\nAngela Hadley"): each line's
        # part is a name of its own, and a lone word with no title is not name-shaped
        for part in text[a:b].splitlines():
            if len(part.split()) > 1:
                out.append((tidy(part), "the site's rules"))
    for piece in pieces:
        piece = " ".join(piece.split()).strip(" ,;:")
        if _STARTS_ELECTED.match(piece) or PLACEHOLDER.fullmatch(piece):
            continue
        # a list's entry can carry the member's place or post after the name: "Evans, Jo - (Some Council)"
        name = re.sub(r"\s+-\s+\(.*\)$|\s+\((?:Chair|Vice[- ]Chair|Convener)\)$", "", piece)
        if LISTED.fullmatch(name) and redact._is_person(name.replace(",", " ")):
            out.append((tidy(name), "a list"))
    for name in recorded:
        name = " ".join(name.split())
        if not _STARTS_ELECTED.match(name) and not PLACEHOLDER.fullmatch(name):
            out.append((tidy(re.sub(r"\s+-\s+\(.*\)$", "", name)), "a meeting's record"))
    return [(name, rule) for name, rule in out if name]


def known(name: str, listed: dict[str, dict[str, str]]) -> bool:
    """Whether a found name is on the list: itself, without its title or the letters after it, or as part of one
    listed name (its surname alone after a title, "Ms Rothwell"; its initial and surname, "M Rothwell")."""
    every = {**listed["councillor"], **listed["invented"], **listed["not-a-name"]}
    if name in every:
        return True
    # one word marked as not a name ("Agenda", "Committees") makes whatever holds it not a name
    plain = {entry.lower() for entry in listed["not-a-name"] if " " not in entry}
    if any(word.lower().removesuffix("'s") in plain for word in re.findall(r"[A-Za-z'-]+", name)):
        return True
    bare = tidy(re.sub(rf"^(?:{_TITLE} )+|{_LETTERS}$", "", name))
    if bare in every:
        return True
    words = [w.strip(".") for w in bare.replace(",", " ").split()]
    people = [n.replace(",", " ").split() for kind in ("councillor", "invented") for n in listed[kind]]
    for person in people:
        # each word the name has is the person's, in order; an initial stands for a word it begins
        at = 0
        for word in words:
            while at < len(person) and not (person[at] == word or (len(word) == 1 and person[at].startswith(word))):
                at += 1
            if at == len(person):
                break
            at += 1
        else:
            if words and len(words[-1]) > 1:
                return True
    return False


def problems(files: list[Path] | None = None, listed: dict[str, dict[str, str]] | None = None,
             root: Path = ROOT) -> list[tuple[str, str, str]]:
    """(file, name, how it was found) for each name that is not on the list, and each file that cannot be read
    and is not marked as unread."""
    listed = reviewed() if listed is None else listed
    out = []
    for path in tracked(root) if files is None else files:
        where = str(path.relative_to(root))
        found = names_in(path)
        if found is None:
            if not any(where.startswith(prefix) for prefix in listed["unread"]):
                out.append((where, "", "cannot be read as text, and is not under a folder marked unread"))
            continue
        seen = set()
        for name, rule in found:
            if name not in seen and not known(name, listed):
                out.append((where, name, rule))
            seen.add(name)
    return out


def main(argv: list[str]) -> int:
    if "--list" in argv:
        for path in tracked():
            found = names_in(path)
            for name, rule in sorted(set(found or [])):
                print(f"{path.relative_to(ROOT)}\t{name}\t{rule}")
        return 0
    found = problems()
    for where, name, rule in found:
        print(f"{where}: {name or '(the file)'} ({rule})")
    if found:
        print(f"\n{len(found)} name(s) in the tests that are not on the reviewed list. If it is a real person who is "
              "not a councillor, put an invented name in its place. Then add the name to scripts/fixture-names.txt "
              "as councillor, invented or not-a-name, with how you know.")
        return 1
    listed = reviewed()
    print(f"Every name found in the tests is on the reviewed list ({len(listed['councillor'])} councillors, "
          f"{len(listed['invented'])} invented, {len(listed['not-a-name'])} not names).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
