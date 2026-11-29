"""Write the letters asking councils for permission to read their meetings sites (docs/DECISIONS.md, 2: sites that
forbid or refuse the crawler are asked, not worked around).

    uv run python scripts/outreach.py

writes one letter per council in outreach/<batch>/, which the owner sends by hand from the charity's email account
(outreach/README.md).

A letter starts with its To: and Subject: lines. Councils are added to LETTERS below with the address each publishes
for its democratic services team (or its general address, asking for it to be passed on, where it publishes none).
"""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BATCH = "2026-11"
SITE = "https://wherecouncilsstand.com"
SIGNATURE = "Where They Stand\nwheretheystanduk@gmail.com\n" + SITE
# The server's address is never committed (the repository is public, and Cloudflare keeps it hidden): letters
# carry this placeholder, and the address goes in only in the copy sent (outreach/README.md).
SERVER_ADDRESS = "[the server's IP address, as given in the letter sent]"
USER_AGENT = "Mozilla/5.0 (compatible; WhereCouncilsStand/0.1; +https://github.com/rj-mitchell/wherecouncilsstand)"

# gss: (address, greeting, passed on?) -- passed on: a general address, asked to forward the letter
LETTERS: dict[str, tuple[str, str, bool]] = {
    "E10000012": ("democratic.services@essex.gov.uk", "Democratic Services team", False),
    "E08000030": ("Democraticservices@walsall.gov.uk", "Democratic Services team", False),
    "S12000039": ("committee.admin@west-dunbarton.gov.uk", "Committee Services team", False),
    "E07000131": ("customer.services@harborough.gov.uk", "Democratic Services team", True),
    # Civica-hosted CMIS sites (*.cmis.uk.com, *.cmis-ni.org): addresses found 5 November 2026
    "E08000025": ("democratic.services@birmingham.gov.uk", "Democratic Services team", False),
    "E07000067": ("governance@braintree.gov.uk", "Governance and Members team", False),
    "E10000003": ("democraticservices365@cambridgeshire.gov.uk", "Democratic Services team", False),
    "E07000069": ("Democraticservices@castlepoint.gov.uk", "Democratic Services team", False),
    "E07000071": ("democratic.services@colchester.gov.uk", "Democratic Services team", False),
    "E08000027": ("dudleycouncilplus@dudley.gov.uk", "Democratic Services team", True),
    "E07000244": ("democraticservices@eastsuffolk.gov.uk", "Democratic Services team", False),
    "E07000119": ("democracy@fylde.gov.uk", "Democratic Services team", False),
    "E07000145": ("enquiries@great-yarmouth.gov.uk", "Democratic Services team", True),
    "N09000009": ("committees@midulstercouncil.org", "Democratic Services team", False),
    "S12000019": ("democratic.services@midlothian.gov.uk", "Democratic Services team", False),
    "E10000020": ("councillorsupport@norfolk.gov.uk", "Democratic Services team", False),
    "S12000021": ("committeeservices@north-ayrshire.gov.uk", "Committee Services team", False),
    "S12000050": ("committee@northlan.gov.uk", "Committee Services team", False),
    "S12000048": ("committee@pkc.gov.uk", "Committee Services team", False),
    "S12000038": ("democratic-services@renfrewshire.gov.uk", "Democratic Services team", False),
    # the page shows "democratic.services@", but its link goes to this address
    "E07000039": ("democraticservices@southderbyshire.gov.uk", "Democratic Services team", False),
    "S12000029": ("committees@southlanarkshire.gov.uk", "Committee Services team", False),
    "E07000196": ("info@sstaffs.gov.uk", "Democratic Services team", True),
    # Second batch: councils whose sites refuse the server, don't answer it, or (found from the server) forbid
    # crawling; addresses found 5 November 2026.
    "E07000177": ("democracy@cherwell-dc.gov.uk", "Democratic and Elections team", False),
    "E07000010": ("memberservices@fenland.gov.uk", "Member Services team", False),
    "E07000086": ("democratic.services@eastleigh.gov.uk", "Democratic Services team", False),
    "E07000220": ("contact.centre@rugby.gov.uk", "Democratic Services team", True),
    "E09000027": ("democratic.services@richmond.gov.uk", "Democratic Services team", False),
    # Wandsworth's democracy page links "email Committee Services" to this officer (the team serves Richmond too)
    "E09000032": ("peter.sass@richmondandwandsworth.gov.uk", "Committee Services team", False),
    "E06000015": ("committee@derby.gov.uk", "Democratic Services team", False),
    "E06000010": ("democratic.services@hullcc.gov.uk", "Democratic Services team", False),
    "E10000025": ("committeesdemocraticservices@oxfordshire.gov.uk", "Democratic Services team", False),
    "E08000029": ("connectcc@solihull.gov.uk", "Democratic Services team", True),
    "E07000195": ("democraticservices@newcastle-staffs.gov.uk", "Democratic Services team", False),
    "E06000035": ("democratic.services@medway.gov.uk", "Democratic Services team", False),
    "E07000106": ("democracy@canterbury.gov.uk", "Democratic Services team", False),
    # behind the "email the democratic services team" link on warrington.gov.uk/committees
    "E06000007": ("democraticservices@warrington.gov.uk", "Democratic Services team", False),
    # Third batch, 29 November 2026: the two councils still refusing the server that had no letter.
    # Surrey's is on surreycc.gov.uk's page on asking questions at cabinet and committee meetings. Southampton's is
    # as a search engine shows its committee pages: the site's bot check refused the pages themselves, so confirm
    # it before sending.
    "E10000030": ("democraticservices@surreycc.gov.uk", "Democratic Services team", False),
    "E06000045": ("democratic.services@southampton.gov.uk", "Democratic Services team", False),
}

# Councils that publish only named officers' addresses: written to by name (gss: address(es), greeting, why them)
NAMED: dict[str, tuple[str, str, str]] = {
    "E09000007": ("vicky.wemyss-cooke@camden.gov.uk, donna.alexander-morrison@camden.gov.uk",
                  "Vicky Wemyss-Cooke and Donna Alexander-Morrison",
                  "the council's deputation form names you as its Democratic Services contacts"),
    "E08000014": ("debbie.campbell@sefton.gov.uk", "Debbie Campbell",
                  "the council's committee pages name you as its Senior Democratic Services Officer"),
}

# Councils that publish no email address: a letter for post (gss: the address, one line to a line)
POST: dict[str, str] = {
    "W06000001": "Democratic Services\nIsle of Anglesey County Council\nCouncil Offices\nLlangefni\nLL77 7TW",
}

# A further paragraph for one council (gss: text), after the request
ALSO: dict[str, str] = {
    # East Surrey's shadow council meets on Surrey's site (the Surrey hub's list of its meetings, 29 November 2026)
    "E10000030": "Your site also publishes the meetings of the East Surrey Shadow Authority. With your agreement we "
                 "would read its full meetings in the same way, so that the new council's record begins with its "
                 "first meeting.\n",
}

SCOTLAND_NI = ("scotland", "northern_ireland")


def council_rows() -> dict[str, dict]:
    with open(ROOT / "data_static" / "councils.csv", newline="") as f:
        return {r["gss"]: r for r in csv.DictReader(f)}


def short_name(name: str) -> str:
    """"Essex County Council" -> "Essex"; "London Borough of Camden" -> "Camden"."""
    s = re.sub(r"^(?:The |London Borough of |Royal Borough of |City of )", "", name)
    s = re.sub(r"\s+(?:Metropolitan Borough|County Borough|Borough|District|County|City|Town)?\s*Council$", "", s)
    return s.strip() or name


def letter(row: dict, address: str, greeting: str, passed_on: bool, why_you: str = "", by_post: str = "") -> str:
    name, short, url = row["name"], short_name(row["name"]), row["modgov_url"]
    hosted = bool(re.search(r"\.cmis(?:-ni)?\.(?:uk\.com|org)\b", url))
    status, modgov = row["modgov_status"], row["system"] == "modgov"
    main = "full council and cabinet" if row["nation"] not in SCOTLAND_NI else "full council and its main policy committee"
    parts = []
    if passed_on:
        parts.append(f"Dear colleague,\n\nI couldn't find a direct address for {greeting.replace(' team', '')}, "
                     "so please could you pass this on to them? Thank you.\n")
    parts.append(f"Dear {greeting},\n")
    if why_you:
        parts.append(f"I'm writing to you because {why_you}. If this belongs with a colleague, please could you pass "
                     "it on? Thank you.\n")
    parts.append(
        f"I'm writing from Where Councils Stand ({SITE}), an independent public website that helps people find out "
        "what their council has discussed, decided and voted on. It reads the minutes councils already publish of "
        f"the meetings of {main}, from May 2018 onwards, and every point it makes links back to the council's own record. "
        "It is a project of Where They Stand, which is applying to register as a charity in England and Wales.\n")
    if status == "blocked":
        parts.append(
            f"Your committee site, {url}, refuses requests from our server: "
            + ("the web service Modern.gov provides for reading meetings (mgWebService.asmx) answers \"403 Forbidden\". "
               if modgov else "it answers \"403 Forbidden\". ")
            + f"This may be a firewall or bot-protection setting rather than a choice about this kind of use. We have "
            f"left {name} out rather than try to get round it. We would like to include {short}, so I'm writing to "
            f"ask whether you would be willing to let our server's requests through. It is at {SERVER_ADDRESS}, and "
            "identifies itself as \"WhereCouncilsStand\" (the full user agent is below). If you'd rather we read the "
            "published minutes some other way, I'd be glad to hear it.\n")
    elif status == "unreachable":
        parts.append(
            f"Your committee site, {url}, is public, but it doesn't answer requests from our server: the connection "
            "is refused, cut off or times out. This may be a firewall setting that turns away addresses in data centres. We "
            f"have left {name} out for now. We would like to include {short}, so I'm writing to ask whether you would "
            f"be willing to let our server's requests through. It is at {SERVER_ADDRESS}, and identifies itself as "
            "\"WhereCouncilsStand\" (the full user agent is below).\n")
    elif hosted:
        parts.append(
            f"Your committee site, {url}, is hosted for you by Civica, and its robots.txt file asks automated tools "
            f"not to read it (as on every committee site Civica hosts that we have looked at). We have respected that and left "
            f"{name} out, rather than work around it. We would like to include {short}, so I'm writing to ask "
            "whether you would be willing to do one of the following:\n\n"
            "1. ask Civica to let our crawler in, by adding these two lines at the top of the site's robots.txt "
            "(everyone else would still be kept out):\n\n"
            "   User-agent: WhereCouncilsStand\n   Allow: /\n\n"
            "2. or reply to confirm you are content for us to read the public meeting pages and published minutes, "
            "and we will ask Civica ourselves.\n")
    else:
        parts.append(
            f"Your committee site, {url}, has a robots.txt file asking automated tools not to read it. We have "
            f"respected that and left {name} out, rather than work around it. We would like to include {short}, so "
            "I'm writing to ask whether you would be willing to do one of the following:\n\n"
            "1. let our crawler in, by adding these two lines at the top of the site's robots.txt (everyone else "
            "would still be kept out):\n\n"
            "   User-agent: WhereCouncilsStand\n   Allow: /\n\n"
            "2. or reply to confirm you are content for us to read the public meeting pages and published minutes.\n")
    if row["gss"] in ALSO:
        parts.append(ALSO[row["gss"]])
    if modgov:
        reading = ("- Only what is public: Modern.gov's web service for the committees, meetings, attendance and "
                   f"minutes of {main}, and minutes published as documents.\n"
                   "- At most one request a second. Every response is kept once fetched, so nothing is read twice.\n"
                   "- The first load is a few hundred requests. After that, a daily check for new meetings, re-reading "
                   "only meetings from the last four months, because minutes can be corrected when they are approved.\n")
    else:
        reading = (f"- Only public pages: the committee and meeting pages, attendance, and the published minutes of {main}.\n"
                   "- At most one request a second, following any Crawl-delay you set. Every page is kept once "
                   "fetched, so nothing is read twice.\n"
                   "- The first load is roughly 1,000 pages over about half an hour. After that, a daily check for "
                   "new meetings, re-reading only meetings from the last four months, because minutes can be "
                   "corrected when they are approved.\n")
    parts.append(
        "How it would read your site:\n\n" + reading
        + f"- It identifies itself as: {USER_AGENT}\n"
        "- Names of people who aren't councillors are removed automatically. The rules miss some, and anyone named "
        "can ask for their name to be taken down.\n")
    parts.append(
        f"If you would rather we didn't, we will keep {short} out, and the site will say why it isn't included. "
        "I'm happy to answer any questions, or to change how it reads the site to suit you.\n")
    parts.append(f"Kind regards,\n\n{SIGNATURE}\n")
    subject = f"Permission to read {name}'s published minutes (Where Councils Stand)"
    if passed_on:
        subject = f"For Democratic Services: {subject[0].lower()}{subject[1:]}"
    if by_post:
        # a letter for post: the address and date at the top, replies asked for by email (it says so above)
        parts[-1] = (f"I would be grateful for a reply by email, to wheretheystanduk@gmail.com.\n\nKind regards,\n\n"
                     f"{SIGNATURE}\n")
        return f"{by_post}\n\n{date.today():%-d %B %Y}\n\nRe: {subject}\n\n" + "\n".join(parts)
    return f"To: {address}\nSubject: {subject}\n\n" + "\n".join(parts)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", short_name(name).lower()).strip("-")


def needs_asking(row: dict) -> bool:
    """A council still left out because its site refuses or doesn't answer the server. Since decision 21 (robots.txt
    isn't treated as a barrier, 6 November 2026), councils whose robots.txt forbids crawling are read, so they aren't
    asked: their letters were withdrawn unsent, and a council whose site answers again has none."""
    return row["modgov_status"] in ("blocked", "unreachable")


def main() -> None:
    rows = council_rows()
    out = ROOT / "outreach" / BATCH
    out.mkdir(parents=True, exist_ok=True)
    post = out / "post"          # letters for post, printed and signed
    post.mkdir(exist_ok=True)
    written = 0
    for folder, gss, write in (
            [(out, g, lambda r, a=a, g_=gr, p=p: letter(r, a, g_, p)) for g, (a, gr, p) in LETTERS.items()]
            + [(out, g, lambda r, a=a, g_=gr, w=w: letter(r, a, g_, False, w)) for g, (a, gr, w) in NAMED.items()]
            + [(post, g, lambda r, pa=pa: letter(r, "", "Democratic Services team", False, by_post=pa))
               for g, pa in POST.items()]):
        row = rows[gss]
        path = folder / f"{slug(row['name'])}.txt"
        if needs_asking(row):
            path.write_text(write(row))
            written += 1
        elif path.exists():
            path.unlink()        # read now: its letter is withdrawn (it stays in git history)
    print(f"{written} letters in {out.relative_to(ROOT)} (and {post.relative_to(ROOT)})")


if __name__ == "__main__":
    main()
