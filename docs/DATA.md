# Data

Where the site's data comes from, how each kind of meetings site is read, and what was found in reading them.

## Councils: `data_static/councils.csv`

Built by `scripts/build_councils.py` from:

- England: MHCLG's [local-authority register](https://www.planning.data.gov.uk/dataset/local-authority) on
  planning.data.gov.uk (Open Government Licence): current entries, with each council's type, GSS code and region.
  Combined authorities and the Greater London Authority are left out: strategic authorities are listed by hand (below,
  "Strategic authorities"). 317 councils.
  The register still gives Barnsley and Sheffield the GSS codes ONS replaced on 1 April 2019, when the boundary
  between them moved (E08000016, E08000019); `build_councils.py` uses the current ones (E08000038, E08000039), as ONS
  and the Regulator of Social Housing do (`SUPERSEDED`). `scripts/recode_councils.py` moves a data folder stored
  under the old codes to the current ones.
- Wales: the 22 unitary authorities from mySociety's [MapIt](https://mapit.mysociety.org/).
- Scotland and Northern Ireland: Scotland's 32 councils (MapIt's unitary authorities) and Northern Ireland's 11
  district councils (MapIt's local government districts). Their websites and meetings systems were found by research,
  November 2026: Modern.gov at 9 (Aberdeen City, Aberdeenshire, Argyll and Bute, City of Edinburgh, Dumfries and
  Galloway, East Dunbartonshire, Scottish Borders, Belfast, and Derry City and Strabane), CMIS at 8, CoINS at 4
  (Falkirk, Glasgow, Shetland, West Lothian), Public Minutes at 2 (Armagh City, Banbridge and Craigavon; Fermanagh
  and Omagh), and the council's own pages at 20.
- Modern.gov sites: [Local Democracy UK](https://www.local-democracy.uk/data)'s council list (CC BY 4.0), then a
  probe of the usual host names (`democracy.`, `moderngov.`, `modgov.`, `committees.` …) on each remaining council's
  own domain.

Each site was checked with one `GetCommittees` request on 24 October 2026, again from the live server (which is in
the UK) on 4 November, and the councils with no site found were researched on 5 November:

| | Answered | Blocked automated requests | Unreachable | No Modern.gov site found |
|---|---|---|---|---|
| England (318) | 251 | 13 | 16 | 38 |
| Wales (22) | 20 | 0 | 1 | 1 |
| Scotland (32) | 7 | 0 | 0 | 25 |
| Northern Ireland (11) | 1 | 0 | 1 | 9 |

On 29 November 2026 the 16 councils marked blocked or unreachable that the live server had nonetheless loaded,
and was keeping up to date, were marked as answering (Boston, Derry City and Strabane, East Lindsey, Elmbridge,
Ipswich, Knowsley, Newham, North Kesteven, North Yorkshire, Plymouth, South Hams, South Holland, Tonbridge and
Malling, Torridge, West Devon and West Lindsey): the marks were from another network. That left 10 blocked and 7
unreachable, none of them loaded. The same day Moray's meetings were found on a CMIS site
(`moray.cmis.uk.com/moray`, linked from its website) and read by `sources/cmis.py` as it is; South Tyneside's CMIS
address in the registry (`portal.southtyneside.info/cmis5`) answered "not found", so it stays unread until its
meetings are found again; and Southwark's full council, which its site retitled on 18 November 2026 ("Council
Assembly (till 18 November 2026; meetings after that known as "Full Council")"), was named again in
`committees.csv`, having dropped out of the record at the next weekly look at its committees.

"Blocked" and "unreachable" sites may work from another network or later: many refuse connections from cloud
networks, and some from outside the UK ("Connection denied by Geolocation"), but answer the server. A firewall's or
bot check's page, or a Cloudflare timeout, counts as blocked or unreachable, not as no site. Sites that refuse the
crawler are asked, not worked around (decision 2).

Councils without Modern.gov use CMIS or CoINS, which are read (below), or Public Minutes, Jadu's meetings module,
SharePoint or their own pages, each of which would need a reader of its own.

## Meetings: Modern.gov's web service

Every Modern.gov site has an ASP.NET web service at `/mgWebService.asmx`. It's undocumented. Its operations are
listed at that address, and its WSDL is at `?WSDL`. It needs no key. Dates are day/month/year.

| Operation | Used for |
|---|---|
| `GetCommittees` | All committees, with expired and deleted flags |
| `GetMeetings?lCommitteeId=&sFromDate=&sToDate=` | A committee's meetings in a date range |
| `GetMeeting?lMeetingId=` | The whole meeting: agenda items with **the minutes of each item as HTML** (`minutesnonemptyhtmlbody`), decision, call-in and restricted flags, declaration counts, linked documents, and **attendees with role, attendance and party on the date** (`politicalparty`), and ward |

Other operations exist (`GetCouncillorsByWard`, `GetElectionResults`, `GetWebCastMeetings` and more) but aren't used
yet.

What was found:

- Party is recorded as at the meeting. A councillor who changed party shows the old party at earlier meetings.
  Councils also relabel parties over time ("LAB", then "Labour"), so labels are mapped to codes
  (`parse/parties.py`).
- Attendance lists can be incomplete for older meetings. Some councillors who left the council are missing from
  older meetings' lists even though the minutes name them in votes. Names are matched to the meeting's attendance
  first, then to anyone recorded at the council's meetings within a year either side.
- Some sites serve two councils that share services (Babergh and Mid Suffolk; Broadland and South Norfolk; Adur
  and Worthing; Lewes and Eastbourne). Each committee's title starts with its council's name. High Peak and
  Staffordshire Moorlands share one site under two host names, with titles such as "Council (HPBC)" and an
  unprefixed "Cabinet" and "The Executive". Which is whose is set in `data_static/committees.csv`, from the wards of
  the members who attend. Councils sharing a site were found by comparing their committee lists.
- Successor councils can host their predecessors' committees. Westmorland and Furness's site still holds
  Cumbria County Council's and Barrow Borough Council's committees, with their names as a prefix.
- Some councils split full council into several committees in Modern.gov, for example Lewisham's
  "Full Council - Council questions".
- Servers can be slow. `GetMeeting` took 7–24 seconds on some councils' servers, which is why the pilot loads
  councils side by side.
- A meeting's minutes are attached to the next meeting's agenda, at the item that approves them. Where a council
  publishes minutes only as a document, that's where they're found (`sources/documents.py`). Documents come from
  `mgConvert2PDF.aspx?ID=…`, which many sites, especially Civica-hosted `*.moderngov.co.uk` ones, put behind a
  browser check that refuses automated requests, although the web service itself answers. A document that is a
  scan is read by OCR ("Scanned minutes", below).
- Which document is which meeting's minutes (`documents.choose`, used by every reader that reads documents), as
  found on 15 December 2026:
  - Six figures in a document's title are read as day, month, year ("011123"), but some councils write year,
    month, day ("260604 P&R Final": East Dunbartonshire, North Ayrshire, Norfolk). Where both readings are real
    days, the one taken is the latest day on or before the meeting whose agenda or page carries the document:
    minutes are always approved after the meeting they record.
  - Scottish councils call one meeting's minutes a "Minute" ("Minute of Council Meeting, 25 June 2026", "MINUTE FOR
    APPROVAL"). An agenda item titled so is a minutes item, like "Minutes". The word alone counts only before "of"
    or "for", so a minute's silence is never taken for minutes.
  - A "Minute Volume" on a CMIS council meeting's page is the other committees' minutes, bound together for the
    council to note. It is never that meeting's own minutes, though it carries the meeting's date.
  - Some councils attach a meeting's own minutes to its own agenda, at a last item "Minutes of this Meeting"
    (Ashford). That document is the meeting's own minutes, unless its title names another day, and it is never
    offered to the meeting before.
  - Added 15 December 2026 (Portsmouth, Lichfield, Rochford, the City of London; minutes for over 130 more of
    their meetings in trials, and some wrong choices put right):
    - More wordings are minutes items: "To agree the public minutes of ... held on <date>", "To approve as a correct
      record the Minutes of ...", and "Record of Previous Decision Meeting - <date>" (Portsmouth's Cabinet). So are
      items titled by a day alone ("12 December 2025") under a heading "Minutes" with no document of its own (the
      City of London's Court of Common Council).
    - A meeting that wasn't held (its status cancelled, postponed or "moved to" another day) is given no minutes and
      isn't counted between two meetings, so the next meeting's minutes of "the previous meeting" go to the last
      meeting held.
    - The previous meeting's minutes, by month. At the next meeting's item approving "the minutes of the previous
      (or last) meeting", a document whose title gives no day is this meeting's if it names this meeting's month
      (and year, where given), the meeting is the committee's only one that month, and it is the only such
      document there ("December Council Minutes": Lichfield). One naming no month is taken only from the very next
      meeting, as the one document at that item. Other committees' minutes, and confidential or exempt minutes, are
      never taken.
    - Own minutes among a meeting's papers. A document on a meeting's own agenda titled as minutes and dated with
      that day and no other is its own minutes, where the agenda has no minutes item and no other meeting read
      fell on that day (Rochford's older meetings carry every paper at one item, "Papers"). Agendas, packs,
      reports, numbered papers and "last" or "previous" minutes are never taken so.
    - Papers aren't minutes. A document titled as a report, appendix, amendment, proposition, motion, agenda, pack,
      presentation, question or petition is never taken unless its title also says minutes or record. One found
      only by the date in its item's title must say it is minutes, or carry the item's own title (Portsmouth's
      council agendas carry the reports of the meeting whose minutes they approve).
    - A mistyped year. Where the item gives this meeting's day and the document the same day and month of another
      year, the document is taken ("P&R Public DRAFT Mins 18.01.23" for 18 January 2024: the City of London).
    - Two meetings in one day. Where a committee met twice that day, only a document dated with the day is taken,
      and only if it is the one so dated. A document carrying the meeting's own date is looked for up to eight
      meetings ahead (the rest at the next three).
  - Added later on 15 December 2026 (Kirklees, South Gloucestershire, Edinburgh, Torfaen, Bristol):
    - More minutes items. "Minute" followed straight away by a date is one ("Minute - 28 August 2025": Edinburgh).
      So is an approval naming the body in up to two words ("Confirmation of Cabinet minutes - 08/09/2020":
      Torfaen), but never exempt, confidential, restricted or private minutes. An item that starts with the
      committee's own name ("City of Edinburgh Council - Minute of 12 March 2020") is read without the name;
      another body's ("Culture and Communities Committee - Minute of ...") is not.
    - Withdrawn meetings. A meeting whose status says "Withdrawn" (South Gloucestershire's reserve budget meetings)
      or the Welsh "Gohiriwyd" (postponed: Torfaen) wasn't held, like a cancelled one, and is counted as
      "cancelled, postponed or withdrawn".
    - A day without a year. In a minutes document's title, a day and month with no year ("Full Council 8 Sep Draft
      Minutes": Bristol; "16 October Minutes": Kirklees) is read as the latest such day on or before the meeting
      whose agenda carries it, as CMIS titles are read. Such a document is never taken as an undated one, and the
      rule isn't used where the committee met twice that day.
    - Full council meetings under other committees. Where a full council meeting finds no minutes among its own
      committee's next meetings, the council's next three full council meetings held, under any committee, are
      searched (Kirklees's annual and extraordinary councils). Only a document dated that day is taken, at an item
      naming no other body (cabinet, committee, authority, board and the like), and never a paper or confidential
      minutes. It is taken only if it is the one such document, and only if no other meeting read fell that day.
    - No undated document across another council meeting. Where a full council meeting under another committee
      came between a meeting and its committee's next one, no document that gives no day is taken for it: the
      minutes meant may be that other meeting's.
- A committee whose meetings can't be listed (East Hampshire's council meetings, once, November 2026) is tried
  again; if it fails twice, nothing is stored for the council, so the next load or update tries again, rather than
  storing it with a committee missing.
- A meeting record without a readable date (six councils, November 2026) takes the date the committee's list of
  meetings gave; one with no date at all is skipped and counted as failed, rather than stopping the council.
- Certificates. Some councils' servers leave out the intermediate certificate linking theirs to a trusted root
  (Newham, Plymouth, Boston, East Lindsey, South Holland, Torridge, November 2026). Browsers fetch it from the
  address in the site's certificate, and so does `sources/tls.py`, once, when a connection fails for that reason;
  the chain must still end at a trusted root and the name must still match.
- Minutes can change until approved at the next meeting, so meetings newer than 120 days are fetched again
  (`refetch_days`).

## Strategic authorities (decisions 17 to 20)

England's strategic authorities are listed by hand, beside the councils, in
**`data_static/strategic_authorities.csv`** (20 on 6 November 2026), from the research note
[`research/strategic-authorities.md`](research/strategic-authorities.md): each with its ONS `E47` code (or a
provisional key, `SA-CUMBRIA` and so on, for the four created in 2026, until ONS publishes one; the GLA keeps
London's region code, `E12000007`), its statutory kind and category under the 2026 Act, when it was created, the
regions it spans (Greater Lincolnshire spans two; it is filed under the East Midlands, where most of its people
live), its meetings site and status, and, where the status alone doesn't say why it isn't covered, the reason.
`build_councils.py` leaves combined authorities and the GLA out of `councils.csv`; this file is checked by hand each
quarter against legislation.gov.uk.

- `data_static/authority_councils.csv`: each authority's constituent councils (and non-constituent councils where
  confirmed: York on West Yorkshire's board), with from and to dates where a council joined or left after the
  authority was created. In a two-tier area the county is the constituent council, except in Cambridgeshire and
  Peterborough, whose districts are constituent too.
- `data_static/mayors.csv`: each mayor, the party they were elected for, and from the day of their election to the
  day they left office (from Wikipedia's list of metro mayors, as of June 2026, and the research note; the dates
  before 2024 should be checked against the authorities' own records). Between two mayors (Greater Manchester, 18 June
  to 30 July 2026) there is none.
- Committees (decision 18): each authority's board, overview and scrutiny committees and any committee of the mayor's
  decisions are named in `committees.csv`, with the reason, and checked against their committee lists as their web
  services gave them on 6 November 2026 (`tests/fixtures/modgov/`), or, for the four read from their own websites, as
  those sites list them ("Meetings: authorities' own websites", below). None of the 13 Modern.gov committee lists
  checked then had the mayor's decisions as a live committee: West Midlands' "Mayoral Decision" is marked deleted, so
  nothing is read from it unless it returns. Lancashire's are on Lancashire County Council's site, so only the
  committees named are taken, and the county's own are unaffected.
- Members (decision 20, `authority.py`): Modern.gov's attendance for an authority names the body each member
  represents ("Bradford Council", "Tameside MBC"), which is matched to the council. Each member is the mayor, a
  constituent or non-constituent member, a substitute, a co-opted member, or an appointed member who isn't a
  councillor (named nowhere: name and member id dropped, and removed from the minutes). A councillor's party on the date
  is their home council's record where the site has it (first initial and surname, one match within a year), otherwise
  the authority's; `party_source` says which.
- The GLA's members (decision 20): every member listed at its meetings, other than the Mayor, is an elected London
  Assembly member (`assembly_member`), named, with the GLA's record of their party. Names drop the letters after them
  and a peer's designation ("Hina Bokhari OBE AM" -> "Hina Bokhari", "Baron Duvall of Woolwich, in the Royal Borough
  of Greenwich AM" -> "Lord Duvall", as the minutes write him), and the vote reader ignores "AM", so recorded votes
  ("For the amendment: Hina Bokhari OBE AM, ...") are read by name: a trial of November 2025 to February 2026 read
  20 meetings and 11 named votes, every name matched. Constituency codes aren't kept ("E&H" is two constituencies).
- Control (decision 19): the mayor's party on the date, as `MAYOR:LAB`, or `SA:NONE` (no single party) with no
  mayor, never a council's party in overall control.
- What was seen (two meetings, 6 November 2026): West Yorkshire's board minutes are in the web service, with votes
  as counts ("For: 8 Against: 0 Abstentions: 2") and no names; Greater Manchester's are published only as a document
  on the next agenda, and its attendance wasn't updated after the meeting (everyone "Expected"). Expect few named votes:
  the one the law requires is on a mayor's budget when it is challenged.

## Authorities agreed but not yet created (decision 39)

A strategic authority that has been agreed but has no order creating it is listed in `strategic_authorities.csv`
with the category `agreed`, the status `none`, no creation date, and a reason giving what is known and when it is
expected, each with its date: Greater Essex, and Norfolk and Suffolk (from the research note of 6 November 2026).
Its councils are in `authority_councils.csv`, as agreed, and its seats are theirs. It is counted with none of
England's strategic authorities, and its councils' pages don't say they are part of it. When the order is made:
give it its creation date and its statutory category, its meetings site and status, and its committees in
`committees.csv`.

## New councils and councils being replaced (decision 39)

`data_static/councils_extra.csv` holds councils created since the registers behind `councils.csv` were last built,
kept by hand so that `scripts/build_councils.py` doesn't drop them: East Surrey Council and West Surrey Council,
each with a provisional key (`NEW-EAST-SURREY`, `NEW-WEST-SURREY`) until ONS gives it a code, the council whose
meetings site publishes its meetings (`host`), and a dated note. `data_static/successions.csv` gives each council
being replaced, the day, and its successors.

Found on 29 November 2026, from the Surrey hub's lists of the shadow councils' meetings
(`surreylgrhub.gov.uk`): each shadow council's committees are spread over its districts' Modern.gov sites. West
Surrey's full meetings are on Guildford's ("West Surrey Shadow Authority", five from 21 May 2026), its executive's
on Woking's, and its other committees on Waverley's, Surrey Heath's, Runnymede's and Spelthorne's. East Surrey's
full meetings are on Surrey County Council's, its executive's on Elmbridge's, and others on Epsom and Ewell's,
Reigate and Banstead's and Mole Valley's pages.

A shadow council on another council's site is a guest there: it takes only the committees `committees.csv` names
for it, and its host's own committees are untouched (`registry.site_sharers`, `committees.kind`). A body has one
meetings site, so only the full meetings are read. In a trial, West Surrey's five meetings loaded with 90 members
at each, their parties as Guildford's site records them, and two named votes with all 168 names matched.

## Wales's corporate joint committees (decision 38)

The four are listed in `strategic_authorities.csv` with the kind `corporate_joint_committee`, the region `wales`
(which makes their nation Wales) and a provisional key, and their councils in `authority_councils.csv`: every one of
Wales's 22 councils is a constituent of exactly one. Their seats in `council_constituencies.csv` are their councils'
seats, with the wards added up. They were found on 29 November 2026 by asking each Welsh council's web service for
its committees (`tests/fixtures/modgov/gwynedd_committees.xml` and the other three hosts', trimmed):

| Committee | Read from | Its own meetings | Overview and scrutiny |
|---|---|---|---|
| North Wales | Gwynedd's site | "North Wales Corporate Joint Committee": 36 meetings from 14 January 2022 | "North Wales CJC Joint Overview and Scrutiny Committee": none listed yet |
| Mid Wales | Powys's site | "CJC - Mid Wales Corporate Joint Committee": 21 from 25 January 2022 | "CJC - Overview and Scrutiny Sub-Committee": 4 from 5 December 2023 |
| South West Wales | Neath Port Talbot's site | "South West Wales Corporate Joint Committee": 43 from 13 January 2022 | its "Overview and Scrutiny Sub-Committee": 31 from 23 September 2022 |
| South East Wales | Rhondda Cynon Taf's site | Not on a council's site (Blaenau Gwent's lists one meeting, of 31 January 2022); not read yet | "CJC Joint Overview and Scrutiny Committee": 12 from 22 July 2024 |

What was found:

- The minutes are in the web service, item by item, as for an English authority, and the attendance names the body
  each member represents, which `authority.home_council` matches to the council: under its Welsh name ("Cyngor
  Gwynedd"), abbreviated ("Bridgend CBC", "Ceredigion CC"), bare ("Newport") or with a note ("Caerphilly (Deputy
  Member)").
- The sites give a party only to the host council's own members, so the others' come from their home council's
  record, or from Open Council Data's lists (decision 37).
- Powys's site writes names surname first, sometimes with the council after ("Davies, Bryan - (Ceredigion County
  Council)"), and gives its own leader no body: a member with a party and no body is the host council's.
- Rhondda Cynon Taf's site misspells the title ("Coucillor", "Counciilor"); these are read as "Councillor".
  "Reserve" members are substitutes.
- Officers are listed in three ways: under "Officer" or "Secretary", under "Public" (the councils' chief executives,
  on Gwynedd's site), and as a "Committee Member" with a post (Powys's chief executive) or with nothing to mark them
  (Ceredigion's). The first two are never stored; the third is why a member is named only when known to be a
  councillor (decision 38). In a trial of Mid Wales's five meetings of 2026, four members were named and no officer
  was stored.
- South East Wales's own meetings are said to be on the Cardiff Capital Region's website (a search result, not
  checked); reading them would need `sources/docsite.py` and a second source for one body.

## Robots.txt (decision 21)

Robots.txt isn't treated as a blanket barrier to councils' public records (decision 21). `[robots] obey` in
`config/settings.toml` is `false`, and every reader (Modern.gov, CMIS, CoINS, the authorities' own websites) asks
`sources/robots.py`, which then allows every page without reading the file's rules. Whatever the setting, any
`Crawl-delay` the site's robots.txt asks for is honoured where the file can be read, the crawler names itself,
requests to one council are one at a time at least `min_interval_seconds` apart, and a site that refuses requests
(401, 403, 429, a bot check) is asked, never worked around.

With the setting on, the rules are read as RFC 9309 says: a rule for this crawler by name ("User-agent:
WhereCouncilsStand") is honoured over the rule for everyone; paths are compared as written and also ignoring case
(these are IIS sites), and a page either comparison forbids is forbidden. Modern.gov sites that forbid the web service
then aren't asked (the load stops with "robots.txt forbids crawling", nothing written), and CMIS and CoINS sites whose
robots.txt can't be fetched are treated as forbidding. `scripts/build_councils.py` follows the same setting.

On 6 November 2026, 44 Modern.gov sites (44 councils and the Greater London Authority) forbade reading, nearly all
with Civica's usual file ("Disallow all webbot searching BUT allow Google access to mgRss for calendar sync"), and so
did 26 councils' CMIS sites (every Civica-hosted site, and Derby, Essex, Harborough, Hull, Walsall, Warrington and
West Dunbartonshire's own). All of them are read. Hull's (`cmis.hullcc.gov.uk`) accepts connections but never
completes the secure handshake, from the server as from elsewhere (7 November 2026), so it is marked `unreachable`
until it answers again. A council marked `robots` by hand (`Council.withheld`) isn't asked, and anything stored for
it is kept but not shown, searched or updated; none that is loaded is marked.

## Meetings: CMIS sites

Civica's CMIS (and Nottinghamshire's variant of it, "DMS") is an ASP.NET (DotNetNuke) site with no web service, so
`sources/cmis.py` reads its public pages as a browser would. Every response is cached, gzipped, under
`data/raw/cmis/<council>/`. Councils on CMIS have `system` `cmis` in `councils.csv`; `modgov_url` holds the site's
base address.

Robots and refusals. Every page is checked with `sources/robots.py` before it is fetched, and any `Crawl-delay` is
honoured. With `[robots] obey` off (decision 21) every page is allowed. With it on, a site whose robots.txt forbids
its pages gets "robots.txt forbids crawling" and nothing is read: that would stop every Civica-hosted site
(`*.cmis.uk.com`, `*.cmis-ni.org`, whose robots.txt is `Disallow: /`) and Nottinghamshire's documents (`Disallow:
/DMS/Document.ashx`). A 401, 403, 429 or a bot check's page stops the council's load with an error; it isn't retried
or worked around. (A redirect to `login.aspx`, as Norwich's home page does, is a page that needs a login, not a
refusal: it is skipped.) A page that isn't the page asked for (Sunderland answers some postbacks with its home page)
is a failed request, never cached; a committee's walk that fails so starts again from its first page fetched anew
(decision 83).

| Page | Used for |
|---|---|
| `Committees.aspx`, and the site's other pages of committees its navigation links ("Former committees", "Historical committees", Sunderland's committees by council year, leaving out years before the start) | Committees, by id and title, linked as `…/ctl/ViewCMIS_CommitteeDetails/mid/<m>/id/<committee>/Default.aspx`. Their kind comes from `committees.py` as for Modern.gov |
| A committee's page | Its meetings, ten to a page of a grid, oldest first. The page around today is shown first; the others are reached by the grid's own postbacks (the form posted back, as the page's links do), walking back to the start date |
| A meeting's page, `…/ctl/ViewMeetingPublic/mid/<m>/Meeting/<id>/Committee/<committee>/Default.aspx` | Date, status, venue; the agenda, where the council enters one (Norwich and Nottinghamshire do, Sunderland and Warwick don't), with each item's number, title, text, documents and a link to any decision; minutes per item where entered (none of the sites seen do); its documents; grids of members attended, other members in attendance, apologies and absent, and declarations of interest, 25 to a page, the further pages reached by postback |
| `Document.ashx?…` | Minutes documents (PDF). The address is encrypted but stable, and the cache is keyed by it |
| A councillor's page, `…/ctl/ViewCMIS_Person/…/id/<person>/Default.aspx` | Party and ward history, each with from and to dates |

What was found:

- Minutes are documents. A meeting's own minutes are usually on its own page ("Minutes of the Full Council meeting
  held on 27 January 2026", Norwich; "Minutes Additonal Council 15 July 2026", Warwick), or at the next meeting's
  item approving them (Sunderland: "02 - Minutes of the last ordinary meeting of the Council held on 30 January
  2019"). Titles may be written as one word ("02-MinutesOfLastMeetingHeldOn3March2021") or without the year ("Public
  Minutes of 9 February Cabinet meeting"); both are read. The document is split into the agenda's items where the
  site has an agenda (`documents.split_into_items`), and otherwise kept whole as one "Minutes" item.
- Added 15 December 2026 (Luton, West Dunbartonshire, North Lanarkshire):
  - Minutes listed under a Minutes item. Some councils list earlier minutes as items of their own under a "Minutes"
    item, titled only by the meeting's date ("2. 18th July 2023", "12 August 2026 Extraordinary Meeting": Luton). A
    document under such an item is taken as the minutes of the meeting on that date, as a dated minutes title would
    be. Appendices are left out, and an item titled with anything besides the date is not read this way.
  - A meeting's own undated minutes, checked against their heading. A meeting's own page may carry its minutes under
    a title with no date ("Approved Minutes of Meeting", "Minute": West Dunbartonshire, North Lanarkshire). Such a
    document is taken as that meeting's own, ahead of any document at a later meeting, and kept only if the date in
    its first lines is the meeting's. Any minutes document whose title gives no date is dropped if its heading gives
    another meeting's date. Before this, both councils' meetings were each given the next meeting's minutes.
    South Derbyshire's titles, "Open Minutes", "Open minutes" and "Minutes - Open", are read so too (16 December
    2026): its meetings had been given the next meeting's minutes, and none once the heading was checked. Trial:
    56 to 64 of its 73 meetings with minutes, every one headed with the meeting's date.
  - Dates in figures with spaces, year first ("2026 02 26 Special Council Minute") or day first, with a two- or
    four-figure year ("Council 27 06 18 - Approved Minutes of Meeting"), are read. A volume of other bodies' minutes
    ("Minutes of Meetings of Committees, Sub-Committees and Panels") is not a meeting's minutes.
  - Trials since May 2018: Luton 25 to 67 of 210 meetings with minutes, West Dunbartonshire 43 to 80 of 86, North
    Lanarkshire 42 to 56 of 61, every document's heading carrying the meeting's date. Luton's Executive publishes
    only decision sheets, which are read as its decision record ("Decision records published as documents", below). Birmingham is unchanged: its Cabinet's pages
    for 2018 to 2022 carry no minutes at all.
- Some CMIS PDFs have cross-reference offsets a few bytes out, from an update CMIS appends (Sunderland). pdfminer
  reads none of their text; the offsets are corrected (`cmis.repair_pdf`) and the document read again.
- Some minutes are scanned images (Warwick's 2018–19 minutes), with no text of their own. They are read by OCR
  ("Scanned minutes", below). The attendance is never taken from a scanned "Present:" list: where the site's grids
  are empty, such a meeting has its minutes and no attendance.
- Attendance comes from the meeting's grids, with CMIS's own id for each councillor as `member_id`. Roles aren't
  in the grids: "the Mayor" or "the Chair" is taken from the minutes' "Present:" list ("The Mayor (Councillor L
  Scanlan) in the Chair", "Kendrick (Lord Mayor)"). Where a meeting's grids are empty, the attendance is read from that
  list, with an id made from the name as written ("sands-m") and no party.
- Party on the date comes from each councillor's party history, which CMIS keeps with dates for former
  councillors too. Where no entry covers the meeting's date, the party is left blank, never guessed. Labels are the
  party's name ("Labour", "Liberal Democrats"), mapped to codes as for Modern.gov.
- Votes: Sunderland prints its recorded votes one member to a line ("Atkinson", "Gibson, E."), which flattening
  the text would run together, so the reader turns such lists into commas (`votes.line_lists`) before storing the
  minutes; only for CMIS, since Modern.gov's text breaks single names over lines ("H" / "Blagbrough"). Sunderland's
  PDFs also run columns together ("And 1 abstention:- Councillor Bewick Guy, Heron, ..."), so a vote is kept only
  where the count printed before each list ("with 55 Members voting in favour:-", "Nine Members voted against") is
  the number of names read: about half its recorded votes (45 of about 100, 2018–2026). Norwich mostly records
  counts ("with 31 members voting in favour"), with its few named votes in brackets.
- A committee page that lists only one council year (Luton) until its own "meetings from" filter is set has the
  filter set to the start date, as a person would, and is then paged as usual. Only the "from" date is set, so
  meetings already arranged stay listed; a committee that began later keeps its own first date
  (Nottinghamshire's Cabinet, 2022), and its page is used as first shown.
- A committee whose meetings can't be listed (paging failed: Sunderland's council meetings, once, November
  2026) is tried again; if it fails twice, nothing is stored for the council, so the next load or update tries again,
  rather than storing it with a committee missing.
- Slow pages: each page is 100–200 KB of ASP.NET form, and a council of eight years takes about 1,000 requests
  (half an hour at a request a second).

## Meetings: CoINS

Four Scottish councils publish through Northgate's CoINS: Glasgow, Falkirk, Shetland and West Lothian
(`system=coins` in `councils.csv`). CoINS has no web service, so `sources/coins.py` reads its public pages, which
are the same on every site apart from the site's address (checked November 2026; none has a robots.txt, which
allows everything). Every response is cached under `data/raw/coins/<council>/`, with the same spacing, user agent,
retries and refetching of recent meetings as Modern.gov.

| Page | Used for |
|---|---|
| `allCommittees.asp?sort=1&page=0&rec=1000` | Every committee (`page=0` shows the whole list), linking to `committee.asp?bodyid=…` |
| `allBodyMeetings.asp?bodyid=…&bodytitle=…&MeetingYear=…&page=0&rec=1000` | A committee's meetings in a year, linking to `Agenda.asp?meetingid=…`. The `bodytitle` must be the committee's own title, or the list comes back empty |
| `Agenda.asp?meetingid=…` | The agenda items ("Number / Item"), each item's papers (`submissiondocuments.asp?submissionid=…`), restricted items (those after a heading such as "The following items contain exempt information"), and the meeting's packs: "Public Agenda", "Public Minutes" |
| `viewPack.asp?c=…`, `viewDoc.asp?c=…` | A page showing a PDF in a frame (`viewSelectedPack.asp`, `viewSelectedDocument.asp`), which is followed. Glasgow serves the pack page only to a request that names the agenda page it came from (the `Referer` a browser sends), so the reader sends it |
| `submissiondocuments.asp?submissionid=…` | A paper's documents, where a meeting's minutes are a paper on a later agenda |
| `allMembers.asp`, `political.asp`, `partyMembers.asp` | Current members, their wards, and their parties |

* Committees. Full council is named as the council ("Glasgow City Council", "West Lothian Council"), which
  `committees.py` recognises. The main committees are Glasgow's City Administration Committee, Falkirk's Executive
  (under three titles since 2018, in `committees.csv`), Shetland's Policy and Resources Committee and West
  Lothian's Council Executive.
* Minutes. Glasgow, Shetland and West Lothian attach a "Public Minutes" pack to each meeting. Falkirk doesn't:
  its minutes are a paper on a later agenda ("Minute of Meeting of Falkirk Council held on 28 February 2024", or an
  item "Minute" with that line under it), found by the meeting's date, as on Modern.gov. The committee's own next
  agendas are searched first, then the other committees' in scope, whose paper must name the committee: Falkirk's
  Executive approves its minutes at its next sitting, which since June 2024 may be the "Executive (including
  Education)". Falkirk's separate "Record of Votes" paper
  isn't read, because the minutes record the same votes. The text is split into the agenda items by their titles
  (without "- Report by …") where at least half are found, as `sources/documents.py` does; otherwise it is kept whole
  as one "Minutes" item. Glasgow's minutes head each item with a summary ("Minutes approved.") rather than the
  agenda's title, so its minutes are mostly kept whole.
* Attendance from the sederunt. Meeting pages don't list attendance, so it is read from the list at the top of
  the minutes. The layouts differ: "Present:" and a sentence of names (Glasgow's committees, West Lothian), one
  name a line in capitals (Glasgow's council), "Councillors:" (Falkirk), initials and surnames, with "Present via
  Remote Link:" (Shetland). "Present" sections give `Present`, "Apologies" gives `Apologies`, and "Also present" or
  "In attendance" gives `In attendance` but only for names matched to a current councillor. Officers' sections
  ("Attending:", "Officers:", "In Attendance (Officers):") end the list, and so does a block naming job titles
  whatever its header (one Glasgow meeting lists its officers under a second "Present:"). Offices printed in the
  list ("LORD DEAN OF GUILD", "DEACON CONVENER") aren't names. A committee can list people who aren't councillors,
  such as the religious representatives who sit for education business, so a name in a committee's sederunt that
  isn't on the members pages is kept only if full council's sederunts list it too (decision 9). Only the first
  sederunt is read: a meeting that resumes may take it again. Roles come from the list: "(Chair)", "(substitute for
  …)", "Provost", "Bailie".
* Member ids. A name is matched to the members pages by full name, or by initials and surname where only one
  current member fits, and takes CoINS's member id. Otherwise (former councillors) the id is the name as a slug
  ("allan-casey"), the same wherever the minutes write the name the same way.
* Party limits. CoINS gives only each current councillor's current party; there is no party on the date. So a
  party is recorded only for a current councillor, and only at meetings in the last year (and since the last
  ordinary election, 5 May 2022). Earlier, and for former councillors, the party is left blank: it is never guessed.
  The year limits the risk of showing a councillor who changed party with the new party at earlier meetings (it does
  happen: Glasgow's members pages list Your Party councillors, a party founded in 2025), at the cost of party data
  for most of the record. These councils are rated "partly working" on the councils page for that reason.
  Party in control is therefore read only for the last year. Labels are mapped as for Modern.gov; a site's
  abbreviation in brackets ("Scottish Green Party (SGP)") is dropped, and `parties.csv` maps Shetland's "- None"
  (no party), Falkirk's "Scottish Labour and Co-operative Party" and "Non-Aligned Independent".
* Named votes (November 2026). Scottish councils vote on a motion against an amendment, not for against
  against. Falkirk lists each side by name ("For the motion (15) – Depute Provost Balfour; and Councillors Binnie,
  … For the amendment (12) – Provost Bissett; and Councillors …"), which `parse/votes.py` reads as two votes, one
  with the motion's supporters "for" and one with the amendment's supporters "for", the outcome after them going to
  the second. Glasgow's minutes give only the numbers ("32 members voted for the amendment … 46 for the motion").
  West Lothian and Shetland print a roll call as columns headed "Motion", "Amendment", "Abstain": West Lothian's
  come out of the PDF's text row by row, mixing the columns, and Shetland's ("Amendment Ms Hawick Mrs Lyall
  Motion Mr Anderson …") have no heading `votes.py` reads, so neither is read yet.

## Meetings: authorities' own websites

Four strategic authorities publish their meetings as documents on their own websites, not through a meetings system:
Tees Valley, Hull and East Yorkshire, Cumbria, and Hampshire and the Solent (`system=docsite` in
`strategic_authorities.csv`; their meetings pages were found on 6 November 2026, Hampshire and the Solent's under its
site's "Democracy" pages, which answered that day although they had refused the research's requests earlier).
`sources/docsite.py` reads them, configured per authority in **`data_static/document_sites.csv`**: each committee in
scope, the pages that list its meetings, and their layout. Every response is cached, gzipped, under
`data/raw/docsite/<authority>/`, with the same user agent, spacing, Crawl-delay and refusals as the other readers.

| Layout | Sites | Read as |
|---|---|---|
| `sections` | Tees Valley (WordPress: the current year's page and its archive), Hampshire and the Solent (WordPress, one page a committee) | Meetings under dated headings ("31st July 2026", "28 September 2026 @ 2.30pm"), each followed by links to its documents |
| `listing` | Cumbria (LocalGov Drupal: a paged list), Hull and East Yorkshire (Jadu: a directory by council year) | A list of meetings, each linking to a page of its own with its documents; further pages ("?page=1") and council years ("2025/26") are followed |

What was found:

- Minutes. A meeting's minutes are the document titled as minutes that carries its date, in its link or its file
  name ("Cabinet-minutes-25-July-2025.pdf", "Minutes-280619.pdf", "20250926-heyca-executive-board-minutes", and
  Hampshire and the Solent's "260928_Board-Minutes-Final.pdf", year first). Approved or final minutes are preferred to
  drafts; a meeting without its own takes the draft attached to the committee's next meeting. A link to a file with
  another meeting's date isn't taken (Tees Valley's 15 October 2025 scrutiny meeting links the 19 November minutes).
  An annual meeting held the same day as an ordinary one (Tees Valley's AGM) is read with it. The minutes are kept
  whole as one "Minutes" item: there is no agenda to split them by, and their numbering ("TVCA 32/25") doesn't survive
  the PDFs' columns. If any of a meeting's minutes documents is a scan, the whole item is marked as read from a scan
  ("Scanned minutes", below).
- Not every meeting has minutes on the site. Hull and East Yorkshire publishes most of its scrutiny committee's
  minutes, and three of its board's, only inside the next meeting's agenda pack, and Tees Valley its scrutiny
  committee's since 2026 and a few of its cabinet's; these meetings are kept without minutes or attendance. Tees
  Valley's site has nothing before April 2019 (the archive starts with the 2019/20 council year).
- Attendance is read from the list at the top of the minutes: "Present:" or "ATTENDEES", with sections for members,
  associate members, apologies, and those in attendance or officers (only councillors and mayors are kept from the
  last three: Tees Valley lists officers' apologies with the members', with nothing to tell them apart). The layouts
  differ: a name a line with the council in brackets ("Councillor Ian Blades (Middlesbrough Council) (Chair)"), a
  name a line with the roles in a column beside them, which comes out of the PDF after the names ("Leader, Hartlepool
  Borough Council") and is matched in order (a member written without a title whose role is a council's leader or
  "Mayor of Middlesbrough" is that councillor or mayor), the council after a comma, or a sentence ("Councillors
  Handley, Ross, Tock (substituting for Councillor Dad), and Tucker", "Cllr M Fryer (Chair), Cllr J Brook (Vice
  Chair) ..."). A councillor named without their council is matched to the authority's member councils' stored
  records by surname and first name or initial, within a year (`authority.find_member`), and takes that council and
  its record's full name; one not matched (a council the site doesn't hold, or two who fit) is a non-constituent
  member with no party. A body or office is never read as a person.
- Members are then classed as on Modern.gov (`authority.classify`, decision 20): the mayor, councillors (constituent
  or non-constituent members, substitutes), and appointed members who aren't councillors (business board chairs,
  members of the old local enterprise partnership, the police and crime commissioner), counted with their names
  removed from the attendance and the minutes. Party is the home council's record on the date, where the site holds
  it; these minutes give none of their own.
- Coverage (loaded on 6 November 2026, from a development machine): Tees Valley 81 meetings from April 2019 (68 with
  minutes), Hull and East Yorkshire 23 from March 2025 (13), Cumbria 7 from March 2026 (all), Hampshire and the Solent
  3 from July 2026 (all). Mayor's decisions aren't published as meetings on any of the four sites.
- Named votes. None are read yet. Most decisions are by consensus. The minutes record two named votes, in
  layouts `parse/votes.py` doesn't read: Tees Valley's scrutiny committee on 14 October 2022 lists a roll call one
  member to a line ("Cllr Branson (Middlesbrough) - For"), and Hampshire and the Solent's board's budget vote on 13
  July 2026 is a table whose columns come apart in the PDF. Declarations of interest are read (71 at Tees Valley).

## Scanned minutes (decision 40)

Some councils publish minutes as a scan: a PDF of pictures of the pages, with no text in it. Every reader
(Modern.gov's documents, CMIS, CoINS and the authorities' own websites) reads a minutes document the same way
(`documents.minutes_text`):

1. The document's own text is taken, as before (pdfminer; CMIS repairs some documents first). If it gives 200
   characters or more, that is the text, and the items it fills have `minutes_source` "document". Such a document is
   never sent to OCR.
2. Otherwise the document is a scan, or has no text. Each page is drawn in grey at about 300 dots to the inch
   (pypdfium2) and read by Tesseract (pytesseract), in the languages of `[documents] ocr_languages` (English). If
   that gives 200 characters or more, it is the text, and its items have `minutes_source` "scan".
3. Otherwise the document gives no minutes, as before.

The limits:

- **The cap.** A scanned document of more than `[documents] ocr_max_pages` pages (80) is not read at all. OCR takes
  a few seconds a page, and a document that long is usually a whole agenda pack. Nothing is kept for it, so raising
  the cap reads it at the next load. One run (a load, or the nightly update) reads at most `ocr_max_pages_a_run`
  pages (1,500), one document at a time however many councils are loaded side by side. The scanned documents beyond
  that are left for the next run, and until then their meetings have no minutes, as before.
- **The cache.** OCR is slow, so a document's text is kept, gzipped, at `data/raw/ocr/<first two characters>/<SHA-256
  of the document>.<languages>.txt.gz`, beside the readers' cached documents. A document is read once, however many
  meetings link to it, and a document whose content changes is read again. Deleting the folder reads everything
  again.
- **Without Tesseract.** If the Tesseract program, its language data or a library is missing, a scanned document
  gives no text, the load says so once in its log ("OCR is not available"), and nothing fails or is kept. A page
  that can't be drawn, or takes Tesseract more than two minutes, gives up the whole document for that run.
  `[documents] ocr = false` switches OCR off.
- **Accuracy.** OCR misreads letters, most often in names and in poor scans. The text is searched and shown as it
  was read, and a page that shows it says "Read from a scanned document". The rules that remove the names of people
  who aren't councillors work on the text as read, so a name with a misread title ("Mr" read as "Mi") can be missed,
  as any name can be (`docs/OPERATIONS.md`, "Removing a name the rules missed").
- **Named votes.** From an item marked "scan" a vote is kept only where every name on it is wholly a member's, and
  every count the minutes print equals the names read (`parse/votes.py`, `strict`; `extract.py`). It is also left out
  where words among a list's names were not read as a name, or unread words lie between two sides: both are what a
  misread heading leaves behind. A vote left out for a name is counted in the load's `dropped_votes`; one left out
  as it was read is not counted, like any other vote the reading leaves out. What the rule cannot catch is set out
  in decision 40.
- **Members.** A name read by OCR doesn't make a member. CMIS doesn't take the attendance from a scanned list.
  CoINS keeps only the names its members pages list. An authority's own website keeps every name, because the names
  of appointed members who aren't councillors are removed from the minutes by them (decision 20), but a name found
  in no member council's record is marked (`member_type` "scan") and no vote is matched to it.

## Decision records (decision 42)

Modern.gov's web service gives, for each agenda item, the council's published decision
(`decisionnonemptyhtmlbody`) as well as its minutes (`minutesnonemptyhtmlbody`). Councils publish decisions within
days of a meeting ("Printed decisions"), and some publish only those for their cabinets. On 30 November 2026, 920
stored meetings had decisions and no minutes.

- Where no item of a meeting has minutes, each item's decision is stored as the item's text, with `minutes_source`
  "decision" (`sources/meeting.py`). The meeting keeps `items_with_minutes` 0, and `items_with_decisions` counts
  the items read this way. That column is missing from files written before 30 November 2026.
- A meeting with minutes for any item is read from the minutes alone. If a minutes document is found for the
  meeting (`ingest.py`), the decisions are dropped and the document's text stored.
- `minutes_gap` still says why the meeting has no minutes, so `councils gaps` counts it under its cause, and under
  `with_decisions` as well.
- The pages and briefings never call such text minutes (decision 42 gives the words).

### Decision records published as documents (the owner, 15 December 2026)

Some councils publish no minutes for a meeting, only a document recording its decisions, on the meeting's own page:
Luton's Executive publishes a "Decision Sheet" for each meeting (133 of its 137 meetings since 2018 had no minutes),
which its next meeting approves "as a correct record". The owner decided on 15 December 2026 that such documents
count, where the alternative is that they aren't used at all. They are read as the web service's decisions are,
under the same words, the same rating rule and the same replacement by minutes:

- Only a meeting that still has no minutes after every rule above, and (on Modern.gov) no decisions in the web
  service, is read so. Minutes from any source always come first, and since every load reads minutes first, minutes
  found later take the decision record's place.
- Only a document on the meeting's own page: CMIS's documents of the meeting itself, not those at an agenda item
  (there a decision sheet is the last meeting's, put for approval); on Modern.gov, a document at an item of the
  meeting's own agenda that approves no minutes or records; on a council's own website, the meeting's own documents.
- Its title says it is a decision record: "Decision Sheet", "Public Decision Sheet", "Decision Notice", "Decision
  Record", "Record of Decisions", "Summary of Decisions", "Notice of decisions taken at ...". Never a notice of
  decisions to be taken or a forward plan ("Schedule of Key Decisions"), a call-in, decisions by officers, under
  delegation or urgency or by one member, an appendix or report, a hearing's decision, an earlier meeting's record
  ("Record of Previous Decision Meeting"), or a private or exempt one ("Private Decision Sheet"). A title that names
  a body names the meeting's own (a cabinet's record for a cabinet, a council's for a council; never "Record of
  Decisions of Bedfordshire Fire & Rescue Authority").
- Its date is the meeting's. A title dated with the meeting's day is taken (any other day in it may only be up to a
  week later, the day it was published); one dated with another day never is. A title with no date is taken only if
  it is the only decision record on the page, and only if its first lines give the meeting's date. A dated one whose
  first lines give another day is dropped too: Luton's "10. Public Decision Sheet - 20 July 2026" holds the sheet of
  22 June. Several records dated the meeting's day are all read.
- The text is the document's own, split into the agenda's items where their titles are found in it, else kept as
  one item titled "Decision record", which the pages name by its meeting. Nothing is taken from it for the
  attendance. A scanned record, with no text of its own, is not read: an item's text is marked either as a decision
  record or as read by OCR, and OCR's text must be held to decision 40's stricter rule.
- The meeting keeps `items_with_minutes` 0, `minutes_document` empty and its `minutes_gap`; `items_with_decisions`
  counts the items read. Names of people who aren't councillors are removed from it as from minutes (decisions 9
  and 20).
- Trials (15 December 2026): Luton since May 2018, 125 of its Executive's 137 meetings gained a decision record (4
  had minutes; all 125 documents are headed with the meeting's date; two were left out, one titled with another
  year and the one above).
  Norwich since 2018 gained two Cabinet meetings (6 March 2024 and its latest) and Norfolk since 2022 two (10 May
  2023 and its latest): their other meetings have minutes. Warwick and North East Lincolnshire gained only their
  latest meetings, whose minutes aren't out yet. Ashford, North Ayrshire, Sunderland and Cannock Chase were
  unchanged.

## Meetings: councils' own websites (decision 41)

Councils whose minutes are documents on their own websites are read by the same reader, `sources/docsite.py`, set
up the same way: `system` `docsite` in `councils.csv`, with the address of the meetings pages, and a row for each
committee in `document_sites.csv`. A survey of the 38 councils with no meetings system
([`research/own-websites-survey.csv`](research/own-websites-survey.csv), written by `scripts/survey_sites.py` on 29
November 2026 from a development machine, which seven sites refused and three didn't answer) found five on Jadu's
meetings pages, two on Public Minutes, and the rest on pages of their own design.

Jadu's meetings pages (Highland, Hartlepool, Nuneaton and Bedworth, Rossendale; Pendle's older form is below) are
the `listing` layout as it stands: `/meetings?status=&committee=<n>&filterList=Apply+filter` lists a
committee's meetings twenty to a page ("17 September 2026: Highland Council"), each linking to
`/meetings/meeting/<id>/<name>` with its papers under `/download/meetings/id/<id>/<title>`.

What was found, in trial loads of each council's meetings since May or June 2026:

- Minutes. Highland, Nuneaton and Bedworth and Hartlepool's committees publish "Download the Minutes" on the
  meeting's own page, with no date in the link, beside papers for items of business that may be other committees'
  minutes ("Item 18. Volume of Minutes"): the one minutes document that isn't a paper for an item is the meeting's
  own. Rossendale titles them with the date ("Minutes of the meeting 23rd September 2026"). Hartlepool publishes
  no minutes of full council on its meetings' pages, only "Agendas and Reports", so its full council meetings are
  kept without minutes and it is read partly. The newest meetings have none yet.
- Who was there (`docsite.members_attending`). The lists differ: "Present:" and "In attendance:" printed before
  both lists, then the members by surname, then the officers (Rossendale's council); "Present", the mayor's name in
  brackets, then initials and surnames (Nuneaton and Bedworth); a sentence of full names (Hartlepool); a roll of
  the whole council (Highland). The list is read three ways and each name looked up in Open Council Data's list for
  the council year or the next; the reading that finds the most members is used. Counts in the trials: Highland's
  council 64 to 70 members at each of four meetings, Nuneaton and Bedworth's 35, Rossendale's 29, and cabinets and
  committees 5 to 21.
- Named votes are read by `parse/votes.py` as for any council: one at Highland (a motion against an amendment, 61
  of 65 names matched) and three at Nuneaton and Bedworth (92 of 98).
- The minutes are kept whole as one "Minutes" item, as for the authorities, since these pages give no agenda items
  to split them by.

East Cambridgeshire's site (LocalGov Drupal) lists every committee's meetings on one paged page, which
`?committees=<n>` narrows to one committee; its links give the date day first ("Full Council 15/10/2026"), which
`docsite.text_date` now reads, and each meeting's page has its papers and its minutes as PDFs ("Draft Minutes -
Council 15 October 2026"). In a trial of its meetings since May 2026: three full council meetings with 23 to 28
members each and two of its Finance and Assets Committee, and three named votes with all 84 names matched.

Three more councils were set up on 30 November 2026, with two more layouts and a tighter rule for which document is
a meeting's minutes. Each was loaded in a trial from a development machine.

- **Causeway Coast and Glens** (Craft CMS). One list of every committee's meetings, which `?category=<n>` narrows
  to one committee. Its links don't name the committee ("1 June 2026 The Annual Meeting"), so the `filtered`
  layout takes every dated link on a list narrowed this way. Its pager changes the page by script and links
  nowhere (Sprig, `s-val:page="3"`); the reader sets `page` in the list's own address. Each meeting's page has
  "Download Minutes" beside papers that are the last meeting's minutes and other committees'
  ("261103-CM-Item-6-260923-Planning-Committee-Minutes-Final-Confirmed.pdf"). Trial, since March 2026: 11 full
  council meetings and 7 of its Corporate Policy and Resources Committee (the newest without minutes yet), 26 to
  36 members at each council meeting, parties from Open Council Data's lists. Its recorded votes are printed as a table ("Recorded Vote
  Table For (20) ... Against (12) ...") whose columns sometimes come apart in the PDF. `parse/votes.py` doesn't
  read that form, so none of its named votes is shown yet.
- **Dundee**. A list of dates for each committee since 2016 ("21/09/2026"), each linking to the minute written out
  on a page of its own, with no document. The `pages` layout reads the page's text as the minutes
  (`minutes_source` "html"). Trial, since February 2026: 5 council meetings and 10 of its City Governance
  Committee, 24 to 28 members at each, and 4 named votes with 91 of 93 names matched.
- **Pendle** (Jadu's older pages). `/meetings/committee/<n>/<name>` lists every meeting of a committee by its date
  alone, so it is `filtered` too. Trial, since January 2026: 7 council meetings with 27 to 31 members and 10 of
  its Executive; three of the 17 have no minutes on the site yet.

Two more, also on 30 November 2026, are pages that list the minutes themselves, the `documents` layout: each
document titled as minutes that carries one date, in its link or its file's name, is a meeting. A meeting whose
minutes aren't published yet is not listed until they are.

- **Newry, Mourne and Down**. A page for each committee with every meeting's agenda, minutes and recording as
  files, by month since 2020. The file names carry the date in five forms ("council_minutes_2026-06-01",
  "Council_Minutes-04-09-2023", "council_minutes_06_07_2020", "council_minutes_07042021", "council_minutes_070621"),
  which `docsite.document_dates` now reads; six figures that can be read two ways are settled by keeping only a
  date since 2010 and not in the future. Special meetings of the council have a page of their own, read with the
  council's. Trial, since March 2026: 11 council meetings and 8 of its Strategy, Policy and Resources Committee, 25
  to 39 members at each council meeting.
- **Ards and North Down**. A page for each year since 2022 with every committee's minutes as Word documents. The
  committee is told by the document's address ("C-2024.01.31-MinutesPM" is the council, "CS-" its Corporate Services
  Committee), which the committee's `match` in `document_sites.csv` gives. Word documents are read by
  `documents.docx_text`. The members present are in a table written by rank ("Aldermen:", "Councillors:", a name
  to a line, "Irvine, S"), which the plain reading of the list now follows. Trial, since March 2026: 6 council
  meetings with 32 to 38 members, and 2 of the committee. Each new year's page has to be added to the file.

**Suffolk County Council** has a committee minutes site of its own (`committeeminutes.suffolk.gov.uk`, in front of
a SharePoint library), which links nowhere: every list and every document is reached by posting a form. The
`docsets` layout reads it as a browser would, one request at a time under the crawler's own name:

- The search form is asked for, then posted for a committee's minutes. Each row of the answer is one document, with
  its meeting's title ("(16/07/2026), County Council"), which gives the date; the "Meeting Date" column beside it is
  a day early and isn't used. The council's annual and extraordinary meetings come with its ordinary ones.
- The form answers "Please select a Committee" when The Cabinet is chosen, so the cabinet's minutes are found by
  searching titles for "Cabinet" and keeping The Cabinet's rows (`title:Cabinet=The Cabinet` in the file).
- A meeting's own page is an ordinary address (`DocSetPage.aspx?MeetingTitle=`). A document is fetched by asking
  for that page and posting its form for the document; its address in the store is the page's, then
  `#docset=` and the document's title. The address of the file itself is not served.
- Where confirmed and unconfirmed minutes are both listed, the confirmed are read.

The search goes back to 2005 for the council and 2017 for the cabinet. Trial, since January 2026: 5 council meetings
with 59 to 68 of 75 members, and 8 of the cabinet. No named vote was read; whether its minutes record any in a form
the reader knows has not been checked.

The rule for a meeting's minutes (`docsite.choose_minutes`) gained two parts from these sites. A paper for an item
on a meeting's own agenda is never that meeting's minutes, whatever dates it carries, because the meeting hadn't
been held when the paper was written. And a paper titled as the minutes of the last or previous meeting ("Item 3 -
Minutes of last meeting"), on the next meeting's agenda, is the minutes of the meeting before.

Ten more were set up on 15 December 2026, each loaded in a trial since September 2025 from a development
machine (members are those Open Council Data's lists have; votes are named votes read):

| Council | Site and layout | Committees | Trial |
|---|---|---|---|
| Stafford | A page for each council year with every committee's papers (`documents`, the committee told by the address). The minutes links ("Minutes - Council 1 December 2026 (pdf 156kb)") lead to pages that redirect to the file, so a link whose text gives a file's kind and size is now a document wherever it leads | Council, Cabinet | 26 meetings, all with minutes; 24 to 32 present at council meetings |
| Wyre Forest | An older committee site, `forms.wyreforestdc.gov.uk`, a static page for each committee listing every meeting's papers (`documents`) | Council, Cabinet | 16 meetings, all with minutes; 31 or 32 at council meetings; 2 named votes |
| Amber Valley | The council's own JSON web service behind its committee pages (`feeds`, below) | Full Council, Cabinet | 20 meetings, 19 with minutes; 32 to 41 at council meetings; 1 named vote |
| North Warwickshire | Jadu's meetings pages (`listing`). Its Modern.gov site, started in May 2026, publishes no agendas or minutes, so it is read from its own website instead | Full Council, Executive Board | 27 meetings since May 2025, 25 with minutes; 4 named votes |
| Antrim and Newtownabbey | Kentico: a page for each year of the council's monthly meetings, of its special meetings, and of its committee, and one of its annual meetings (`documents`). Its files are served as `...-26-January-2026.pdf.aspx` | Council, Policy and Governance Committee | 31 meetings, all with minutes; 24 to 38 at council meetings |
| Lisburn and Castlereagh | Liferay: one paged list of every committee's past meetings since February 2022, the date in the row beside the link (`listing`, with the committee's names as `match`) | Full Council, Corporate Services Committee | 33 meetings, 29 with minutes; 16 to 36 at council meetings; 3 named votes |
| Mid and East Antrim | GOSS: one table of every committee's meetings since June 2025, a row each (`table`, below) | Full Council; Corporate Resources, Policy and Governance Committee | 26 meetings, 22 with minutes; 33 to 40 at council meetings; 4 named votes |
| Clackmannanshire | The meetings archive, each meeting dated after its time ("9.30 am \| Thursday 1st February 2024"), its minute beneath (`sections`). It has no cabinet or policy committee | Council | 13 meetings, 9 with minutes; 16 to 18 at each; votes are counts only |
| East Ayrshire | A table of each committee's meetings since 1995 (council) and 2007 (cabinet), dated "29 Oct 26", the papers opened through a PDF viewer whose address carries the document's (`sections`) | Council, Cabinet | 39 meetings, all with minutes; 28 to 32 at council meetings |
| Orkney | The calendar's iCalendar feed of each committee's meetings, each event linking to the meeting's page (`calendar`, below) | General Meeting of the Council, Policy and Resources Committee | 18 meetings, 14 with minutes; 16 to 20 at each; 5 named votes |

What the layouts gained:

- **table**: one page with a table of every committee's meetings, the date, the meeting's name and its documents in
  each row. A row is the committee's where a cell names it, or fits the committee's `match` ("^(?:Full
  Council|Annual Meeting)\b"). GOSS puts two random characters before each file's name, which can run into a date
  ("2515.06.26_CRPG_Mins"), so a year more than one ahead is never read as a date.
- **calendar**: an iCalendar feed of the committee's meetings. Orkney publishes the council's minutes as drafts on
  the next General Meeting's page, and its Policy and Resources Committee's only on the pages of the General
  Meetings they go to: that committee's `match` names the council's feed and a pattern its minutes' addresses fit,
  and those pages are read for its minutes only.
- **feeds** (Amber Valley): its committee pages are drawn by script from the council's own service
  (`info.ambervalley.gov.uk/WebServices/AVBCFeeds/DemocracyJSON.asmx`). The reader posts only the fields the site's
  own pages send: a committee's meetings (`GetMeetingsByCommitteeRef`, the committee's reference, "CNL", as
  `match`), each meeting's documents (`GetCommitteeDocs`; confidential ones are skipped), and the chosen minutes
  (`StreamCommitteeDoc`, as the site's own form with no one signed in). Its answers are cached like any page.
- **listing** takes a link's date from its table row where the link has none, follows Liferay's pager
  (`?delta=60&start=`), and can take meetings of several names (`match`).
- **sections** reads a date in a table cell as the start of a meeting, a date after a time, and two-figure years
  ("29 Oct 26"), as last century's only where this century's would be more than a year ahead.
- Documents: a viewer's link is replaced by the document's own address; Kentico's `.pdf.aspx` and Liferay's
  `.pdf/<id>` addresses are documents, named by their file.
- Who was there: "MEMBERS PARTICIPATING:" opens the list (East Ayrshire); a name written surname first, then
  initials ("Aspin K M"), is turned round; a whole council's roll of up to 60 lines is read; a heading such as
  "Councillors:" stays in the section already open, so councillors listed under "Apologies:" are never counted as
  present; a name broken at its hyphen across two lines is read whole.
- An extraordinary or special meeting held the same day as another meeting of the committee (Stafford's council, 14
  April 2026) keeps its own minutes in the same day's row, as an annual meeting's do.

Five more were set up on 15 December 2026 in the same way:

| Council | Site and layout | Committees | Trial |
|---|---|---|---|
| Chelmsford | The list of committee meetings, which `?Type=` narrows to one committee and `?date=` opens to past meetings since September 2020 (`filtered`; `match` leaves out cancelled meetings) | Full Council, Cabinet | 16 meetings, 14 with minutes; 41 to 55 at council meetings; 3 named votes |
| East Riding of Yorkshire | One page listing every committee's papers since January 2021 by name ("entry=the_cabinet_minutes_18_november_2025"), the committee's told by `match`. Each entry's Download link holds the PDF's address in a `data-asset-directory-download` attribute | Full Council, The Cabinet | 29 meetings, 28 with minutes; 53 to 66 at council meetings; 5 named votes |
| Vale of Glamorgan | A page for each committee listing its meetings by year since 2020 (`filtered`). The links say only "View Agenda and Minutes"; the date is in the address, year first ("2025/25-09-29.aspx") | Council (with the annual meeting's page), Cabinet | 32 meetings, all with minutes; 47 to 54 at council meetings; its recorded votes are tables of ticks the PDF pulls apart, all refused |
| Mole Valley | Public SharePoint folders shared by a link, a folder for each council year and in it one for each meeting (`sharepoint`, below) | Council, Cabinet | 17 meetings, all with minutes; 29 to 38 at council meetings |
| North East Lincolnshire | WordPress's The Events Calendar, by category, past and coming meetings (`filtered`; `match` leaves out cancelled and postponed meetings, and the cabinet category's working groups and sub-committee). Its Modern.gov site is the combined county authority's | Council, Cabinet | 28 meetings, 27 with minutes; 32 to 42 at council meetings; 10 named votes |

What the layouts gained with them:

- **sharepoint** (Mole Valley): the share link is asked for at every load, since visiting it is what lets SharePoint
  serve the folders and files it shares to anyone; three folders deep; folders for years before the archive's start
  are not opened, and only the current year's are asked for again. A file named with a day and month alone
  ("Minutes - 2nd December.pdf") takes its year from the council year's folder. A page with no folder list (a
  sign-in page) stops the load and is not kept.
- **listing** and **filtered** test `match` against a link's text, then its address, so it can be anchored to the
  text ("^(?:Full Council|Annual Meeting)\b"), find a name in the address (East Riding), or leave links out
  ("^(?!.*cancelled)"). On a **filtered** list, a link without a date takes its list item's `<time datetime>` or a
  year-first date starting its address; WordPress's "/page/2/" pager is followed.
- Documents: a `data-*download*` attribute holding a document's address, and a link below the meeting's own page
  (WordPress's attachment pages), are documents. Dates are read with underscores ("18_november_2025") and as two
  figures each, year first, where they start a file's name ("25-09-29-Minutes.pdf"); a file whose name has no date
  takes its folder's ("/26-01-08/Minutes.pdf"). A minutes file whose name carries another meeting's date is never
  taken, whatever its link says (Vale of Glamorgan's cabinet page links "23rd July 2026" to the council's
  "26-07-13-Minutes.pdf").
- Who was there: a date printed between "Present:" and the names (East Riding since September 2026) no longer ends
  the list.

Checked on the cached pages of every earlier website council's trial: their meetings, minutes and attendance are
unchanged.

**Cannock Chase** (set up 15 December 2026) publishes no minutes of their own: each meeting's page has only its full
papers pack ("Full Papers - Council - 18 November 2026"), and a meeting's minutes are printed in a later meeting's
pack, the first paper put to it. The `packs` layout lists the meetings as `listing` does (the council's pages for the
council, its extraordinary meetings and the cabinet, since May 2023) and reads the packs of each meeting's next
three for a section headed as its minutes ("Minutes of the Meeting of the Council ... On Wednesday 30 September
2026"), cut out up to "The meeting closed". A heading whose date has no year ("On Wednesday 9 October at 6:00
p.m.") is matched by day and month. The minutes of a meeting's exempt business, which the packs print after its
public minutes under the same heading marked "Part 2", are left out: they are about confidential matters, often a
named member of staff. Trial since May 2023: 73 meetings, 67 with minutes; 27 to 37 members at council meetings
(three of whose minutes list the members with no "Present" heading, so none are read); no named votes read.
Missing: the three newest, whose minutes aren't yet in a pack, and three cabinet
meetings (16 January 2025, 17 February 2025 and 16 April 2026) whose minutes are in no pack on the site.

**Hartlepool** (15 December 2026) prints its council's minutes only in the next meeting's pack ("Download the
Agendas and Reports"), so its Full Council reads `packs` too. The minutes are headed "MINUTES OF PROCEEDINGS" or,
since 2026, "Minutes and Decision Record", on a line of their own under a line naming the council (not a committee),
over the date. A section ends at "The meeting concluded", at a report ("Report of:"), or at the next heading of
anyone's minutes; an "EXTRACT" of minutes printed as an appendix is not read. Where a meeting's own page carries its
minutes, those are read and no pack is opened. Trial since May 2023: Full Council 1 to 30 of 33 meetings with
minutes. Some cuts with no closing line end with the next section's page header, and the abandoned meeting of 3
July 2023 has only a few lines.

**Highland**'s newer pages label item papers by number only ("12. Confirmation of Minutes", "15. Minutes"). Such
papers aren't the meeting's minutes: the meeting's own undated "Read the Minutes" is taken where it is the only
such document, and then no paper put to a later meeting is taken in its place, even one dated the same day (the
council of 29 May 2025 had taken the Economy and Infrastructure Committee's draft minute of that day). Trial: 30
to 41 of 50 meetings with minutes.

**Public Minutes** (Armagh City, Banbridge and Craigavon, and Fermanagh and Omagh; read since 15 December 2026, by
the owner's decision recorded under decision 41). The councils' Public Minutes pages are empty until their script
fills them from the supplier's service, `www.decisiontime.online/face`, with the council's key, which the pages' own
script carries. The `public-minutes` layout asks the service as the pages do: `getMeetings/<council's
key>/<committee's key>/0/0/0` lists every meeting of a committee since 2015, each with the id of its published
minutes (`publicMinuteID`), and `getDocument/<council's key>/<id>/pdf` is the minutes. A meeting the service marks
as not public is left out. Armagh City, Banbridge and Craigavon's annual meetings are a committee of their own in the
service, read with the council's, and its Governance, Resources and Strategy Committee (since June 2019) with the
Governance, Policy and Resources Committee it replaced. The minutes list who was present by rank ("Aldermen",
"Councillors"), a name to a line. Trial, since September 2025: Armagh City, Banbridge and Craigavon 35 meetings, 31
with minutes, 32 to 38 members at each council meeting (of 41), and 8 named votes (15 left out);
Fermanagh and Omagh 38 meetings, 32 with minutes, 30 to 39 members at each council meeting (of 40), and 2 named votes
(24 left out).

What these sites leave out: Antrim and Newtownabbey, Lisburn and Castlereagh, Stafford and Orkney publish named
votes in two columns or a grid that the PDF's text pulls apart, so most are refused, rightly; four Antrim and
Newtownabbey PDFs give text without line breaks, so no members are read from them; a minutes document in the old
binary Word format (`.doc`) is not read; and each year's new page has to be added to the file for Stafford and
Antrim and Newtownabbey.

Not yet read:

- The other councils on pages of their own design not yet looked at.
- Sites that refuse or don't answer a development machine, so their pages have not been seen, though some may
  answer the server: East Staffordshire and Inverclyde (the connection fails); Comhairle nan Eilean Siar and East
  Lothian (CloudFront "Request blocked"); Angus, East Renfrewshire, Fife and South Ayrshire (Cloudflare's check);
  Stirling ("The request is blocked").

## Party in control

`reference/people.py` reads control from each full council meeting's attendance list, which lists the council's
members and their parties on the day. A party with more than half of those listed is in overall control; otherwise
there is no overall control. Because some older lists are incomplete, the longest list within three months is used.
Control is reported as recorded, as a filter and a grouping, never as a judgement. Each local party counts on its own
("R4GV"), so two local groups are never added together.

## Party from Open Council Data's yearly lists (decision 37)

Some records give no party for a councillor at a meeting: North Somerset's attendance lists carry none (checked 29
November 2026: no `politicalparty` on any member at its council meeting of 24 February 2026), CoINS gives only
today's party, and minutes read from a body's own website give none. For these, `reference/lists.py` takes the party
from [Open Council Data](https://opencouncildata.co.uk/)'s yearly lists of every UK councillor (name, ward, party
and the Electoral Commission's code for the party), by decision 37's rule.

- The lists. One CSV a year from 2016, at `https://opencouncildata.co.uk/csv2.php?y=<year>`, about 19,000
  councillors each, covering England, Wales, Scotland and Northern Ireland in every year from 2018 to 2026 (checked
  29 November 2026). Each is made after that year's May elections: Camden's councillors in the list for 2022 are
  next up for election in 2026. The month each is made in isn't published.
- Where they are kept. `data/reference/open-council-data/<year>.csv.gz`, from 2017 (the list before the record's
  start). The nightly update fetches any year not held, and the newest again when its copy is over 30 days old,
  before it reads the councils; `councils lists` does the same by hand. A file that isn't the list (no such columns,
  or fewer than 10,000 councillors) is refused and the copy held is kept. Nothing is fetched while a council is
  loaded or a page is served.
- Councils. The lists name councils without "Council" ("Glasgow City", "Cambridgeshire"), which the registry's
  names match once the same words are dropped. Eight differ and are set by hand (`ALIASES`): Bradford, the City of
  London, the Isles of Scilly, Kingston upon Hull, Newcastle upon Tyne, St Albans, Wakefield and Na h-Eileanan Siar.
  Every council in the registry is in the lists for 2024 and 2026.
- Names. A record's name is matched to the one member of that council on a list it can be: the same surname and
  first name; the same surname and initial where the record or the list gives only an initial; a short form ("Bill",
  "William"; "Dave", "David"); or the surname alone where the record writes no more. Two members who both fit match
  neither, and "John" is never matched to "Jane".
- Parties. The Electoral Commission's code gives the party for the eleven largest, the list's own name for the
  rest, and any other named party is a local party under that name. "Independent / Other" (no code) is recorded as
  Independent: the lists don't tell independents from groups that aren't registered parties. A vacant seat is no one.
- A trial. North Somerset's council meeting of 24 February 2026 lists 50 councillors: 48 were given a party, and 2
  were left blank because the lists for 2025 and 2026 give them different parties.
- An authority's members. A councillor on a strategic authority's board whose home council is known but not loaded
  (Hull and East Riding of Yorkshire, for Hull and East Yorkshire) is looked up in their home council's list.
- `councils parties` works every stored record's party out again, from the labels and then the lists, without
  reading any council's site.

The repository's earlier use of the lists, to learn what councils' own party codes mean (`scripts/party_labels.py`,
`data_static/parties.csv`), is unchanged.

## Links to Where Landlords Stand: `data_static/landlords_links.csv`

Each council's page links to its pages on Where Landlords Stand, the charity's site on social landlords in England:
the council as a landlord, where it owns homes and has a profile there, and the area page listing the landlords with
homes in its area. Both sites key councils by ONS GSS code (and both use the post-2019 codes for Barnsley and
Sheffield). The file lists, for each council, the area page's name, slug and number of landlords, and the council's
own landlord page, if any (296 areas and 160 councils as landlords on 6 November 2026).

It is built by `scripts/landlords_links.py` from the Landlords repository's register (`data_static/landlords.csv`)
and that site's published figures (`data/homes-by-area.csv` and `data/landlords.csv`, from a local build or the live
site), naming area pages as that site does. Every page is checked against the build before it is written. Run it
after Where Landlords Stand's weekly update has published new figures, and commit the file: the link is a fixed
address, so this site never depends on the other being up. Where Landlords Stand links back to each council's page
here (`/councils/{gss}`).

## MPs whose seats overlap a council: `data_static/council_constituencies.csv` and `data_static/mps.json`

Each council's and strategic authority's page lists the MPs whose seats overlap it, linking to their pages on Where
MPs Stand (decision 31). `council_constituencies.csv` gives, for each council (lower and upper tier) and strategic
authority, the Westminster constituencies (2024 boundaries) with at least part of one of its wards, with each
seat's code and name and how many of the council's wards (or parts of wards) are in it: 402 councils and
authorities, 650 constituencies and 1,517 overlaps on 21 November 2026. A strategic authority's seats are its
constituent councils' (`authority_councils.csv`, not its non-constituent councils, which are outside its area); the
Greater London Authority's are those of London's 32 boroughs and the City of London. Barnsley and Sheffield are
given the codes this site uses (from 2019), which the lookup of July 2024 doesn't.

It is built by `scripts/mp_links.py` from the ONS's "Ward to Westminster Parliamentary Constituency to Local
Authority District to Upper Tier Local Authority (July 2024) Lookup in the UK" (item
`62eb9df29a2f4521b5076a419ff9a47e` on the [Open Geography Portal](https://geoportal.statistics.gov.uk/), downloaded
as CSV from `https://geoportal.statistics.gov.uk/api/download/v1/items/62eb9df29a2f4521b5076a419ff9a47e/csv?layers=0`;
the same table is the feature service `WD24_PCON24_LAD24_UTLA24_UK_LU`). Source: Office for National Statistics
licensed under the Open Government Licence v.3.0. The ONS's licences page asks lookups to carry that statement only;
the Ordnance Survey notice belongs to its digital boundaries, which aren't used. Run the script again when the ONS
publishes a new lookup (after boundary changes or a change of councils), and commit both files.

`mps.json` is the first copy of Where MPs Stand's public list of current members (`https://wherempsstand.com/api/people`):
for each sitting MP, their number, name, address on that site (`/people/<number>/<slug>`), party and seat. Seats are
matched to the lookup's by name, without accents, case or punctuation; the script prints any seat left without an
MP (none on 21 November 2026), and so does each nightly update (`"mps"` in its summary). The nightly update fetches
the list again into the data folder (`mps.json` there), and keeps the last good copy if Where MPs Stand can't be
reached or answers with something that isn't the list ([`OPERATIONS.md`](OPERATIONS.md)). A seat with no MP on the
list is named without a link; an MP is linked only if Where MPs Stand lists them.

## The Ombudsman's figures: `data_static/ombudsman.csv` (decision 72)

Each English council's page gives the Local Government and Social Care Ombudsman's figures for it, for each year
from April to March since 2018-19: complaints and enquiries decided, those investigated (the sheet's "Not Upheld"
and "Upheld" together, as the Ombudsman's own page for the council gives them), those upheld and its uphold rate,
and its compliance rate with the number of compliance outcomes recorded in the year. They come from the data sheets
of its annual review of local government complaints
(<https://www.lgo.org.uk/information-centre/reports/annual-review-reports/local-government-complaint-reviews>):
"complaints decided" and "remedy and compliance outcomes", one of each a year, read as XLSX, the one format every
year has (2023-24 on also have CSV). The averages of similar authorities and the upheld decisions per 100,000
residents that the sheets also give are left out: the site doesn't compare councils. A rate is shown as the
Ombudsman's spreadsheet shows it, a whole number per cent (the sheets store a fraction from 2020-21, the per cent
before). The file gives each row's sheet, the name the Ombudsman wrote, and the council's page on its site.

It is built by `scripts/ombudsman.py`, which matches the Ombudsman's names to the registry's by their words
(`&` for "and", without "Council", "Borough", "City" and the like; "County" is kept, so Somerset County Council is
never taken for Somerset Council), with four names listed by hand. It stops, writing nothing, if two names in a year
match one council, or a council in England has no row in the latest year. 2,504 rows, 317 councils, 2018-19 to
2025-26, on 8 December 2026. Its terms of reuse (<https://www.lgo.org.uk/copyright>, read on 8 December 2026): the
information on its site may be reused free of charge in any format, if the source and its copyright are
acknowledged, it is reproduced accurately and without amendment, it is not used in a misleading way, and not
mainly to advertise a product or service. The council's page and the small print acknowledge it ("© Commission for
Local Administration in England"). Run the script once a year, when the Ombudsman publishes its annual review
(`OPERATIONS.md`, "The Ombudsman's figures").

The data sheet is what the Ombudsman published at the time: its live page for a council can differ slightly where it
has recorded more since (a check of 48 council-years on 8 December 2026 found one figure different, Kirklees's
compliance outcomes for 2021-22, 12 in the sheet and 13 on its page).

## Licence

Council documents are the council's copyright. See decision 10 in [`DECISIONS.md`](DECISIONS.md) for how they are
used. Each council's licence statement is to be recorded in `data_static/councils.csv` as it is added.
