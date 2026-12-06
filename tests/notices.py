"""The privacy notices as the build makes them, for the tests that check their words.

``web/privacy.html`` and ``web/privacy-measurement.html`` take the six blocks every Where They Stand site shares from
the family kit's files in ``web/privacy`` (kit 2.9.0; docs/DECISIONS.md, 61): where a block goes the page has a line
such as ``<!--#include privacy/rights-->``, and the build puts the block's file in its place (``web/includes.ts``).
These tests don't run that build, so ``notice`` places the kit's blocks by the same rule, and
``tests/test_privacy_blocks.py`` checks that it leaves none unplaced; ``web/src/__tests__/privacy.test.ts`` runs the
build's own step over the same pages. The page's other includes (the head, the header, the footer) stay as lines.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
# the kit's folder of blocks: beside the pages, and not under web/public, so the build copies none of it
PRIVACY = WEB / "privacy"
# each notice, and the set of blocks it takes (privacy.json's two keys)
NOTICES = {"privacy.html": "plain", "privacy-measurement.html": "measurement"}
INCLUDE = re.compile(r"<!--#include (privacy/(?:measurement/)?[\w-]+)-->")
LINK = re.compile(r"\[([^\]]+)\]\([^)\s]+\)")


def notice(name: str) -> str:
    """A notice's page with the kit's blocks in place of their include lines, as the build leaves it."""
    page = (WEB / name).read_text(encoding="utf-8")
    return INCLUDE.sub(lambda m: (WEB / f"{m[1]}.html").read_text(encoding="utf-8"), page)


def blocks(name: str) -> dict[str, dict]:
    """The kit's blocks for a notice, from privacy.json: each a heading (but for the paragraph about Cloudflare),
    an id for the heading where it has one, and its paragraphs, with links written [words](address)."""
    return json.loads((PRIVACY / "privacy.json").read_text(encoding="utf-8"))[NOTICES[name]]


def words(paragraph: str) -> str:
    """A paragraph of privacy.json as a reader sees it: a link is its words."""
    return LINK.sub(r"\1", paragraph)


def text(page: str) -> str:
    """What a reader sees of a piece of HTML: no comments or tags, each run of space one space."""
    seen = re.sub(r"<!--.*?-->", " ", page, flags=re.S)
    seen = re.sub(r"<(script|style)\b.*?</\1>", " ", seen, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", seen)).split())
