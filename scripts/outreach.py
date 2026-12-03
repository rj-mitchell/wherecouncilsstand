"""Write the letters asking councils for permission to read their meetings sites (docs/DECISIONS.md, 2: sites that
forbid or refuse the crawler are asked, not worked around).

    uv run python scripts/outreach.py

writes one letter per council in outreach/<batch>/, which the owner sends by hand from the charity's email account
(outreach/README.md).

A letter starts with its To: (and Cc:) and Subject: lines. Councils are added to the tables below with the address
each publishes for its democratic services team (or its general address, asking for it to be passed on, where it
publishes none, or a named officer's, where that is all it publishes). Three kinds of letter:

- a meetings site that refuses or doesn't answer the server (LETTERS, NAMED and POST; batch 2026-11);
- a Modern.gov site whose web service answers but whose minutes documents are refused (DOCUMENTS; batch 2026-12);
- a council's own website, where it publishes its minutes, that refuses the server (WEBSITES; batch 2026-12).

Letters to others than councils (a supplier, a question about named votes) are written by hand in the batch's folder;
this script leaves them alone.
"""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BATCH = "2026-11"           # the letters about meetings sites
NEW_BATCH = "2026-12"       # the letters about minutes documents and councils' own websites
SITE = "https://wherecouncilsstand.com"
# The charity's address, as the family's glossary gives it (family/GLOSSARY.md, "Contacts": the operations Gmail
# account is never named in a letter). Mail to it reaches the same inbox.
REPLY_TO = "admin@wheretheystand.uk"
SIGNATURE = f"Where They Stand\n{REPLY_TO}\n{SITE}"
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
    # crawling; addresses found 5 November 2026, and checked again on 3 December 2026 against the councils' own
    # pages where they answered (Cherwell, Rugby, Richmond, Wandsworth, Eastleigh, Solihull) and otherwise as a
    # search engine shows them.
    "E07000177": ("democracy@cherwell-dc.gov.uk", "Democratic and Elections team", False),
    "E07000010": ("memberservices@fenland.gov.uk", "Member Services team", False),
    "E07000086": ("democratic.services@eastleigh.gov.uk", "Democratic Services team", False),
    # on rugby.gov.uk's page on questions at council meetings (3 December 2026; the contact centre's before)
    "E07000220": ("democraticservices@rugby.gov.uk", "Democratic Services team", False),
    "E09000027": ("democratic.services@richmond.gov.uk", "Democratic Services team", False),
    # Wandsworth's page on its meetings (updated 14 September 2026) links "email Committee Services" to this
    # address (3 December 2026; an officer's before). The team serves Richmond too.
    "E09000032": ("wandsworth.democraticservices@richmondandwandsworth.gov.uk", "Committee Services team", False),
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
    # Surrey's is on surreycc.gov.uk's page on asking questions at cabinet and committee meetings (read again 3
    # December 2026). Southampton's is on its pages on having your say at meetings, as a search engine shows them:
    # its bot check refuses the pages themselves. The officer copied in (CC) is named with her address on its
    # agendas, read from its own site (Council, 24 September 2025; Cabinet, 27 January 2026).
    "E10000030": ("democraticservices@surreycc.gov.uk", "Democratic Services team", False),
    "E06000045": ("democratic.services@southampton.gov.uk", "Democratic Services team", False),
}

# Councils that publish only named officers' addresses: written to by name (gss: address(es), greeting, why them)
NAMED: dict[str, tuple[str, str, str]] = {
    "E09000007": ("vicky.wemyss-cooke@camden.gov.uk, donna.alexander-morrison@camden.gov.uk",
                  "Vicky Wemyss-Cooke and Donna Alexander-Morrison",
                  "the council's deputation form names you as its Democratic Services contacts"),
    "E08000014": ("debbie.campbell@sefton.gov.uk", "Debbie Campbell",
                  "the council's committee pages name you as its Democratic Services Manager"),
}

# Councils that publish no email address: a letter for post (gss: the address, one line to a line)
POST: dict[str, str] = {
    "W06000001": "Democratic Services\nIsle of Anglesey County Council\nCouncil Offices\nLlangefni\nLL77 7TW",
}

# Copied in (gss: address)
CC: dict[str, str] = {
    "E06000045": "judy.cordell@southampton.gov.uk",
}

# Modern.gov sites whose web service answers the server but whose minutes documents (mgConvert2PDF.aspx) are behind a
# browser check (docs/DATA.md; `councils gaps`, "refused"). gss: (address, greeting, why them -- "" for a team's
# address -- and the meetings whose minutes were refused in the server's report of 30 November 2026). Addresses
# found 3 December 2026.
DOCUMENTS: dict[str, tuple[str, str, str, int]] = {
    # the council's "find a councillor" page
    "E08000013": ("joannegriffiths@sthelens.gov.uk", "Joanne Griffiths",
                  "the council's website names you as its Democratic Services Manager", 154),
    # the council's pages for councillors and on questions at area committees, as a search engine shows them
    "E06000057": ("democraticservices@northumberland.gov.uk", "Democratic Services team", "", 87),
    # tameside.gov.uk's legal and democratic services contacts name him (3 December 2026); the address is the one
    # its agendas give
    "E08000008": ("robert.landon@tameside.gov.uk", "Robert Landon",
                  "the council's website names you as its Head of Democratic Services", 68),
    # hackney.gov.uk's page on agendas, reports, decisions and minutes, as a search engine shows it
    "E09000012": ("governance@hackney.gov.uk", "Governance Services team", "", 34),
    # the contact on bolton.gov.uk's councillor information page, for Democratic Services
    "E08000001": ("Vicky.Ridge@bolton.gov.uk", "Vicky Ridge",
                  "the council's councillor information page gives your address for Democratic Services", 25),
    # peterborough.gov.uk's page on petitions
    "E06000031": ("democratic.services@peterborough.gov.uk", "Democratic Services team", "", 24),
}

# Councils whose own websites, where their minutes are published, refuse the server (the survey from the server, 30
# November 2026: the charity's coverage plan; docs/research/own-websites-survey.csv). gss: (address, greeting, why
# them -- "" for a team's address). Addresses as a search engine shows the councils' pages, which refuse requests
# from a development machine too (3 December 2026).
WEBSITES: dict[str, tuple[str, str, str]] = {
    # the council's committee livestream page names her as the officer for Fife Council's meetings in 2026; the
    # address is the one its agendas give
    "S12000047": ("Emma.Whyte@fife.gov.uk", "Emma Whyte",
                  "the council's committee pages name you as the committee officer for meetings of Fife Council"),
    # the "Contact the Committee Services team" page
    "S12000011": ("linda.hutchison@eastrenfrewshire.gov.uk, jennifer.graham@eastrenfrewshire.gov.uk",
                  "Linda Hutchison and Jennifer Graham",
                  "the council's website names you as its Committee Services team"),
    # its agendas (Cabinet, November 2024)
    "S12000028": ("committee.services@south-ayrshire.gov.uk", "Committee Services team", ""),
    # its pages on special meetings of the council and on deputations
    "S12000030": ("democratic-services@stirling.gov.uk", "Democratic Services team", ""),
}

# A further paragraph for one council (gss: text), after the request
ALSO: dict[str, str] = {
    # Surrey is replaced on 1 April 2027 (data_static/successions.csv); East Surrey's shadow council meets on Surrey's
    # site, West Surrey's on Guildford's (the Surrey hub's list of meetings, read 3 December 2026)
    "E10000030": "This is more pressing than for most councils. Surrey County Council is to be replaced on 1 April "
                 "2027 by East Surrey Council and West Surrey Council, and we would like to read its record before "
                 "then, so that its meetings since 2018 stay on the site after the council has gone, linked to the "
                 "two councils that follow it. I would be very grateful for an answer in the next few weeks.\n\n"
                 "Your site also publishes the meetings of the East Surrey Shadow Authority, the shadow council for "
                 "East Surrey Council, whose next meetings are on 15 December 2026 and 13 January 2027. With your "
                 "agreement we would read its meetings in the same way, so that the new council's record begins "
                 "with its first meeting. (West Surrey's shadow council meets on Guildford's site, which we already "
                 "read.)\n",
    # docs/DATA.md, "Robots and refusals": the site accepted connections but never completed the secure handshake,
    # from the server as from elsewhere (7 November 2026)
    "E06000010": "When we last looked closely, on 7 November 2026, the site accepted connections but didn't complete "
                 "the secure (HTTPS) connection, from our server or from elsewhere. So it may be a fault in the "
                 "site's secure connection settings that other visitors meet too, rather than a setting about us.\n",
}

# A subject of its own for one council (gss: text)
SUBJECT: dict[str, str] = {
    "E10000030": "Permission to read Surrey County Council's and the East Surrey Shadow Authority's published minutes "
                 "(Where Councils Stand)",
}

SCOTLAND_NI = ("scotland", "northern_ireland")


def council_rows() -> dict[str, dict]:
    with open(ROOT / "data_static" / "councils.csv", newline="") as f:
        return {r["gss"]: r for r in csv.DictReader(f)}


def document_site_councils() -> set[str]:
    """The councils and authorities set up to be read from their own websites (data_static/document_sites.csv)."""
    with open(ROOT / "data_static" / "document_sites.csv", newline="") as f:
        return {r["gss"] for r in csv.DictReader(f)}


def short_name(name: str) -> str:
    """"Essex County Council" -> "Essex"; "London Borough of Camden" -> "Camden"."""
    s = re.sub(r"^(?:The |London Borough of |Royal Borough of |City of )", "", name)
    s = re.sub(r"\s+(?:Metropolitan Borough|County Borough|Borough|District|County|City|Town)?\s*Council$", "", s)
    return s.strip() or name


def letter(row: dict, address: str, greeting: str, passed_on: bool, why_you: str = "", by_post: str = "",
           kind: str = "site", refused: int = 0, cc: str = "") -> str:
    """A letter to one council. kind: "site" (its meetings site refuses or doesn't answer the server, as its
    registry status says), "documents" (its minutes documents are refused; `refused` meetings are missing them) or
    "website" (its own website, where its minutes are published, refuses the server)."""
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
        "It is a Where They Stand project, and Where They Stand is applying to register as a charity in England and "
        "Wales.\n")
    let_through = (f"It is at {SERVER_ADDRESS}, and identifies itself as \"WhereCouncilsStand\" (the full user agent is "
                   "below).")
    if kind == "documents":
        civica = bool(re.search(r"\.moderngov\.co\.uk\b", url))
        parts.append(
            f"We already read {name}'s meetings from your committee site, {url}, through the web service Modern.gov "
            "provides for reading meetings (mgWebService.asmx), which answers our server. But where the minutes of a "
            "meeting are published only as a document, the document's link (mgConvert2PDF.aspx) refuses our server, "
            "answering with a browser check or an error that an automated reader can't get past. When we last "
            "counted, on 30 November 2026, "
            f"that left the minutes of {refused} of these meetings unread. This may be a bot-protection setting "
            "rather than a choice about this kind of use, and we have not tried to get round it."
            + (" Your site is hosted for you by Civica, so the setting may be one Civica would change at your "
               "request." if civica else "")
            + " I'm writing to ask whether you would be willing to let our server's requests for the published "
            f"minutes through. {let_through} If you'd rather we read the published minutes some other way, I'd be "
            "glad to hear it.\n")
    elif kind == "website":
        parts.append(
            f"Your website, {row['website']}, refuses requests from our server: it answers \"403 Forbidden\". Your "
            "committee papers and minutes are published on its pages, so we can't read them, and we have left "
            f"{name} out rather than try to get round it. This may be a firewall or bot-protection setting rather "
            f"than a choice about this kind of use. We would like to include {short}, so I'm writing to ask whether "
            f"you would be willing to let our server's requests through. {let_through} If the minutes are also "
            "published somewhere else, such as a feed or a list of documents, I'd be glad to hear of it.\n\n"
            "Once we can read the pages, we will need to set our reader up for their layout, so it may be a few "
            f"weeks after your answer before {short} appears on the site.\n")
    elif status == "blocked":
        parts.append(
            f"Your committee site, {url}, refuses requests from our server: "
            + ("the web service Modern.gov provides for reading meetings (mgWebService.asmx) answers \"403 Forbidden\". "
               if modgov else "it answers \"403 Forbidden\". ")
            + f"This may be a firewall or bot-protection setting rather than a choice about this kind of use. We have "
            f"left {name} out rather than try to get round it. We would like to include {short}, so I'm writing to "
            f"ask whether you would be willing to let our server's requests through. {let_through} If you'd rather "
            "we read the published minutes some other way, I'd be glad to hear it.\n")
    elif status == "unreachable":
        parts.append(
            f"Your committee site, {url}, is public, but it doesn't answer requests from our server: the connection "
            "is refused, cut off or times out. This may be a firewall setting that turns away addresses in data centres. We "
            f"have left {name} out for now. We would like to include {short}, so I'm writing to ask whether you would "
            f"be willing to let our server's requests through. {let_through}\n")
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
    if kind == "documents":
        reading = (f"- Only the minutes documents your meetings' pages already link to, for meetings of {main} whose "
                   "minutes the web service doesn't give as text.\n"
                   "- At most one request a second. Every document is kept once fetched, so nothing is read twice.\n"
                   f"- The first load is about {refused} documents. After that, only new minutes, as they are "
                   "published.\n")
    elif kind == "website":
        reading = (f"- Only public pages: the pages that list the meetings of {main}, and the minutes published "
                   "from them.\n"
                   "- At most one request a second, following any Crawl-delay you set. Every page and document is "
                   "kept once fetched, so nothing is read twice.\n"
                   "- The first load is a few hundred requests. After that, a daily check for new meetings, "
                   "re-reading only meetings from the last four months, because minutes can be corrected when they "
                   "are approved.\n")
    elif modgov:
        reading = ("- Only what is public: Modern.gov's web service for the committees, meetings, attendance and "
                   f"minutes of {main}, the decisions it publishes for a meeting that has no minutes, and minutes "
                   "published as documents.\n"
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
    if kind == "documents":
        parts.append("If you would rather we didn't, we will leave these minutes out, and the site will say why they are "
                     "missing. I'm happy to answer any questions, or to change how it reads the site to suit you.\n")
    else:
        parts.append(
            f"If you would rather we didn't, we will keep {short} out, and the site will say why it isn't included. "
            "I'm happy to answer any questions, or to change how it reads the site to suit you.\n")
    parts.append(f"Kind regards,\n\n{SIGNATURE}\n")
    if row["gss"] in SUBJECT:
        subject = SUBJECT[row["gss"]]
    elif kind == "documents":
        subject = f"Permission to read the minutes documents on {name}'s committee site (Where Councils Stand)"
    else:
        subject = f"Permission to read {name}'s published minutes (Where Councils Stand)"
    if passed_on:
        subject = f"For Democratic Services: {subject[0].lower()}{subject[1:]}"
    if by_post:
        # a letter for post: the address and date at the top, replies asked for by email (it says so above)
        parts[-1] = (f"I would be grateful for a reply by email, to {REPLY_TO}.\n\nKind regards,\n\n{SIGNATURE}\n")
        return f"{by_post}\n\n{date.today():%-d %B %Y}\n\nRe: {subject}\n\n" + "\n".join(parts)
    head = f"To: {address}\n" + (f"Cc: {cc}\n" if cc else "") + f"Subject: {subject}\n\n"
    return head + "\n".join(parts)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", short_name(name).lower()).strip("-")


def needs_asking(row: dict) -> bool:
    """A council still left out because its site refuses or doesn't answer the server. Since decision 21 (robots.txt
    isn't treated as a barrier, 6 November 2026), councils whose robots.txt forbids crawling are read, so they aren't
    asked: their letters were withdrawn unsent, and a council whose site answers again has none."""
    return row["modgov_status"] in ("blocked", "unreachable")


def needs_documents(row: dict) -> bool:
    """A council read through Modern.gov's web service, whose minutes documents are the only thing refused."""
    return row["modgov_status"] == "ok" and row["system"] == "modgov"


def needs_website(row: dict, set_up: set[str]) -> bool:
    """A council with no reader for its meetings that isn't yet set up to be read from its own website: once it is
    (data_static/document_sites.csv), its website has answered, and its letter is withdrawn."""
    return row["modgov_status"] == "none" and row["gss"] not in set_up


def main() -> None:
    rows = council_rows()
    set_up = document_site_councils()
    out = ROOT / "outreach" / BATCH
    out.mkdir(parents=True, exist_ok=True)
    post = out / "post"          # letters for post, printed and signed
    post.mkdir(exist_ok=True)
    new = ROOT / "outreach" / NEW_BATCH
    new.mkdir(parents=True, exist_ok=True)
    written = 0
    for folder, gss, needed, write in (
            [(out, g, needs_asking, lambda r, a=a, g_=gr, p=p: letter(r, a, g_, p, cc=CC.get(r["gss"], "")))
             for g, (a, gr, p) in LETTERS.items()]
            + [(out, g, needs_asking, lambda r, a=a, g_=gr, w=w: letter(r, a, g_, False, w, cc=CC.get(r["gss"], "")))
               for g, (a, gr, w) in NAMED.items()]
            + [(post, g, needs_asking, lambda r, pa=pa: letter(r, "", "Democratic Services team", False, by_post=pa))
               for g, pa in POST.items()]
            + [(new, g, needs_documents,
                lambda r, a=a, g_=gr, w=w, n=n: letter(r, a, g_, False, w, kind="documents", refused=n))
               for g, (a, gr, w, n) in DOCUMENTS.items()]
            + [(new, g, lambda r: needs_website(r, set_up),
                lambda r, a=a, g_=gr, w=w: letter(r, a, g_, False, w, kind="website"))
               for g, (a, gr, w) in WEBSITES.items()]):
        row = rows[gss]
        path = folder / f"{slug(row['name'])}.txt"
        if needed(row):
            path.write_text(write(row))
            written += 1
        elif path.exists():
            path.unlink()        # read now: its letter is withdrawn (it stays in git history)
    print(f"{written} letters in {out.relative_to(ROOT)} (and {post.relative_to(ROOT)}) and {new.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
