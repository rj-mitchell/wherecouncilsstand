"""The postcode box on the councils page (the research plan of 8 December 2026, C3): the postcode is sent, from this
site's server, to the charity's postcode lookup (wheretheystand.uk/find, which asks postcodes.io), and the reader is
sent to the council or councils it names.

The lookup answers with a page, not data: the councils are read from its links to this site's council pages. The
site's own pages can't post a form to the lookup themselves, as the family's content security policy allows forms to
post only to the site that sent them (``form-action 'self'``). The postcode is never stored or logged, and is never
in an address: only the councils found are (``/councils?found=...``)."""

from __future__ import annotations

import re
import urllib.parse
import urllib.request

FIND = "https://wheretheystand.uk/find"
TIMEOUT = 8
# a UK postcode as people type it: "SW1A 1AA", "sw1a1aa", "M1 1AE"
POSTCODE = re.compile(r"^\s*([A-Za-z]{1,2}\d[A-Za-z\d]?)\s*(\d[A-Za-z]{2})\s*$")
# the lookup's links to this site's council pages, in the order it gives them (the district or unitary council first)
_COUNCIL_LINK = re.compile(r'href="https://wherecouncilsstand\.com/councils/([A-Z]\d{8}|[A-Z]{2,4}-[\w-]+)"')


def postcode(text: str) -> str | None:
    """A UK postcode in the lookup's form ("SW1A 1AA"), or None where what was typed isn't one."""
    m = POSTCODE.match(text or "")
    return f"{m.group(1)} {m.group(2)}".upper() if m else None


def councils(page: str) -> list[str]:
    """The councils the lookup's page links to, each once, in its order."""
    out: list[str] = []
    for gss in _COUNCIL_LINK.findall(page or ""):
        if gss not in out:
            out.append(gss)
    return out


def ask(code: str, timeout: float = TIMEOUT) -> list[str]:
    """Ask the lookup for a postcode's councils. An empty list where it finds none; ``OSError`` where it can't be
    asked."""
    body = urllib.parse.urlencode({"postcode": code}).encode()
    req = urllib.request.Request(FIND, data=body, method="POST", headers={
        "User-Agent": "WhereCouncilsStand", "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - a fixed https address
        return councils(resp.read(1_000_000).decode("utf-8", "replace"))
