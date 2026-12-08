"""The changes made for search engines in November 2026, set aside so the parity tests can compare the rest of each
page and answer exactly with what the site gave before (tests/golden/). Each change is asserted where it is made
(test_titles.py, test_pages.py); here it is only removed from both sides, and nothing else is.

1. A named vote has a label among its item's votes, a heading, a title and a description of its own
   (api/titles.py), and its page links to the other votes near it: the API gives the new fields, and the pages'
   titles, descriptions and structured data (now with breadcrumbs) differ. A council's description is shorter.
2. A council's page lists every named vote by year, and its budget and council tax votes.
3. A saved briefing's page always asks search engines not to list it, and the home page's structured data gives
   the charity's id.
4. A council's page lists the MPs whose seats overlap it, on Where MPs Stand (decision 31; the API gives ``mps``),
   and the home page lists the latest named votes (decision 32), both asserted in test_sisters.py and
   test_pages.py.
5. Wales's four corporate joint committees are listed (decision 38, 29 November 2026): the status gives how many
   there are and how many are covered, asserted in test_joint_committees.py.
6. Surrey's two new councils are listed (decision 39, 29 November 2026), so there are 384 councils, not 382, and
   two more not yet read; and a council to be replaced says so, with its successors (``ends``; Guildford's page in
   these scenarios), as a new one says what it takes over from. Asserted in test_joint_committees.py.
7. The family kit 2.5.0 (1 December 2026) writes ``og:site_name``, ``og:locale`` and ``twitter:card`` in every
   page's head, so the server no longer adds its own; and the charity as publisher is the kit's publisher.html, not
   the home page's structured data. Asserted in test_pages.py.
8. A council's page whose coverage is partial says so, with the share of its meetings read and why the rest weren't
   (the charity's plan of 7 December 2026, Batch 1, item 5). Asserted in test_pages.py.
9. A council's page gives its sections and each named vote an id, for links to them (the charity's plan of
   7 December 2026, Batch 4). Asserted in test_pages.py.
10. A council's page is titled "{Council}: councillors’ votes and decisions", its description leads with who is in
    overall control and its latest named vote, and its first section is "Recent decisions and named votes", with its
    latest meeting and its latest named votes, moved there from under "Named votes" (the research plan of
    8 December 2026, C1 and C2). Asserted in test_pages.py.
11. The councils page has a postcode box (C3). Asserted in test_pages.py.
12. A council's page in England gives the Local Government and Social Care Ombudsman's figures for it, year by year
    (the research plan of 8 December 2026, C5; decision 72; the API gives ``ombudsman``). Asserted in
    test_ombudsman.py."""

from __future__ import annotations

import re
from typing import Any

# what the API gives for a named vote that it didn't before
NEW_VOTE_KEYS = {"label", "n", "of", "derived", "heading", "title", "budget", "description", "siblings",
                 "same_meeting", "earlier", "later"}
JOINT_KEYS = ("joint_committees", "joint_committees_loaded")
_HEAD = re.compile(r'\s*<(?:title>[^<]*</title|meta name="(?:description|robots|twitter:card)"[^>]*|'
                   r'meta property="og:(?:title|description|site_name|locale)"[^>]*)>|\s*<script type="application/ld\+json">.*?</script>',
                   re.S)
_NEW_SECTIONS = re.compile(
    r"<h2>Budget and council tax votes, year by year</h2>.*?(?=<h2>Named votes)"
    r"|<p>The latest \d+, then every named vote by year\.</p>"
    r"|<h2>Every named vote, by year</h2>(?:<details.*?</details>)+"
    r"|<h2>Other named votes (?:on this item|at this meeting)</h2><ul[^>]*>.*?</ul>"
    r"|<nav class=\"vote-steps\".*?</nav>"
    r"|<section class=\"seats\".*?</section>"
    r"|<section class=\"ombudsman\".*?</section>"
    r"|<p class=\"wts-note\">Partial coverage[:.][^<]*</p>"
    r"|(?<=<div id=\"latest-votes\">)<section class=\"latest-votes\".*?</section>", re.S)


# C1 and C2 (item 10): the new first section, and where the latest named votes were before it
_RECENT_FIRST = re.compile(r'<section class="recent-first" aria-labelledby="recent">.*?</section>'
                           r'|<form class="find wts-panel" id="find".*?</form>', re.S)
_LATEST_BEFORE = re.compile(r"(<h2>Named votes \(\d+\)</h2>)(?:<p>The latest \d+, then every named vote by year\.</p>)?"
                            r"<ol>.*?</ol>|<h2>Named votes \(0\)</h2><p>No named votes were found in this council’s "
                            r"minutes\.</p>", re.S)

_IDS = re.compile(r'(?<=<h2) id="(?:control|members|named-votes|meetings|budget-votes|votes-by-year)"|(?<=<li) id="vote-[^"]*"')


def _vote(v: Any) -> Any:
    return {k: x for k, x in v.items() if k not in NEW_VOTE_KEYS} if isinstance(v, dict) else v


def comparable(entry: Any) -> Any:
    """One page or endpoint read (tests/golden/shared.py, ``page_read``), without what changed for search engines."""
    if not isinstance(entry, dict) or "case" not in entry:
        return entry
    entry = dict(entry)
    case, body = entry["case"], entry.get("json")
    if isinstance(body, dict) and case.startswith("/api/councils/") and "votes" in body:
        entry["json"] = {**{k: x for k, x in body.items() if k not in ("mps", "ends", "takes_over", "note", "ombudsman")},
                         "votes": [_vote(v) for v in body["votes"]]}
    elif isinstance(body, dict) and case.startswith("/api/votes/"):
        entry["json"] = _vote(body)
    elif isinstance(body, dict) and case.split(" ")[0] in ("/api/status", "/api/councils"):
        # the count of Wales's joint committees, in the status and the directory's totals; and their rows
        # (the directory's count of rows went from 402 to 406 with them: test_joint_committees.py asserts it)
        body = {k: x for k, x in body.items() if k not in JOINT_KEYS and (k != "rows" or case != "/api/councils")}
        if isinstance(body.get("totals"), dict):
            body["totals"] = {k: x for k, x in body["totals"].items() if k not in JOINT_KEYS}
        if isinstance(body.get("councils"), list):
            body["councils"] = [r for r in body["councils"]
                                if not (isinstance(r, dict) and (r.get("joint") or r.get("planned")))]
        entry["json"] = body
    if isinstance(entry.get("text"), str) and re.match(r"/(?:councils\b|votes/|b/|$)", case):
        text = _RECENT_FIRST.sub("", _IDS.sub("", entry["text"]))
        text = _LATEST_BEFORE.sub(lambda m: m.group(1) or "", text)
        entry["text"] = _NEW_SECTIONS.sub("", _HEAD.sub("", text))
    return entry


NEW_COUNCILS = 2        # East Surrey and West Surrey (decision 39), neither loaded in these scenarios


def _without_the_new_councils(entry: Any) -> Any:
    """What the site gives now, with its counts of councils as they were before the two new ones were listed."""
    if not isinstance(entry, dict) or "case" not in entry:
        return entry
    entry = dict(entry)
    case, body = entry["case"].split(" ")[0], entry.get("json")
    if isinstance(body, dict) and case in ("/api/status", "/api/councils"):
        body = dict(body)
        totals = dict(body["totals"]) if isinstance(body.get("totals"), dict) else body
        if isinstance(totals.get("councils"), int):
            totals["councils"] -= NEW_COUNCILS
        if isinstance(totals.get("coverage"), dict) and "not_yet" in totals["coverage"]:
            totals["coverage"] = {**totals["coverage"], "not_yet": totals["coverage"]["not_yet"] - NEW_COUNCILS}
        if totals is not body:
            body["totals"] = totals
        entry["json"] = body
    if isinstance(entry.get("text"), str):
        entry["text"] = re.sub(r"<p>This council (?:is to be|was) replaced on [^<]*(?:<a [^>]*>[^<]*</a>[^<]*)+</p>",
                               "", entry["text"])
        if case == "/":
            entry["text"] = re.sub(r"of the (\d+) councils in the UK",
                                   lambda m: f"of the {int(m.group(1)) - NEW_COUNCILS} councils in the UK",
                                   entry["text"])
    return entry


def set_aside(now: Any, golden: Any) -> tuple[Any, Any]:
    """Both sides, each page or answer without what changed for search engines (a list of reads, or a dict of them
    by case)."""
    def ours(x: Any) -> Any:
        return _without_the_new_councils(comparable(x))

    if isinstance(now, dict) and "case" not in now:
        return ({k: ours(v) for k, v in now.items()}, {k: comparable(v) for k, v in golden.items()})
    return [ours(x) for x in now], [comparable(x) for x in golden]
