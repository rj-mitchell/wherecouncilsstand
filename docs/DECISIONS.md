# Decisions

The owner's product decisions for Where Councils Stand, each with its reason. They take precedence over the other
documents in this repository. Code and docs refer to them by number ("decision 9"), so numbers are never reused; a
new decision is added at the end, and one that replaces another says so.

## 1. Name and owner

The site is called Where Councils Stand. It is a Where They Stand project with its own domain, and is listed under
"In development" in the charity's application to the Charity Commission.

## 2. Coverage

Principal councils across the UK (England, Wales, Scotland and Northern Ireland) whose minutes are published
through Civica's Modern.gov or CMIS, or Northgate's CoINS, and England's strategic authorities (decision 17).
Councils on other systems are left out until there is a reader for them, and the councils page gives the reason.
A site that refuses the crawler is asked for permission, never worked around (robots.txt: decision 21).

## 3. Meetings

Full council and cabinet (or executive), including annual, budget and extraordinary council meetings, and a mayor
and cabinet. Not cabinet sub-committees, advisory panels or decisions by individual cabinet members. A council run
under a committee system has no cabinet, so its record takes the committees its constitution gives the main policy
and budget decisions, usually a policy and resources committee (`committees.py`, and `data_static/committees.csv`
where a council names them otherwise). A council that changed systems keeps whichever committees it had at the
time.

## 4. How far back

May 2018 for every council, so that coverage is even. Each council's page shows its own coverage dates. Extending
back to 25 February 2014, when English councils had to start recording named budget votes, is the next step being
considered; [`PILOT.md`](PILOT.md), "Back to February 2014", says what it would add.

## 5. First users

Independent journalists and engaged members of the public.

## 6. Code

A new repository, adapted from Where Countries Stand's and Where MPs Stand's code under the same licence. Code
shared by the Where They Stand sites now comes from wts-core (decision 24).

## 7. Neutral wording

The charity's impartiality policy applies. Minutes are summaries written by council officers, so briefings say
"the minutes record that…" and never present a summary as a councillor's own words.

## 8. Party on the date

Each councillor is shown with the party recorded at that meeting, mapped to one code per party. Named local groups
of independents or residents are local parties, not "Independent".

## 9. People named in council records

Briefings and pages are limited to councillors' own words and actions. Members of the public (speakers,
petitioners, planning applicants and objectors) and council staff are not identified, and licensing hearings are
not included. There is a published route for taking things down.

## 10. Reuse

Facts (votes, attendance, declarations, decisions) are extracted and published. Minutes are indexed in full, but
shown only as cited extracts linking to the council's own record, because they remain each council's copyright.
Each council's licence statement is to be recorded in the registry (not yet done).

## 11. Being a good citizen

One request at a time to each council, at least a second apart, with a user agent that names the site. Responses
are cached, so each meeting is fetched once.

## 12. Grouping evidence

Briefings group councils by facts recorded on the date, the same way for every party: by default by the party in
overall control (a party with more than half the members at full council) or no overall control; by region, kind
of council or council when asked. Evidence is drawn from each group in turn, at most two items from any council.

## 13. Default period

Briefings cover the last four years (the current council term) by default, with an obvious control to widen the
period back to May 2018.

## 14. Models

As on the sister sites: Claude Sonnet writes briefings (5.5, but for a day on 5.6: decisions 91 and 92) and Claude Haiku 5.5 reads the question into filters,
with server-side fallbacks on.

## 15. Vote accuracy in the alpha

Decided 6 November 2026: about 1 named vote in 100 with a councillor on the wrong side (three samples of 100,
[`PILOT.md`](PILOT.md)) is accepted for the alpha. The methodology page says so plainly, with the figures. A test set
of checked votes is built before the beta.

## 16. The mark

A town hall (clock tower, pediment, four columns and a gilt step) on a rounded Buckram-brown tile with a fine gilt
edge, drawn in the manner of Where MPs Stand's mark. It was chosen on 6 November 2026 from seven drawings, and must
stay distinct from Where Landlords Stand's mark. [`DESIGN.md`](DESIGN.md), "The mark", describes it.

## 17. Strategic authorities

Decided 6 November 2026: England's strategic authorities (the English Devolution and Community Empowerment Act
2026's term for combined authorities, combined county authorities and the Greater London Authority) are covered,
called "strategic authorities" on the site, with each one's statutory kind on its page. All 20 that exist are
covered: 16 through Modern.gov (Lancashire's, Sussex and Brighton's and Cheshire and Warrington's on a council's
Modern.gov site), and Tees Valley, Hull and East Yorkshire, Cumbria, and Hampshire and the Solent through a reader
of their own websites (`sources/docsite.py`). An authority created later is listed, with the reason it isn't yet
read, and added when it can be.

Each is keyed by its ONS `E47` code. The Greater London Authority has none, so it uses London's region code,
`E12000007`, and the authorities created in 2026 use a stated provisional key until ONS publishes one. Each
authority's page and its constituent councils' pages link to each other, with dates
(`data_static/strategic_authorities.csv`, `authority_councils.csv` and `mayors.csv`).

## 18. Strategic authorities' meetings

The authority's main board or cabinet, including budget meetings; the mayor's decisions, where they are published
as decisions in its meetings system; and its overview and scrutiny committees. From May 2018 or the authority's
creation, whichever is later. They are chosen per authority in `data_static/committees.csv`, with the reason for
each (`committees.py` has the rules). Not audit, standards, appointments, advisory boards, joint committees with
other bodies or police and crime panels.

## 19. Control of a strategic authority, and briefings

Strategic authorities are in briefings. For one with a mayor, "control" is the mayor's party on the date, always
labelled as the mayor's ("mayor: Labour", "authorities with a Labour mayor") and never mixed with councils' party in
overall control, because a mayoral authority can decide nothing without its mayor. One without a mayor (or between
mayors) is "no single party": its members are appointed by its constituent councils, each with the same say, so no
party has control. Filters: nation England, the region it sits in (Greater Lincolnshire spans two and is placed in
the East Midlands, where most of its people live), and the kind "strategic authority". A briefing's balance treats
an authority as one body: at most two items from each.

## 20. Strategic authorities' members

Board and committee members are shown with their role (the mayor, constituent member, non-constituent member,
substitute, co-opted member) and their party on the date from their home council's record where the site has it,
otherwise from the authority's own record, saying which. Only councillors, London Assembly members and the mayor
are named: Assembly members are elected, so they are named as councillors are, with the GLA's record of their
party. Appointed members who aren't councillors (business board chairs, independent and co-opted members) are
counted but not named, and their names are removed from the minutes, as decision 9 does for everyone who isn't a
councillor.

## 21. Robots.txt

Decided 6 November 2026: robots.txt isn't treated as a barrier to councils' and authorities' public records,
because a blanket barrier to open data is unreasonable. `[robots] obey` in `config/settings.toml` is off, so no
reader obeys robots.txt's rules; the setting and the code that obeys them are kept and tested. Whatever the setting,
any `Crawl-delay` a site asks for is honoured, the crawler names itself, requests are one at a time at least a
second apart, and a site that refuses requests (a 403, a bot check) is asked, never worked around. A council marked
`robots` in the registry by hand is not read, and anything stored for it is kept but withheld. No letters are sent
about robots.txt.

## 22. Corrections and the right of reply

The charity's corrections and right-of-reply policy (impartiality policy, section 7) is built into the site, in
the family's words (the charity's glossary).

An "If you're named" page (`/named`, linked from the corrections and About pages) serves
councillors (mayors and London Assembly members included), councils and strategic authorities, and anyone acting
for them. It sets out three routes: "Something is wrong" and "You've been characterised unfairly" through the report
form (`/corrections?kind=error`, `?kind=unfair`), and "Add a statement in your own words" through its own form
(`?kind=statement`). Members of the public have the takedown route (`?kind=takedown`), which is dealt with first.

Corrections cover the site's labels, groupings and connections as well as briefings: a councillor's party on the
date, which side of a named vote they're shown on, a council's control and an authority's mayor's party, members by
party, an authority member's role and home-council party, the links between authorities and their councils and to
Where Landlords Stand, coverage labels, and how briefings group councils. The corrections page and the named page
say: "We reply within 5 working days, and decide within 20 working days."

A statement (policy 7.2) is up to 150 words, with the author's name and role, about one item (a council's page, a
named vote or a saved briefing), with an optional link to the record and an email address to confirm who sent it.
It waits until the owner has confirmed the sender, and is then published as written or declined with reasons; its
author can have it updated or withdrawn at any time ([`OPERATIONS.md`](OPERATIONS.md), "Statements under the right of
reply"). It is shown after its item and on the council's page, headed "Statement from [name], [date]" and followed
by "In their own words. Not checked or endorsed by Where Councils Stand.", in a panel set apart from the record.
Councillors have no pages of their own, so a councillor's statement goes beside a vote, a briefing or their
council's page, and is gathered on the council's page.

Statements are never part of the record: never given to the AI model, never in the search index, a page's
description or its structured data, and the code that builds the record and briefings doesn't read the site's own
database. The confirming address is kept while a statement is waiting or shown, and deleted three months after it
is withdrawn, declined or removed, as the privacy notice says.

## 23. Briefings compared with a general AI chatbot

Decided 13 November 2026: readers are told plainly why the site's briefings are more reliable than a general AI
chatbot's, in the family's words (the charity's glossary, "AI briefings"). On the home page, beside the question box,
one line is always shown, with a disclosure, "How the briefings are checked", that opens to five short points and a
link to the methodology. The About and methodology pages give all seven points at more length, from one file
(`web/partials/why.html`). No product or company is named, and nothing is said about what others get wrong.

Every claim must be true of this site's code and settings, and is checked again before it is changed: the model is
given only the record (rule 1 of the instructions in `rag/prompts.py`; `rag/answer.py` sends only the passages found
and the question); citations and quotations are checked (wts-core's checks, with this site's rules in
`rag/checks.py`); minutes are read every day (`deploy/councils-update.timer`); "No records found" (`rag/pipeline.py`,
`rag/prompts.py`); evidence from councils run by different parties (`rank/evidence.py`, decision 12); from May 2018
(`config/settings.toml`, decision 4); open, free and without tracking (the methodology, terms and privacy pages).
Nothing is counted when the disclosure is opened.

## 24. The shared package, the corrections log, and hiding a page

Decided 14 November 2026: the site runs on wts-core, the Where They Stand sites' shared package, installed as the
wheel of a tagged release with its `cli`, `offsite` and `ai` extras. wts-core provides the settings loader, the
state database and its backups, limits and spending, the answer cache and saved briefings, the flow of a question,
the checks on briefings, reports and statements, the model client, the embedders and the search index's store. What
stays in this repository is the councils' record and how it is read, the search and its balance across councils,
the instructions to the model, the words on every page and in every message, the limits and prices
(`config/settings.toml`), and this site's honorifics, evidence-note rule and list of loaded words (`rag/checks.py`).

Readers saw no change from the move except the two additions below, and the parity tests hold the site to what its
own code gave before (`tests/golden/`, `tests/test_parity.py`). The checks on briefings never weaken. The state
database's rows were carried over once, with a way back until 1 February 2027
([`OPERATIONS.md`](OPERATIONS.md), "The move onto wts-core, and going back").

The site gains two things the impartiality policy (section 7) asks for:

- A public corrections log, on the corrections page and at `/api/corrections`: each withdrawn briefing with the
  reason given, and each report closed with a note written for the log, newest first. It never shows a withdrawn
  briefing's question (it may name someone who isn't a councillor), anything a reporter wrote, or why a statement
  was removed.
- Hiding a page while a concern is decided (policy 7.3, which the "If you're named" page promises): a named vote, a
  council's or authority's page, or a saved briefing can be hidden, with a note in its place, and is left out of
  lists, the sitemap, search and the sources of briefings written meanwhile ([`OPERATIONS.md`](OPERATIONS.md),
  "Hiding a page").

For the owner, the site also gains a record of each briefing (how it ended, how long it took, what it cost, what
the checks found; nothing that identifies a reader; kept 13 months), `councils stats`, a weekly report with alert
thresholds that start unset, the nightly `councils tidy`, `councils restore`, `councils eval`, and `/api/check` for
the family's nightly check. The privacy notice says what each keeps. The site keeps no separate note of failed
questions, counts no reader's reports or statements, and sends no token counts to the reader.

## 25. wts-core 0.3.0

Decided 16 November 2026: the site moves from its old code straight to wts-core 0.3.0. Readers see no change
(`tests/golden/`, `tests/test_parity.py`), and no sentence of the privacy notice changes. What is kept narrows,
within what the notice already says: a spending row keeps which visitor it was for, and at what time, for its own
day only; the record of each briefing keeps only the hour; and the nightly tidy and backup delete what is due even
on a night when nobody asks anything. Going back to the old code without the undo script is noticed, and the new
code refuses to start until it is mended ([`OPERATIONS.md`](OPERATIONS.md), "Going back, and coming forward
again").

## 26. Every point to check is marked

Decided 13 November 2026: every result of the checks that a reader should see is shown. Text whose citations all
failed the check against the minutes is marked as unsupported text is, with "Not supported by a cited source", and
the notice under the briefing says a citation failed and was removed. A quotation not found word for word in the
minutes cited for it is marked with a wavy amber line and "Not found word for word in the minutes cited for it",
screen readers are told the same straight after it, and a notice under the briefing says how many there are. The
methodology page says so, and the accessibility check (`scripts/a11y.mjs`) fails if a point to check is not marked
or explained. The same fix is made on the sister sites. Readers see more passages and quotations marked, never
fewer.

## 27. A council's control is not a speaker's party

Decided 19 November 2026: the owner decided that briefings show both a council's control and the party of whoever
made, moved or proposed each point, so that a point is never attributed to the party in control when someone of
another party made it. An audit had found a remark by Doncaster's directly elected Labour mayor about a Section 114
notice under a heading of Reform UK control. Grouping and balance stay as decision 12 has them; the labelling changes.
Each source's title gives the council's control and each councillor the passage names with their own party on the
date, marked "not the party in control" where it is another party (at a strategic authority, "not the mayor's
party"); where the council has a directly elected mayor and the passage speaks of a mayor, the title gives the mayor
and their party too. The instructions (rule 12) forbid presenting a point as the controlling party's unless its
speaker belongs to that party, and grouping by control names each council's control and, where they differ, the
speaker's or the mayor's party ("Barchester (Reform UK control; directly elected mayor: Labour)"). The list of
sources gives the people in each passage with their party under the group's heading, and the methodology page says
so. The site holds no list of councils' elected mayors: one is read from the council's own attendance lists (an
elected, executive or city mayor's title, or "Mayor" and a name at a cabinet meeting), so a mayor whom a council's
lists don't title as such is not given, and "the Mayor" alone in minutes is not taken to be them, since a council
may also have a civic mayor. Briefings written under the earlier instructions are not served again (instructions
version 4).

## 28. What a named vote is called

Decided 19 November 2026, at the owner's request after an audit of how search engines read the site: each named
vote's page has a title, heading and description of its own. Many agenda items hold several named votes (a budget
and its amendments), and every one of them had the item's title, so search engines treated them as copies of one
page and showed only one. A vote's label says what it was on, in the minutes' own terms ("Amendment 7", "Amendments
3 and 5", "Amendment by Cllr Webb", "Substantive motion"), read as the page is served from the words just before the
vote in the item's minutes, or in its stored extract where the minutes can't be matched (`api/titles.py`). It is read
only where those words say so plainly; otherwise the vote is called by its place, "Vote 2 of 4 on this item", and
two votes on one item never share a label. A vote alone on its item has no label unless it says more than the
item's title (an amendment, a substantive motion). Who moved an amendment is named only if they are a councillor at
that council and nothing the rules of decision 9 remove is in the label. The title gives the label, the result and
count (left out where the result the minutes give contradicts the count), the item, the council and the date in
about 70 characters, an item in capitals in sentence case; a budget or council tax item's single vote is "How
councillors voted: …". Nothing in the record changes, and the site still gives no amounts of council tax.

## 29. Rebuilding the search index waits for the server's update lock

Decided 21 November 2026, in the review of that day (A2 in the charity's review plan): `councils index` and
`councils embed`, which both write the search index's state file, take the server's update lock, `/var/lock/wheretheystand-update.lock`, before it writes anything, as every site's nightly
update does. On 19 and 20 November an index run by hand and the nightly update ran together for ten hours, and both
wrote the search index's state file. Like the update, it waits for the lock rather than fail: it says it is waiting,
what holds the lock and how to see who, and carries on by itself when the lock is free, so that an index run the same
day as a suppression (decision 9) still happens without anyone coming back to start it. It does not wait when the
lock cannot be opened at all: in the server's containers the lock is the server's file, mounted read-only by
`deploy/docker-compose.yml`, and if it is missing the command does nothing and exits 1, saying how to put it right,
rather than run unguarded. On a developer's machine with no `/var/lock`, it runs without a lock.

## 30. Search engines see what readers see

Decided 21 November 2026, in the review of that day (A1 and A2 in the charity's review plan), following Where MPs
Stand's decision 40: the charity's new nightly crawler check (A2), which draws each page in Chromium with every
request robots.txt closes blocked, as Google's renderer blocks it, found the list of councils, a council's page and a
named vote's page showing crawlers "Failed to fetch" in place of their content. The server writes each of those pages'
content into it, but the page's script then fetched the record from `/api/councils` or `/api/votes`, which robots.txt
closed, and replaced the server's text with the error. Readers saw the pages as they should be. This is about the
site's own robots.txt, not councils' (decision 21).

- robots.txt (`web/public/robots.txt`) allows the free, read-only addresses the pages are drawn from: `/api/meta`
  and `/api/councils` (the home page), `/api/councils` and `/api/councils/<code>` (the list and each council),
  `/api/votes/<id>` (each named vote), `/api/status` (the status page) and the published statements beside a page,
  `/api/statements?…`, asked for with a query. Everything else under `/api/` stays closed, and so does anything added
  there later until it is listed: briefings, questions and searches, which cost money; the address that takes a new
  statement, which has no query, and every other address that writes; and the check token's address. Hidden pages
  stay hidden at every address (decision 24).
- A page the server writes its content into keeps that content if the record can't be fetched: the script draws the
  page only once the record has come, and otherwise leaves the server's text as it is, with no error. Only a page the
  server sent no text into says what went wrong (`web/src/draw.tsx`, which the list of councils now uses too).

## 31. The MPs whose seats overlap a council

Decided 21 November 2026, in the review of that day (C1 in the charity's review plan, and the owner's choices
recorded there): a council's page lists "MPs whose seats overlap this council" (on a strategic authority's page,
"this authority"), each MP linking to their page on Where MPs Stand (`/people/<number>/<slug>`), under that site's
name and its spine, so the reader knows they are moving to another site. Where MPs Stand lists the councils that
overlap each MP's seat and links back.

- The seats come from the ONS's "Ward to Westminster Parliamentary Constituency to Local Authority District to Upper
  Tier Local Authority (July 2024) Lookup in the UK" (Open Government Licence v3.0): a council overlaps a seat when
  at least part of one of its wards is in it. They are kept in `data_static/council_constituencies.csv`, built by
  `scripts/mp_links.py`, which names its source, for every council, lower and upper tier, and every strategic
  authority: an authority's seats are its constituent councils' (not its non-constituent councils', which are
  outside its area), and the Greater London Authority's are those of London's boroughs and the City of London. The
  ONS asks lookups to carry only "Source: Office for National Statistics licensed under the Open Government Licence
  v.3.0", with no Ordnance Survey notice, so the terms page, the README and `DATA.md` give that statement.
- Each seat's MP comes from Where MPs Stand's own public list (`/api/people`), matched by the seat's name without
  accents, case or punctuation. The script keeps the first copy with the code (`data_static/mps.json`) and prints any
  seat left unmatched (none on 21 November 2026). The nightly update fetches the list again and keeps the last good
  copy if Where MPs Stand can't be reached or answers wrongly ([`OPERATIONS.md`](OPERATIONS.md), "The steps of a
  run"). Nothing is asked of another site while a page is served.
- An MP is linked only if Where MPs Stand lists them; a seat it lists no MP for is named without a link. The seats
  are listed in order of name, so a reader finds their own; the MP's party is the one Where MPs Stand gives.
- The list is shown after the council's members and party in control, and before its named votes, on every
  council's page, covered or not. It is not in the page's description or structured data.
- Every link to a sister site shows the spine as the family kit's footer shelf draws it, taken from the kit's
  `shelf.html`, never drawn here. The offer of the same question on Where MPs Stand is made only under a written
  briefing: not under "No records found", an error, or the sources alone (sources only, or over a limit).

## 32. The latest named votes on the home page

Decided 21 November 2026, in the review of that day (C3 in the charity's review plan): the home page lists "Latest
named votes", the 20 newest named votes across every council and strategic authority (at most two from any one
council since 4 December 2026: below), so that a first-time visitor or a search engine finds the record on the first
page, not only a question box. It is made from the record by the
server, with no AI, and written into the page's HTML outside the app's root, so readers with and without scripts
and search engines see the same list.

- Each vote has its own page's heading (its label among the item's votes and the item, decision 28), so votes on
  one item are told apart as on their pages; then the council, the date in full and the result with the counts as
  the record has them, each side named as on the vote's page ("For the motion" in a Scottish division). Where only
  one side could be read, only that side is given, and the list says so. A result the count contradicts is left
  out, as in a vote's title. Each links to the vote's page.
- Newest first by the date of the meeting; votes on the same day by council, each council's in the order its page
  lists them. Votes hidden while a concern is decided (decision 24), and councils withheld, are left out.
- It is made from what is kept for each council's own pages, which are kept until that council's own files change
  (pull request #11; [`OPERATIONS.md`](OPERATIONS.md), "Built to keep working"), and the list itself is kept until
  the record, the suppression list or what is hidden changes. If it can't be made, the page is sent without it.
- It comes after the question box and the questions to try, never before them (the family's glossary: nothing
  pushes the question box down).

Changed by the owner on 4 December 2026, after the pros and cons were put to them (the UX audit of December 2026,
decision 51, had suggested it): the list gives **at most two votes from any one council**, a strategic authority
counting as a council. It is still 20 votes in all, newest first by the meeting's date, votes on the same day by
council; once a council has two in the list its further votes are passed over and the places go to the next newest
votes of other councils. Of a council's votes on one day, the two taken are the first its page lists. Everything
else above stands. "The 20 newest across every council" had been a detail of the review plan of 21 November 2026,
not a choice the owner had weighed. The list's sentence says "The newest named votes in the record, at most two from
any one council or strategic authority, newest first" (it had said "The 20 newest named votes"); its heading,
"Latest named votes", is unchanged. These words and the choice of a council's two on one day are the implementer's
(4 December 2026). `Data.latest_votes` (`per_council`) and `LATEST_PER_COUNCIL` in `api/app.py`;
`tests/test_sisters.py`.

## 33. A saved briefing's title is the site's own

Made on 18 November 2026 (in the code, `plaintext.briefing_title` and `format.ts`'s `briefingTitle`), and written down
here on 21 November 2026, when the share cards of decision 34 needed it, as Where MPs Stand's decision 36 and Where
Countries Stand's decision 7 have it: a reader's question can say anything, so it is never the site's headline. A
saved briefing's page title, link preview and share card say "Briefing from council minutes, 18 November 2026"; the
question is shown in the page, labelled "Asked by a reader". A statement about a briefing is labelled with the same
title. Saved briefings stay out of search engines (`noindex`).

## 34. Checked briefings: the checking shown as design

Decided 21 November 2026, carrying out the charity's review plan of that day, Part B (B1 to B6), in the direction the
plan chose (B, "ledger"), with the family kit 2.1.0's `briefing.css` and the markup, words and behaviour of the
charity's `family/BRIEFINGS.md`. It changes decision 26's marks, not what is marked: every point to check is still
shown, and more plainly.

- **The strip (B1, B3).** At the top of every briefing, under "Briefing written by AI", a band in the site's cloth
  titled "Checked against the council minutes", with three counts in words: citations matched to the record,
  quotations found word for word, and sentences without a source. Its counts are wts-core's `check_counts` on the
  answer as shown; a count with a point to check says "To check" and links to the first one. It replaces the notices
  under the briefing; "How this briefing was checked" at the end keeps the verifier's own counts and is linked from
  the strip.
- **The marks.** A quotation found word for word is set in the minutes' typeface on the record's highlight with
  "✓ word for word"; one not found has a wavy underline and "Not found word for word". Text with no source (and text
  whose only citation was removed) has a dotted underline, "No source" in words on the first, and is always shown,
  never hidden and never grey. Each mark has words for screen readers after it, in this site's terms ("found word
  for word in the minutes of source 3", "not found word for word in the minutes cited for it").
- **Chips (B1).** After each cited passage, a chip in place of "[3]": the number, the council, the meeting (full
  council, cabinet, or the committee's own name) and the date in full, separated by commas. It is named by its own
  words, with no `aria-label` (WCAG 2.5.3).
- **The record beside the briefing.** On screens 64rem and wider, the passage of the cited minutes sits beside the
  briefing as a page of minutes (the council, the meeting and date, who the passage names with their party on the
  date, the item's number and heading, the passage with the quoted words highlighted, and a link to the council's own
  minutes), open from the start on the first source and following chips and the scroll, joined to the chip by a
  line. On narrower screens a chip opens the same slip in a sheet that holds focus until it is closed.
- **The display rule (B1).** Every answer a reader is shown (a new briefing's final event, a cached one, a saved one)
  passes through wts-core's `quotes_beside`: a quotation found word for word in the minutes cited straight after it
  is shown as those minutes' quotation, never as text with no source. Saved and cached copies keep the verifier's
  own segments. Separately, the instructions now tell the model to attach each citation to the claim and its
  quotation, never to a date beside them (INSTRUCTIONS_VERSION "5"), so briefings written under "4" are written
  again rather than served from the cache.
- **The wait (B6).** While a briefing is written, the page shows its stages from the stream's real events in order:
  the family's spines until the question is read; the question as read, in large chips from the plan's own
  filters; each record found arriving as a page of minutes into a pile, with a running count and then the search's
  own summary; "Writing from these N records only. The AI may use these and nothing else.", each card marked "Cited"
  as its citation arrives; then the strip's counts running up through the real results before the pile settles into
  the record. Nothing is invented and nothing waits for an animation; the finished text is shown at once. One status
  region says each stage once; with reduced motion the stages are the same, without movement.
- **Sources only (B4, B6).** "Sources only (no AI)" is a second button beside "Ask", an equal choice, in place of a
  check box. It shows the first two stages, then the list of sources.
- **The home page (B4).** The grey box about the checking gives way to a static proof in the page's HTML, which works
  without scripts: the three steps, a sentence with a record quotation and its chip beside the passage it came from,
  the same words highlighted and joined by a rule, and a link to the methodology. No saved briefing is kept in this
  repository, so the quotation and the passage are a genuine minute from the site's test record (Glasgow City
  Council, City Administration Committee, 25 January 2024, item 2; `tests/fixtures/coins/glasgow_minutes_19226.pdf`),
  labelled "From the minutes of Glasgow City Council, City Administration Committee, 25 January 2024"; the page says
  that the words around the quotation show how a briefing reports minutes. The line under the question box and its
  disclosure, "How the briefings are checked", stay (decision 23), now under the box rather than in a grey panel
  beside it. The proof is hidden once a briefing is shown.
- **Share cards (B5).** A saved briefing with a written answer has its own `og:image`, `/b/<id>/card.png`, drawn once
  by wts-core's `adapters.cards.briefing_card` in the site's cloth with the site's icon, the neutral title of
  decision 33, the strip's three counts in words and the day it was prepared, and kept on disk
  ([`OPERATIONS.md`](OPERATIONS.md), "Share cards of saved briefings"). Fonts are Source Serif 4 and Source Sans 3,
  copied with their licences into `data_static/fonts`.
- **Print and exports.** Printed, the strip is outlined in black, chips print as "[3]", the record and the wait are
  left off, and the list of sources is the numbered reference list. The site has no Word export, so there is nothing
  more to change.
- **Kit and CI.** The site takes wts-core 0.4.0 with its `cards` extra and the family kit 2.1.0, and CI now runs the
  shared kit check at that version. Two small rules are the site's own, around the kit's parts: a council's long name
  gives way to the date on a card in the pile (the kit's cards were drawn for short UN symbols), and the four stages
  take two rows on a phone.

The prototype the design was chosen from is in the charity's repository (`family/prototypes/checked-briefings/`) and
published at https://claude.ai/artifact/MrYFRm3pmhdi7n1uhZ2pKR. Screenshots at phone and computer widths, light and
dark, are in [`screenshots/2026-11-checked-briefings/`](screenshots/2026-11-checked-briefings/): the saved briefing in
them is the made-up record's (`scripts/fixture_site.py`), written by hand and checked by the site's own checks, and
the wait is that briefing's events replayed.


## 35. Topic briefings

Decided 21 November 2026, carrying out the charity's review plan of that day (C3, step 6; the owner's answer 10, "yes,
both sites"), and modelled on Where MPs Stand's topics: ten standing questions, each with a page of its own at
`/topics/<slug>` holding a checked briefing written afresh every week, so that a first-time visitor or a search engine
finds real, checked briefings to read without asking anything. The topics are in `config/topics.toml`; the code is
`src/councils/topics.py`, `api/topic_pages.py` and `api/checked.py`.

- **The topics.** Chosen across what councils do, from the money (council tax and budgets) through the services
  people use most (adult social care; housing and homelessness; special educational needs and school transport;
  roads, potholes and traffic schemes; bins, recycling and waste) to how places change and are run (planning and new
  homes; climate and net zero; local government reorganisation and devolution), and one that many councils debated
  in 2025 and 2026 though it is not a service of their own (accommodation for asylum seekers). Each is a
  subject councils of every party decide on and argue over from more than one side: spending and savings, building
  and protecting land, schemes some residents want and others oppose, and whether hotels and housing should be used
  for asylum seekers. Each is something council minutes record (full council and cabinet, and strategic authorities'
  boards and scrutiny committees), so the record can answer it. Topics that are mostly national (the NHS, schools'
  own budgets, policing) are left to Where MPs Stand.
- **The wording.** Every question is "What have councils discussed and decided about … over the past twelve
  months?": it asks what the minutes record, names no party or side, and presumes no answer ("climate change and net
  zero", not "the climate emergency"; "accommodation for asylum seekers", not "asylum hotels"). A test holds every
  question to that form. The evidence is balanced across councils run by different parties, as for a reader's
  question with no filters.
- **The reading of each question is fixed.** Each topic gives its own search, in the vocabulary of council minutes,
  and its period (twelve months back from the day it is written), and the briefing is written from that plan: the
  model does not read the question. Every week searches for the same thing, the reading costs nothing, and a change to
  what a topic covers is a reviewed change to the file.
- **Written through the same pipeline and checks as a reader's briefing, never weaker.** `councils topics refresh`
  runs the site's own pipeline (the same search, instructions, model and every check) and keeps each briefing as a
  saved briefing, so it has its own address and can be withdrawn, hidden while a concern is decided, or reported like
  any other, and is shown through the same rules (the current checks, the display rule of decision 34, what may be
  shown). Pages and councils hidden while a concern is decided are left out of its search, as for a reader. A topic is
  written again once its briefing is six days old; one whose search finds exactly the passages its current briefing
  was written from is not written again. A briefing that fails, or a search that finds no records, leaves the last
  good briefing in place; two failures in one run stop it, since the same cause would stop the rest. The site's own
  table `topic_versions` says which saved briefing is each topic's current one; a withdrawn one is passed over.
- **Cost.** A briefing on the real record costs about $0.07 (the test set's run of 19 November 2026,
  `docs/EVALUATION.md`: $2.116 for 31 questions), and a topic's has no reading of the question to pay for, so ten a
  week cost about $0.70, about 55p at £1 = $1.27 (Where MPs Stand's `docs/COSTS.md` rate), and about £2.40 a month:
  within the plan's £1 to £2 a week. Every call is recorded in the spending record (kind `topic`) and counted against
  the site's daily and monthly caps; before each topic the caps are asked, counting the briefing about to be written
  at its estimate, and the run stops when a cap would be reached. A run also stops once it has spent `[topics]
  max_run_usd` ($2, about £1.60), whatever the caps allow.
- **When.** Every Sunday at 21:43 UTC (`deploy/councils-topics.timer`, installed by `deploy/update.sh` with the
  other timers): a quiet evening hour, many hours after the day's update (03:17, which can wait on other sites' jobs
  into the afternoon) and before the next, so the week's minutes are in. It writes saved briefings in the state
  database, as the site does all day, and only reads the search index, so it does not take the server's update lock
  (decision 29). A failure or an early stop exits 1, and the alert email is sent.
- **Indexed.** A topic's page is listed by search engines, with its own title, description, canonical address and
  breadcrumbs, once it has a briefing to show; not before, nor while its briefing is hidden. Readers' saved briefings
  stay out of search engines (decision 33, and the owner's answer 1 in the review plan: "only the record's own pages,
  and MPs' curated topics, are indexed"; answer 10 extends curated topics to this site). A topic briefing's own
  address, `/b/<id>`, stays `noindex`, as every saved briefing's does, and says which topic it is, not "Asked by a
  reader".
- **Written by the server, in full.** The topic's page is the briefing in the family's checked design (decision 34),
  written into the HTML by the server: the title, the question, the day it was prepared and the records it was
  written from (how many, from how many councils and meetings, between which dates), "Briefing written by AI", the
  strip, the text with its record quotations, chips and marks of text with no source, "How this briefing was
  checked", the sources, and the earlier weeks' briefings at their own addresses. Crawlers and readers without
  scripts read exactly what everyone else does. The page's script only adds the record beside the briefing on wide
  screens, and the sheet on narrow ones, from the sources written into the page as data, so it fetches nothing.
  `api/checked.py` is the server's copy of the app's renderer; a test compares the two, element by element.
- **Share card.** A topic's page has its own card, drawn once like a saved briefing's (decision 34) with the strip's
  counts and the day it was prepared, titled with the topic's own question: the family's `BRIEFINGS.md` says "a
  curated topic's card has the topic's own question" (Where MPs Stand titles its cards with the topic's title). The
  question is the site's own words, never a reader's, so decision 33 is kept.
- **Found from the home page, the menu and the sitemap.** The home page lists each topic with a briefing, with the day
  it was prepared, before the latest named votes and after the question box and the proof (decision 32: nothing
  pushes the question box down). The menu gains "Topics", after "Ask", as Where MPs Stand's has it (the family's
  glossary limits footer links, not the menu); on a phone the five links keep to one line (four links since
  decision 44, when Methodology left the menu). The sitemap has a `topics.xml` with `/topics`, dated by its newest
  briefing, and each topic with a briefing, dated by the day it was prepared.

## 36. Measurement for Google Ad Grants, built and switched off

The charity will apply for Google Ad Grants once it is registered, which needs the Google tag on the sites to count
conversions (the charity's review plan of 21 November 2026, Part D, and the owner's answers 3 and 8: "build it now,
switched off"; its `family/MEASUREMENT.md`, and the checklist `plans/2026-11-21-ad-grants-checklist.md`). It is built
now and off, as on Where Landlords Stand (its decision 20), so the site is what it was until the owner turns it on
(22 November 2026):

- **The switch** is `[ads] measurement` and `tag` in `config/settings.toml`, false and empty; on the server
  `COUNCILS_ADS_MEASUREMENT` and `COUNCILS_ADS_TAG` in `deploy/.env` (wts-core's environment settings), so it can be
  turned on without a change to the repository. Measurement is on only with the switch on and a tag of Google's form
  (`AW-`, `G-` or `GT-` and letters and digits); anything else is off.
- **Off**, every page is sent as it is built, byte for byte as before but for the family kit's version comments and
  its inert `data-wts-conversion` marks (and `data-wts-briefing` beside the mark at the end of a topic's briefing).
  The kit's sync copies `measure.js` into `web/public/family` with its other files, so it is at `/family/measure.js`,
  but no page loads it.
- **On**, the server adds to every page it sends (the pages it writes, the pages sent as built, the 404 page) the
  kit's `measure.js` in the head, with this site's conversions, and "Measurement choices" on a line of its own after
  the footer's notice: it is a control, not a page, so the footer keeps the glossary's six links. Nothing is added to
  the build: the pages are built once and the switch is read when the site starts, so turning it on or off is a
  restart, not a new image.
- **The privacy notice** while measuring is `web/privacy-measurement.html`, held beside `web/privacy.html` and built
  with the other pages, served at `/privacy` only while measuring and never at an address of its own or in the
  sitemap (it is one of the app's templates). It is a draft in the glossary's "once registered" words, naming Google
  as an independent controller under the Google Ads Controller-Controller Data Protection Terms. The site refuses to
  start with measurement on while it still says `NNNNNNN` for the charity number or "(draft" in its date.
- **What is measured**, and nothing else (no page views, never a question): a finished briefing read to the end
  (`briefing_read`: "How this briefing was checked", which ends every written briefing, comes into view, once for
  each briefing, marked with the briefing's id); a source opened (`source_opened`: a source chip, the slip's link to
  the council's minutes, a source's link in the list of sources, a named vote's link to the item in the minutes, and
  a council's latest meetings); the Donate link in the kit's shelf (`donate_click`); and a report or statement sent
  (`report_sent`: the forms call `window.wtsMeasure?.conversion("report_sent")` once the site has received it; they
  need JavaScript, so there is no thank-you page to mark). The site offers no downloads, so it has no `download`,
  and its banner does not name one.
- **The content security policy.** This app sends none of its own: on the shared server Where MPs Stand's front door
  sets every site's, and its policy would block the Google tag. Its change is prepared as the charity's
  `family/front-door-measurement.patch` (and Where MPs Stand's own measurement work), used for each domain in
  `MEASURED_SITES`; `wherecouncilsstand.com` joins that list only when the owner turns this site on
  (`docs/DEPLOY.md`, "Measurement").

## 37. Party from Open Council Data, where the record gives none

Decided 29 November 2026 (the charity's plan of that day, `plans/2026-11-29-councils-coverage-plan.md`, draft A).
Where a body's own record gives no party for a councillor at a meeting, the party is taken from Open Council Data's
yearly lists of councillors. The body's own record is always used where it gives one.

- **The rule.** Each list is made after its year's May elections, so it stands for the council year that begins
  then. A party from the lists is used only where the list for the meeting's council year and the list for the next
  agree. A councillor on only one of the two (elected at a by-election during the year, or gone by the next May)
  takes that list's party. A meeting in the newest year takes the newest list's. Where the two lists differ, the
  party is left blank, never guessed.
- **What counts as no party.** An attendance record with no party label at all. A label the rules can't read is
  still the council's own record, and is left for `scripts/party_labels.py`.
- **How it is shown.** `party_source` is "Open Council Data", and the label is the party's name as the list gives
  it. The council's page, each of its named votes and its line on the councils page say that parties are as Open
  Council Data lists them for the year. A council whose parties come mostly from the lists can be rated as fully
  read.
- **Independents.** The lists give "Independent / Other" for independents and for groups that aren't registered
  parties, so both are recorded as Independent. Named local parties keep their names (decision 8).
- **Party in control** is read as for every other council, from full council's attendance (decision 12).
- **A strategic authority's member** whose home council isn't loaded, and whose party the authority doesn't record,
  takes the party the lists give at their home council (decision 20's order: the home council's record, the
  authority's, then the lists).

Reason: these councils' minutes name who was present and how they voted, and without a party the site can't group
that evidence as it does everywhere else. A yearly list is right for nearly every councillor, and the rule of
agreement leaves out those who changed party in the year. The limit is that a list is the party for the year, not
the day: a councillor who changed party between the May elections and the day the list was made is shown with the
new party for the weeks before the change. The methodology page says so.

## 38. Wales's corporate joint committees

Decided 29 November 2026 (the charity's plan of that day, draft B). Wales's four corporate joint committees (North
Wales, Mid Wales, South West Wales and South East Wales), set up from 1 April 2021 under the Local Government and
Elections (Wales) Act 2021, are covered. They are the nearest Welsh equivalent to a strategic authority, so they are
listed after the strategic authorities and read as one on a council's site is, and the site calls each a corporate
joint committee, never a strategic authority.

- **Meetings**: the committee itself and its overview and scrutiny committee, from its first meeting, each named
  in `data_static/committees.csv`. Not its sub-committees for planning, transport, economic well-being, governance
  and audit or standards, nor the growth deal boards that sit beside it.
- **Where they are read**: on a host council's Modern.gov site (Gwynedd's, Powys's and Neath Port Talbot's). South
  East Wales's own meetings aren't on a council's site, so only its joint overview and scrutiny committee is read,
  from Rhondda Cynon Taf's, and its page says so.
- **Control** is "no single party" (`CJC:NONE`): its members are its councils' leaders. In briefings its evidence
  is grouped as "Wales's corporate joint committees", apart from councils and from strategic authorities.
- **Members** are named and given a party as decision 20 says, with one stricter rule. The host sites list chief
  executives among the members, with the council they work for. So a member is named only with a councillor's
  title, or a party on the site, or where their home council's stored record or Open Council Data's list for the
  year (decision 37) has them as a councillor. Anyone else, a national park authority's member among them, is
  counted and not named, and their name is removed from the minutes.
- **Keys**: no ONS code was found for them, so each has a provisional key (`SA-CJC-NORTH-WALES` and so on), shown
  as provisional on its page.
- Where minutes are published in Welsh and English, the English text is read.

Reason: a user organisation asked for the strategic authorities because decisions are moving to them from councils;
in Wales those decisions (strategic planning, regional transport, economic well-being) sit with these committees.

## 39. Coming and abolished bodies

Decided 29 November 2026 (the charity's plan of that day, draft C). A strategic authority or council that has been
agreed but not yet created is listed with its expected date and the reason it isn't read, and is read from its first
meeting. An area still in talks isn't listed. A council that is abolished keeps its pages and its record, marked
with the date, and links to its successors, which link back. A council designated a single foundation strategic
authority shows the designation on its own page.

Built so far (29 November 2026):

- The two strategic authorities agreed but not created, Greater Essex, and Norfolk and Suffolk, are in
  `strategic_authorities.csv` with the category "agreed" and the reason. Each has a page; neither is counted among
  England's 20, and no council's page says it is part of one until it is created.
- East Surrey Council and West Surrey Council, shadow councils since May 2026 that take over on 1 April 2027, are
  listed (`councils_extra.csv`). West Surrey's full meetings are read now, from Guildford's meetings site; East
  Surrey's are on Surrey County Council's, which refuses the server, so it waits for Surrey's answer.
- Surrey County Council and its eleven districts each say on their page that they are to be replaced, on what day
  and by which council, and the new councils say what they take over from (`successions.csv`). After the day, the
  wording changes and the record stays.

Still to build: the single foundation designation, and reading a body's meetings from more than one site (the
shadow executives are on other councils' sites).

## 40. Scanned minutes

Decided 29 November 2026: minutes published only as scanned images are read by OCR. Text read this way is marked on
the page as read from a scanned document. A named vote is kept from it only where every name matches a member and any
count the minutes print matches the names read. Reason: a misread name must not put a councillor on the wrong side of
a vote.

How it is done:

- **Reading.** A minutes document that gives under 200 characters of text of its own is drawn page by page and read
  by Tesseract (`sources/documents.py`), by every reader: Modern.gov, CMIS, CoINS and the authorities' own websites.
  A document with text of its own is never sent to OCR. `[documents] ocr` in `config/settings.toml` switches it off,
  `ocr_max_pages` (80) is the longest document read, and `ocr_max_pages_a_run` (1,500) the most pages one run reads.
  Each document's text is kept in `data/raw/ocr` under the hash of its content, so a document is read once. Without
  Tesseract a scanned document is not read, as before, and nothing else changes.
- **The mark.** Items read this way have `minutes_source` "scan" in the store. A named vote's page, and a passage
  among a briefing's sources, then say "Read from a scanned document", in the page the server writes as in the app.
  The mark is given only where it is true, so every other page is as it was.
- **Named votes.** From an item marked "scan", a vote is read strictly (`parse/votes.py`, `strict`) and kept only
  whole (`extract.py`). It is left out if any name matches no member, or is not wholly a member's ("Agalnst Dyer" is
  not Councillor Dyer); if a count the minutes print for a side differs from the names read for it, wherever the
  count is printed; if words in a list of names were not read as a name; or if unread words lie between one side's
  list and the next, as when a letter misread in "Against" loses that side. Text from the web service or from a
  document with text of its own is read as it always was (decision 15).
- **Members.** A name read by OCR never makes a member for a vote's names to match. Where a reader takes the
  attendance from the minutes themselves, a name from a scan that is in no other record is left out (CMIS, CoINS) or
  kept and marked (`member_type` "scan": an authority's own website, where decision 20 needs the names).
- **What it cannot do.** OCR misreads letters. A passage read from a scan may have a wrong word in it, which is why
  the page says how it was read. A name misread as another member's own name cannot be told from the right one,
  unless that member is also on another side of the vote (the vote is then left out, as always). And where the
  minutes print no counts, the site cannot tell when a scan has lost a side's heading altogether, not merely misread
  it: that side's names are then read with the list before it. Both are rare, and the rule does not remove them.

## 41. Councils that publish minutes on their own websites

Decided 29 November 2026 (the charity's plan of that day, draft E). It amends decision 2: coverage gains councils
whose minutes are published as documents on their own websites, read by `sources/docsite.py`, as four strategic
authorities already are, and councils on Public Minutes when there is a reader for it.

- **Order.** Councils due to be abolished come first, because their records are at risk; then councils that share
  a layout, the largest group first; then by name. The methodology page states it.
- **Who was there.** These minutes give no list of members the site can trust to be only councillors, so each name
  in the list at the top of the minutes is kept only where Open Council Data's list of the council's members for
  the year has it (decision 37), under the name that list gives. Officers and others named in the list are never
  stored, and with no list held for a council nothing is stored for it: who is a councillor is never guessed
  (decision 9).
- **Party** comes from the same lists, by decision 37's rule, and the council's page says so.
- **The first five** (29 November 2026) are the councils on Jadu's meetings pages, Highland, Hartlepool, Nuneaton
  and Bedworth, and Rossendale, and East Cambridgeshire, whose list of meetings is laid out as Cumbria's is.

Reason: 38 councils had no reader on that day, most of them publishing this way, and one reader set up by a row
for each committee brings them in without a reader for each council.

Added 30 November 2026: six more councils (Causeway Coast and Glens, Dundee, Pendle, Newry, Mourne and Down, Ards
and North Down, and Suffolk County Council). Suffolk's site is worked by forms and links nowhere, so the reader
posts its search form and each meeting's page as a browser would, sending only the fields the form itself holds
and the choice of committee and of minutes. It is asked one request at a time under the crawler's own name, as
every site is, and a refusal stops the load (decision 21).

Added 15 December 2026: ten more (Stafford, Wyre Forest, Amber Valley, North Warwickshire, Antrim and Newtownabbey,
Lisburn and Castlereagh, Mid and East Antrim, Clackmannanshire, East Ayrshire and Orkney; docs/DATA.md). Two of them
are read in ways that need saying here. Amber Valley's committee pages are drawn from the council's own web service,
which the reader asks as the site's own pages do, posting only the fields those pages send, as Suffolk's forms are
posted. North Warwickshire has a Modern.gov site, but since it began in May 2026 it has published no agendas or
minutes there, while its own website has every meeting's minutes since 2020: a council whose meetings system holds no
minutes is read from where it publishes them (the owner kept this, 15 December 2026).

Added the same day: Chelmsford, East Riding of Yorkshire, Vale of Glamorgan, Mole Valley and North East Lincolnshire
(docs/DATA.md). Mole Valley publishes its minutes in SharePoint folders shared by a public link: SharePoint lets any
visitor who opens the link see the folders, by a cookie it sets for them, and the reader opens the link as a visitor
does at each load. That is the link working as published, not a way round a refusal; a sign-in page in place of a
folder stops the load.

Cannock Chase, also added that day, prints each meeting's minutes only inside a later meeting's papers pack, from
which they are cut out. The minutes of exempt business ("Part 2") printed in the same packs are left out, though
public: they are about confidential matters, often a named member of staff, and the site records what councils
decide in public.

Also decided by the owner on 15 December 2026: the two councils on Public Minutes (Armagh City, Banbridge and
Craigavon, and Fermanagh and Omagh) are read directly from the service that fills its pages, run by its supplier at
www.decisiontime.online, asked as the councils' own pages ask it, under the crawler's own name, without waiting for an
answer to the letter to Public Minutes. Its robots.txt forbids every address; under decision 21 that is no barrier,
and a refusal from the service would still stop the load. Reason: the minutes are the councils' public record, the
pages show them to anyone, and the service is how the pages get them.

## 42. Decision records, where a meeting has no minutes

Decided 30 November 2026. Where a meeting has no minutes the site can read, and the council has published a record
of the decisions made at it, that record is read in the minutes' place. Everything shown or said from it calls it
the decision record, never minutes. Reason: on that day 920 stored meetings had no minutes but had their decisions
published (Monmouthshire 103, Blackpool 89, Portsmouth 85), most of them cabinets, whose decisions the law requires
to be recorded and published; and a council's decisions are published within days, its minutes often months later.

How it is done:

- **Reading.** Modern.gov's web service gives each agenda item's published decision beside its minutes
  (`decisionnonemptyhtmlbody`). Where no item of a meeting has minutes, each item's decision is stored as its text
  with `minutes_source` "decision" (`sources/meeting.py`). The other systems publish no such record in their data,
  but some councils publish one as a document (below, 15 December 2026).
- **Minutes come first.** A meeting with minutes for any item is read from its minutes alone. Minutes found later,
  in the record or as a document, take the decisions' place at the next update (`ingest.py`).
- **Never called minutes.** A named vote's page says "From the decision record" and "Read from the decision record
  published for this meeting, not from its minutes, which the site doesn't have". A passage among a briefing's
  sources says the same beside it, and the council's page says of the meeting "no minutes; its published decisions
  are read". The server's pages and the app use the same words.
- **Briefings.** Such a source is titled "Decision record of ..." where others are titled "Minutes of ...", and the
  instructions tell the model to report it as that ("the decision record states that the cabinet agreed ..."),
  never as minutes, and to draw nothing from it about what was said or how anyone voted unless it says so. The
  instructions' version is "6", so no briefing written before is served as if written under them.
- **The rating.** A meeting read from its decisions still counts as a meeting without minutes: a decision record
  says what was decided, seldom how each member voted, and named votes are what the rating protects. So no council
  becomes "full" by this. A council's reasons say how many of its meetings are read this way ("For another 30%,
  which have no minutes, the council's published decisions are read ..."), and `councils gaps` counts them
  (`with_decisions`) under the cause they already had, so a letter about refused documents is still seen to be
  needed.
- **Named votes** in a decision record are rare. One is read as from minutes (decision 15), and its page says where
  it was read.
- **People.** The names of people who aren't councillors are removed from a decision record as from minutes
  (decisions 9 and 20).

What it cannot do: a decision record is not a record of the meeting. It gives no debate, no questions, and usually
no votes, and a council may publish decisions for some items only.

**Decision records published as documents.** Decided 15 December 2026, by the owner. Luton's Executive publishes no
minutes, only a "Decision Sheet" for each meeting, which its next meeting approves as a correct record. Asked whether
such documents should be read, the owner said: "That and similar should count as minutes, if the alternative is
they're not used at all." So a decision record published as a document on the meeting's own page ("Decision Sheet",
"Record of Decisions", "Decision Notice") is read for a meeting that has no minutes, on CMIS, Modern.gov and the
councils' own websites, under everything above: it is called the decision record, never minutes; the meeting still
counts as one without minutes for the rating; and minutes found later take its place. Forward plans, call-ins,
officers' and single members' decisions, other bodies' records and exempt ones are never read so (docs/DATA.md,
"Decision records published as documents"). A scanned decision record is not read by OCR, as nothing decided says
its text may be held to decision 40's rule for scans. Luton's trial: 125 more Executive meetings read, 4 to 129 of 137.

## 43. The question box, as Where MPs Stand has it

Decided 1 December 2026, by the owner: the three briefing sites share everything after a question is asked (the
wait, the checking line, the briefing, the chips, the record), but each had built its question box differently.
Where Councils Stand's now follows Where MPs Stand's, in this site's own cloth and styles.

- **The box.** One box as wide as the column, a single line that grows with the question (nine lines at most), with
  the placeholder "Ask a question about what councils have discussed or decided" and one button beside it. Enter
  asks, Shift+Enter starts a new line. The button reads "Ask", or "Find" when the sources alone are chosen.
  Pressed with no question typed, the page says "Type a question first." under the choices and in its one status
  region, and the box takes the focus with those words as its description.
- **Three choices** under the box, as radios in a group named "What to show": "Executive summary (AI)", "Detailed
  briefing (AI, longer)" and "Sources only (no AI)". They take the place of the second button "Sources only (no
  AI)" and the "Detailed briefing" check box (decision 34, "Sources only"); the sources alone stay an equal choice
  beside the box. On a phone they sit one under another, each with its note.
- **The second choice's words.** Where MPs Stand calls its longer briefing "Chronological briefing", because it is
  written in date order. This site's is not: the server's "comprehensive" mode (`rag/prompts.py`) asks for the
  same briefing by group of councils, with more examples, a short section on how things developed over time, and
  700 to 1,300 words in place of 300 to 450. So it keeps the name the check box gave it, "Detailed briefing".
- **What is sent.** Nothing new: an executive summary sends the summary mode; a detailed briefing sends the
  "comprehensive" mode, as the ticked box did; sources only sends the sources-only request with the summary's
  search (24 passages), as the button did with the box unticked. A question to try was asked with the choice made
  (until decision 57: it now fills the box).
  The choice is not remembered between visits.
- **The checking panel** comes straight under the box, on a grey panel in the whole column: the heading "Checked
  against the council minutes" (as the strip on a briefing is headed), the family's line "Briefings are written by
  AI from the official record only, and every citation is checked.", the three steps and the two cards (decision
  34, "The home page"), and at its foot the fold-out "How the briefings are checked" and the link to the
  methodology. The line and the fold-out of decision 23 are kept, as the family's glossary asks of a home page and
  as Where MPs Stand has them, but moved from under the box into the panel, so each is said once, and they are now
  the page's own HTML and are shown without scripts. The fold-out's five points are all on the methodology page
  too; it could be dropped without losing anything said, if the family's glossary were changed first.
- **After the panel**: the line on what the record holds, then "Questions to try", then the topics and the latest
  named votes as before.
- **How the page is made.** The panel stays in the page's HTML (`web/index.html`), between two places for the app:
  `#app` (the heading, the introduction and the question box) and `#app-rest` (what the record holds, the
  questions to try, the briefing). The server writes into both for readers without scripts and search engines
  (`api/plaintext.py`): the heading and the introduction in the app's words and, in place of the box, "Asking a
  question needs JavaScript. The rest of the site works without it ...", with links to the list of councils and
  the topic briefings; then, after the panel, what the record holds and the questions to try. There is still no
  way to ask without scripts: a briefing arrives as a stream, drawn by the app.

Where MPs Stand's "Settings" link and panel are its own and are not added here.

## 44. One header and menu for the family

Decided 1 December 2026, by the owner: the six sites' headers are one style, from the family kit (2.4.0:
`wts-masthead`, `wts-nav`, `wts-phase`), which was modelled on this site's header. Methodology leaves every
site's menu. This replaces the part of decision 35 that gave this site's menu five links.

- **The menu** is Ask, Topics, Councils, About (it was Ask, Topics, Councils, Methodology, About): the site's main
  tasks first and About last, as the family's glossary now asks ("Header links": at most five, and Methodology,
  Glossary and Corrections in the footer or on the About page, not the header).
- **Methodology** is still one press away on every page, in the footer, whose six links are unchanged and are the
  family's in the family's order: About, Methodology, Corrections, Accessibility, Privacy, Source code. The home
  page's checking panel and the About page link to it as before.
- **The style is the kit's.** The header's markup (`web/partials/header.html`, written into every page, the 404
  page and the pages the server fills in for readers without scripts among them) carries the kit's classes, and
  the site's stylesheet no longer sets the header's sizes, gaps, underline, phone layout or phase banner. What a
  reader sees change: the name is 28px on a computer (it was up to 30px) and 24px on a phone; the phase banner's words
  are 15px at every width; a link's underline sits a little lower; and with four links the menu stays beside the
  name down to a tablet's width, where five had dropped under it. The site's own are kept: the mark, the name,
  Buckram brown as the band (`--wts-band`), the endorsement with its spine a shade darker so it shows on the band,
  and the print styles, which drop the band's colour, the menu and the banner.
- **On a phone** the menu is one line under the name, at 16px: at 390px wide it ends at 236px of 390, and at 360px
  at 223px of 360, in one row 44px high. Nothing runs off the page at either width.
- **Targets.** Each link in the menu is 44px high. "Ask" is 23.7px wide at the phone's size, so the site gives the
  menu's links a smallest width of 24px (`.site-nav a`); the kit could do the same for every site.

`tests/test_family.py` checks the menu's four links, the footer's six, the kit's classes on the header, and that
the site's stylesheet no longer lays the header out.

## 45. The family's words

Decided 1 December 2026, by the owner, after a review of where the six sites' wording had drifted apart: the words
every Where They Stand site shares are the family glossary's (the charity's `family/GLOSSARY.md`, as revised that
day), and where this site's text differed, the site changed. The wording changed and the promises did not, except
on the Accessibility page, which now makes the family's promise. This replaces the names of the report form's
choices in decision 22, and the form's labels in decisions 9 and 22.

- **The phase banner** is "Alpha", then "This site is new and still being tested.", then the link "Report a
  problem" to the report form (`/corrections#report`). It was two sentences, and called the site a service.
- **The skip link** is "Skip to main content", and the header's menu is labelled "Main" for screen readers.
- **The footer** keeps the short independence line, and its licence sentence is "The code is under AGPL-3.0 and the
  briefings and data under CC BY 4.0.", followed by the notice about councils' minutes as before.
- **The Corrections page** is titled and headed "Corrections" (it was "Corrections and takedown requests"). The
  word "takedown" is no longer shown to readers: the request is "Remove a private person's details". The report
  form's first question is "What is wrong?", its choices are "An error", "An unfair description", "A statement in
  your own words", "Remove a private person's details" and "Something else", its button is "Send report" (and
  "Send statement"), and its thank-you begins "Thank you. We have your report." The form is still a list to choose
  from, drawn by the page's script, so "What is wrong?" is its label; a set of buttons with a legend waits for the
  kit's form styles. The text for readers without scripts names the same choices. The log is "Corrections log",
  and while it is empty it says "None so far."
- **The stored name is unchanged.** The service still stores this kind of report as `takedown`, and the owner's
  commands and `docs/OPERATIONS.md` still call it that. Links on the site ask for it as `/corrections?kind=remove`;
  `?kind=takedown` still works, for links already made.
- **Which comes first** is said one way, on the Corrections page, on "If you're named" and in the form's
  thank-you: "Anything that may be unlawful or harmful is dealt with sooner, and requests to remove a private
  person's details come first." The Corrections page had said it two ways.
- **The Accessibility page** says "We reply within 5 working days, and decide within 20 working days." (it was "We
  aim to reply within 10 working days").
- **The About page** gains "Running the site", in the glossary's words; "Independent" is headed "Independence";
  "Site information" is "More about the site", with the links "Press" and "Status".
- **The Privacy page** follows the family's order: the first sentence, "Last updated", "Data controller", what the
  site keeps, "Your rights", and a link to the Information Commissioner's Office's complaints page. It no longer
  calls itself a draft, and no longer uses "the right of reply" as a name. The notice for when measurement is on
  (decision 36) has the same changes and is still a draft.
- **The 404 page** says "There is no page at this address. It may have been mistyped, or the page may have moved.",
  then links to Ask, Topics and Councils, then "If a link on this site brought you here, please tell us."
- **Smaller things**: "written by AI", never "by an AI model"; the Methodology page's first heading is "Data
  sources"; the Terms' section is "Complaints and corrections".

Left as they were, for the owner: the home page's title, who is "not liable" in the Terms, "Fair to every party" as
the About page's heading for impartiality, and the link to the charity's page at `wheretheystand.uk/right-of-reply`,
which changes when that page is renamed. (The first three were settled on 2 December 2026: decision 47.)

`tests/test_pages.py` (`test_the_pages_use_the_family_glossarys_words`) and `web/src/__tests__/statements.test.tsx`
check the words.

## 46. The family kit's page, controls and footer (kit 2.5.0)

Decided 1 December 2026, by the owner, after a review of where the six sites' look had drifted apart: the parts every
Where They Stand site shares are the family kit's (2.5.0: the charity's `family/README.md`, "The page, type, buttons
and fields", and `family/BRIEFINGS.md`), and each site deletes its own copies of them. Where the kit's value differs
from the site's, the kit's is used. The site keeps its cloth, its mark, its content and what only it has.

- **The page.** Every page's `<body>` is `wts-base wts-headings wts-cloth--councils`: the kit's reset, type scale,
  links, focus ring and the footer held to the foot of a short page. The header's contents, the phase banner's
  sentence and `<main>` are in the kit's column (`wts-wrap`, 72rem with its gutter); the first paragraph of a page
  is `wts-lede`. The skip link is the kit's (`wts-skip`), and text for screen readers only is `wts-visually-hidden`.
- **What a reader sees change.** The gutter is the kit's: 16px on a phone (it was 21.65px at 390px wide) and 48px
  on a computer (it was 40px). Small text is 15px at every width (it was 14.4px to 16px); a third-level heading is
  20.8px (it was up to 24px). Body text (17px to 18px), the first two heading levels and the reading measure (46rem)
  were the kit's values already. In dark mode the site's buttons are the kit's: a light button with dark words.
- **Buttons, fields and notes** are `wts-button` (and `--secondary`), `wts-field`, `wts-label`, `wts-hint` and
  `wts-choice`, 44px high, with a field's edge at 7:1 against the page (8.7:1 in dark mode); notes and panels are
  `wts-note` (`--warn`, `--error`, `--ok`) and `wts-panel`, in the kit's warning, danger and success colours, so the
  site's own amber (`--warn`) goes.
- **The footer** is the shelf, then the kit's `footer.html` (the six links, labelled "About this site" for screen
  readers, and the short independence line), with the licence sentence and the notice about councils' minutes
  (`web/partials/notices.html`) in the kit's place for them. The white strip that sat between the page and the shelf
  inside the footer, and the doubled gutter of the footer's links on a phone, go with the site's footer styles.
- **The head** is the kit's `head.html` (the web manifest, the two typefaces preloaded, `og:site_name`, `og:locale`
  and `twitter:card`) and `publisher.html`, in place of the site's preloads, the server's copies of those tags and the
  home page's hand-written publisher.
- **The briefing's parts** are `briefing.css`'s: the question box is `wts-ask`, the briefing and the record beside it
  `wts-briefing`, the list of sources `wts-source` cards (the rule beside each passage goes), and a word the checks
  flag as judgemental is marked in place with `wts-loaded` and said in words to a screen reader, in the app and in
  the pages the server writes for readers without scripts. The site had no style for them before.
- **Kept as the site's own:** Buckram brown and the mark, the party colours (for charts only), the coverage and vote
  marks, the tables, the wait, the proof of the checking on the home page, the statements, and the print styles.
  The site's stylesheet repeats the kit's `color-scheme: light dark`, because the build turns its `light-dark()`
  party colours into variables that only a color-scheme in the same sheet switches on.

The site's stylesheet went from 1,770 lines to about 1,330. `tests/test_family.py` checks the kit's classes on every
page, the footer's links and that the stylesheet no longer sets the kit's tokens; `tests/test_pages.py`,
`tests/test_checked_briefings.py` and the app's tests check the source cards, the judgemental words and the question
box; `scripts/a11y.mjs` checks the pages with axe, light and dark, at 1280px and 390px.

- **Kit 2.5.1** (2 December 2026): the kit spaces the items of plain lists only, so the site's rule that took that space
  back off the council's list of votes goes, and lists with a class (the footer's links, the shelf, the questions to
  try, the topics and latest votes, the party and seat lists) close up by 0.35em an item; a briefing's "How it was
  checked" link and the record's links are at least 24px tall.

## 47. The owner's decisions of 2 December 2026

Decided by the owner on 2 December 2026 for every Where They Stand site, as rows of the family glossary (the
charity's `family/GLOSSARY.md`), and taken here with family kit 2.5.2 (synced; only the kit's version line changes in
this site's copy):

- **Home page title** ("Home page title"): "Where Councils Stand: what councils have discussed and decided", in the
  home page's `<title>` (`web/index.html`) and in the title and `og:title` the server writes for it (`HOME_TITLE` in
  `api/app.py`). Every other page keeps "Page | Where Councils Stand", and the site's name in its structured data
  stays the bare name.
- **Liability** ("Liability, in the Terms"): "To the extent the law allows, Where They Stand is not liable for any
  loss arising from use of, or reliance on, the site or its briefings.", the same on every site, since a site is not
  a legal person. The Terms say "Last updated 2 December 2026".
- **Impartiality** ("Impartiality"): the About page's section on how the site stays fair to every party is headed
  "Impartiality", at `/about#impartiality`; an empty element keeps the old `#fair` working, and the link to it in
  "What the model is given" (on About and Methodology) is now "Impartiality". The About page's description still
  says, in prose, "how it stays fair to every party".
- **The press page** ("The press page"): "Press" as its link, title and heading (it was "Press and contact").
- **The legal basis** ("The legal basis, on the privacy page"): the privacy page has a "Legal basis" section, before
  "Your rights": legitimate interests, for what the site keeps to run itself (saved briefings and their notes, the
  daily code made from an IP address, reports and statements and the email addresses sent with them, and backups).
  The site keeps no server logs, so none are named. The notice for when measurement is on has the same section,
  which points to its measurement section for the consent that section already gives as measurement's basis. Both
  say "Last updated 2 December 2026".
- **Already so**: the About page opens with one paragraph (`wts-lede`) before its first section; the mark in the
  header is a link to the home page beside the name; the kinds of briefing beside the question box are "Executive
  summary (AI)", "Detailed briefing (AI, longer)" and "Sources only (no AI)"; the menu has no groups.

`tests/test_pages.py` (`test_the_pages_follow_the_owners_decisions_of_2_december`) checks the words.

## 48. The privacy notices after the owner's privacy audit

The privacy notices after the owner's privacy audit (the owner, 2 December 2026). The owner had the family's privacy
notices audited, against the law, the providers' own terms and the code, and asked for the changes to be made now.
Both notices change (`web/privacy.html`, and `web/privacy-measurement.html`, the draft for when measurement is on);
they are written only from those files (the server serves the built page, and the draft in its place when
measurement is on), and they still say "Last updated 2 December 2026".

- **Your rights**: a copy, correction, deletion, and restriction of use, with the email address; the right to object
  to what rests on legitimate interests in a paragraph of its own (UK GDPR Article 21(4)). The draft adds that
  consent to measurement can be withdrawn at any time, without affecting measurement made before. The sentence about
  needing a reader's help to find what is held stays; the separate "Contact:" line goes, as the address is now in
  this section.
- **Complaints** (new, after "Your rights"): to us first (we acknowledge within 30 days, keep the person told and
  tell them the outcome, as the Data Protection Act 2018 now requires), then to the Information Commission (the
  ICO), which replaces the old link to the "Information Commissioner's Office" so the regulator is named once.
- **Outside the UK** (new, before "Legal basis"): Cloudflare and Anthropic are in the United States; Cloudflare's
  certification under the UK Extension to the Data Privacy Framework and its data processing addendum; Anthropic's
  data processing addendum, with the EU standard contractual clauses and the UK Addendum (Anthropic is not certified
  under the framework, and the notice does not say it is); Backblaze's off-site copies in Amsterdam; email kept by
  Google; and that a copy of the safeguards can be asked for.
- **Visitors**: the server is rented from Hostkey, in a London data centre; requests still aren't logged (uvicorn's
  access log is off: these are the server logs decision 47 says the site keeps none of), and errors are logged in logs
  capped in size and overwritten as new entries come in (Docker keeps at most 3 × 10 MB per container,
  `deploy/docker-compose.yml`; the server's journal is capped at 500 MB); email to admin@ goes through Cloudflare's
  email routing to the charity's Gmail account; each nightly backup is also kept off site by Backblaze, in Amsterdam,
  for up to two months; Anthropic's privacy policy is linked where Anthropic is named, as on Where MPs Stand and Where
  Countries Stand.
- **Where the minutes come from**: the councils' own websites and the systems they publish minutes on, Modern.gov,
  CMIS and CoINS (the readers in `src/councils/sources/`), and Open Council Data's lists for a party the record
  doesn't give (decision 37).
- **Removing a missed name**: once put on the suppression list it is removed at once from everything the site shows,
  saved briefings included, from search when the index is next rebuilt, and from backups within two months; the
  site's own copy of the minutes keeps it, as the council's record does, but never shows it or gives it to the model.
- **Legal basis for publishing** (in "Legal basis", replacing "processed in the public interest"): legitimate
  interests, the public interest in seeing what councils and councillors do; councillors' parties, votes and what
  they said in public meetings can reveal political opinions, a special category, and the condition is that they
  made them public themselves (UK GDPR Article 9(2)(e)); other people's names are removed before anything is
  indexed, shown or sent to the model, and one that is missed is shown, until it is removed, only as part of the
  council's own published record, under the exemption for journalism and research (Data Protection Act 2018,
  Schedule 2, paragraph 26).

**The code changed so that the notice is true of saved briefings.** Before, a name put on the suppression list was
left out of every briefing as it was shown, but the state database still held it: in the stored copies of saved
and cached briefings, in a saved briefing's question and plan, and in the record of briefings. Now
`councils suppress add` also rewrites them (`scrub.stored_briefings`): each saved and cached briefing as it would be
shown, and its question and plan (with the suppression list only, for the councils it was written from: the
automatic rules are for minutes, not a reader's words), in the package's tables and the site's old ones while they
are kept; and it reminds the owner to run `councils index`. Only rows that change are written. It is the one place
the site writes the package's tables (`state.py`).

`tests/test_pages.py` (`test_the_privacy_notices_after_the_owners_privacy_audit`) checks the notices' words, and
`tests/test_scrub.py` (`test_adding_a_name_rewrites_the_stored_copies_of_saved_and_cached_briefings`) the rewrite.

## 49. After the audit of December 2026: the cap of two, council names and regions

Made in the review of the audit run of 2 December 2026 (docs/EVALUATION.md, "The audit run of December 2026"),
for the owner to confirm; it changes part of decision 12, which otherwise stands.

- **The cap of two items from any council (decision 12) gives way when the councils found are too few to fill the
  places.** Each may then give an equal share: one council, all of a briefing's places; two, half each; three, a
  third. A question about councils in general, where the search finds more councils than places, is balanced as
  before. In the audit every question that named one council had exactly two sources, whatever its record held
  (Nottingham's budget briefing: "the records cover only two Executive Board (cabinet) items ... no final decision
  on savings is shown"), and eight of the 32 answers of "No records found." came from two passages that didn't
  answer the question (Birmingham's 2024 budget vote, Liverpool's 2025 budget meeting, Andy Burnham on the clean
  air zone). One item a meeting (`max_per_meeting`) stays. `engine.per_council`; `web/methodology.html` says so.
- **A council is found by the names people give it**, not only as the registry writes it: in any letter case,
  "and" for "&", county abbreviations ("east herts", "Herts County Council"), a few names of their own ("BCP",
  "Anglesey", "London Assembly"), and a near misspelling of a longer name ("portsmuth"). A strategic authority's
  short name alone ("Greater Lincolnshire", "West Yorkshire") is the authority, except where it is a region's ("the
  West Midlands") or the question asks about the councils in that area ("councils in West Yorkshire"), which the
  site has no filter for. The built-in rules also read names of two words or more in lower case, as searches are
  typed. `rag/query_parse.resolve_council` and `councils_written_small`. Before, five searches of the audit
  ("east herts council tax", "st albans council tax", "bcp council tax" ...) matched no council and were answered
  from the whole record, and "Greater Lincolnshire" was read as Lincolnshire County Council.
- **A name the question gives that matches no council is told to the model that writes the briefing**, with the
  fact that the evidence is not limited to it (a town council such as Salisbury, an abolished one such as
  Northamptonshire), so that other councils' minutes are not given as its.
- **The model that reads the question gives an English region** ("councils in the North East", "in Yorkshire") as
  the `regions` filter the search and the filters on the page already had. It leaves the mayor's own decisions
  ("mayor") out unless they are asked for as such, and leaves the kind of meeting out for a planning committee.
  After the confirming run (2 December 2026), where the model did neither for two questions, the reading is held to
  it: a strategic authority the question names by its own name, initials or alias ("London Assembly", "GMCA", "West
  Yorkshire mayor") is kept if the model leaves it out, and "mayor" is kept only where the question asks for
  decisions.
- **The test of how a question was read** (`councils evaluate`, and `councils eval` beside each briefing) no longer
  marks wrong a nation or kind of council that only restates the councils or regions expected ("england" for the
  North East; "strategic_authority" beside the West Midlands Combined Authority). Any other filter not expected is
  still marked wrong, as `eval/questions.toml` says.

## 50. Budget votes set out in tables, and one member to a line

Decided 3 December 2026, after a check of the 27 English councils with minutes for most meetings but no named votes
(English councils have had to record budget votes by name since 2014). Most of those that print the names in their
minutes set them out in ways the reader didn't know, and five councils' budget minutes were read for none. The
reader now also reads (`parse/votes.py`, `parse_tables` and `member_lines`; `parse/minutes.py`, `vote_tables`):

- **A table with a row per member and a mark in a side's column** whose name takes several cells (number, first
  name, surname, party: Barnet), or with the members in two halves side by side (Mid Sussex), and a table split by a
  page break, whose second half has no heading row.
- **A column for each side headed in words** ("For the motion", "Against the motion": Gravesham).
- **A table of names, each with its vote as a word beside it**, with or without a heading row ("Mayor Lutfur Rahman
  | Against": Tower Hamlets; two members to a row: Oldham). A name written surname first with no comma ("Adams
  Christine") is matched only to a member's whole name, word for word.
- **A list one member to a line**, each line a member's whole name (Staffordshire), under a heading such as "Those
  Members voting in support of the recommendations:".

Every check still applies, and two more leave a vote out rather than risk a councillor on the wrong side: a table's
own row of totals must equal the marks read (Barnet's 2025 table marks 37 for under a total of 36), and where the
item's minutes give totals in words ("15 VOTES were cast in FAVOUR ... with 36 VOTES cast AGAINST"), a table must
agree with one of them (Oldham's 2025 motion: 32 marked for, 31 in the words). Nothing else about votes changes, and
the redaction rules are untouched. Not read: names in a separate document (a voting sheet or an appendix attached to
the minutes: Basildon, Harlow, Wigan, Wiltshire), which needs a reader for those documents and is a later step, and
tables in PDF minutes whose columns come out of the PDF one after the other (Rossendale).

## 51. After the UX audit of December 2026

Made 3 December 2026 after an outside review of the site's pages; the owner said yes to them on 4 December 2026, by
asking for them as pull requests. Each change is what a reader sees; nothing else about the record changes.

- **A vote with names on one side only is not called partial where the minutes say the other sides had none**
  ("There were no votes against or abstentions", "Against: None", "carried unanimously", "nem. con.", a table whose
  only marks are in one column). Pembrokeshire's "For the Motion: ... There were no votes against or abstentions"
  was shown as "Only one side could be read from the minutes". Still partial: a vote whose minutes say nothing of a
  side, or give a count for the named side that differs from the names read ("FOR – 71 Members" with one name
  read). `parse/votes.py`, `all_sides_read`; `api/data.py`.
- **An agenda item's title that names a member of the public asking a question** ("Jan Hurst has asked the
  Executive Member for ...": Wokingham) has the name taken out, as a title that says "asked" already had
  (`parse/redact.py`). Titles are scrubbed as they are shown, so pages change at once; the search index changes at
  its next build (`councils index`).
- **The phase banner's link "Report a problem" has no full stop after it**, as on Where MPs Stand (decision 45's
  wording is unchanged).
- **A saved briefing's page (`/b/<id>`) shows the briefing first**, under its title as the page's heading, then the
  question box with the home page's heading as a smaller heading under it, as Where MPs Stand does. The home page's
  checking panel and questions to try are not shown there.
- **The corrections log shows the owner's notes with curly apostrophes and quotation marks**, as the rest of the
  site's text has them; the note is kept as it was typed.

Not changed at first: the home page's latest named votes stayed the 20 newest across every council (decision 32),
not two a council, which the audit suggested. The owner then decided on 4 December 2026, after the pros and cons
were put to them, that the list gives at most two votes from any one council: decision 32 says so.

The owner's answer of 4 December 2026 on the corrections log: the pre-launch test entry is to be removed from it.
How it is removed is the implementer's choice (4 December 2026), not the owner's. The entry is the briefing
withdrawn on 18 November 2026 with the reason "Written as a test during a pre-launch check; not a reader's
question."; the log publishes no briefing's id, so it is named by that day and that reason, which on 4 December 2026
matched that one entry and nothing else. It is listed, with why, in `config/corrections.toml`, a short list of
withdrawn briefings left off the log, which the code reads wherever the log is made (the corrections page and
`/api/corrections`), so the entry goes with the next deploy and nothing is done on the server. The briefing stays
withdrawn: its address still says so, with the reason (`replies.left_off_the_log`; `tests/test_corrections_log.py`).

## 52. Family kit 2.6.0

Kit 2.6.0 (3 December 2026) gives the footer's shelf a third group, "Games", holding Understudy: Lumaya, which the
shelf had drawn under "International"; the family glossary names three shelves (United Kingdom; International;
Games). CI's kit job names 2.6.0.

## 53. First paint (the owner, 4 December 2026)

After a check of how soon each family site shows its first words on a slow phone connection, the owner asked for
the fixes. The home page and /topics waited about 0.4 seconds on the server before sending anything, making every
topic's briefing again on each request: finding which of its versions still stand loaded each one whole, and the
current one went through the checks and the rules for what may be shown each time. The versions are now read in one
query that leaves out the withdrawn ones (`topics.versions`), and each topic's current briefing, as the pages show
it, is kept until the record or the suppression list changes (`topic_view` in `api/app.py`). What is hidden is still
asked on each request. Family kit 2.6.1: Source Serif 4's 20pt cut, 49 KB instead of 122 KB. CI's kit job names
2.6.1.

## 54. How long the family kit's files are kept (the owner, 4 December 2026)

Google's PageSpeed Insights found the kit's style sheets and fonts were sent with no time to keep them, so a reader's
browser asked for them again on every page. Every page already asks for the style sheets with the kit's hash in the
address (`?v=`, from the kit's VERSION file), so a changed kit always gives them a new address. Asked for with the
current hash, a style sheet is now kept for a year; without one, or with an old one, it is checked each time. The
fonts keep their names when the kit changes (2.6.1 changed Source Serif 4 under the same name), so they are kept for a
week. Where Countries Stand already did the same; `KitFiles` in `api/app.py`.

## 55. Family kit 2.7.0 (the owner, 4 December 2026)

After Google's PageSpeed Insights checks of the family's sites, the owner asked for the fixes. Kit 2.7.0 puts the
kit's three stylesheets into one, `/family/kit.css`, which the kit's head links, so the home page and the topic pages
no longer link `briefing.css` themselves and every page waits for one small file, not three; and it gives each font
stand-ins sized to it, so a page keeps its lines when the fonts arrive instead of rewrapping and moving. `kit.css` is
kept for a year when asked for with the kit's hash, as the other stylesheets were (54). CI's kit job names 2.7.0.

## 56. Beta, a real example, better latest votes, and reuse (the owner, 5 December 2026)

Four changes the owner asked for on 5 December 2026. The words and choices marked as the implementer's are not the
owner's.

- **Beta (the owner, 5 December 2026).** Every Where They Stand site goes to beta with the same banner. The phase
  banner is now "Beta", then "This site is still being improved.", then the link "Report a problem" to the report
  form (`/corrections#report`), with no full stop after it, exactly as Where MPs Stand has it. This replaces the
  banner's words in decision 45. Every mention of the alpha goes with it: the methodology page no longer says the
  error rate of named votes "is accepted while the site is in alpha" or that checked votes come "before the beta",
  but that the next step is a fixed set of checked votes; the README and `DESIGN.md` say beta. Decision 15's figures
  stand, and so does its test set of checked votes, which has **not** yet been built: the site goes to beta before it,
  by the owner's choice, and `PILOT.md` keeps it as an open item. Decision 15's heading is left as it is, since links
  point to it. `tests/test_pages.py` and `tests/test_family.py` check the banner.
- **A real, recent example on the home page (the owner, 5 December 2026).** The checking panel's example (decision 34,
  "The home page") was a 2024 Glasgow minute from the site's test record, with the note that it came "from a page of
  minutes the site keeps for its tests". It is now a sentence of a live topic briefing, word for word, beside the
  passage it quotes: the topic briefing on climate and net zero, prepared 29 November 2026 (its address,
  `/b/Mh2cOviyLWk`), source 10, Wokingham Borough Council, full council, 17 September 2026, item 40, "Wokingham Borough
  Council - Climate Emergency Action Plan (CEAP) Seventh Progress Report - September 2026": "At Wokingham on 17
  September 2026, the minutes record Councillor Timlin (Liberal Democrats) stating that the Climate Emergency Action
  Plan's 2030 carbon neutrality target 'would not be met, even with full delivery of every action in the Plan.'". The
  card says "From the topic briefing on climate and net zero, prepared 29 November 2026", linking to the briefing's
  own address (the topic's page moves on every week), as Where MPs Stand's home page does; the slip is headed "In the
  minutes it cites" and links to the minutes on Wokingham's site. The note about the test record goes. The choice of
  this example is the implementer's: no autumn 2026 quotation was in the topic briefings on council tax and budgets,
  special educational needs or bins, and this one is short, plain and checkable. A fixed copy of the briefing as the
  site served it, with the passage as Wokingham's own Modern.gov web service gives the minutes, is
  `tests/fixtures/topics/climate-and-net-zero-Mh2cOviyLWk.json`; `tests/test_checked_briefings.py` checks the card's
  sentence, quotation, chip, passage, item and link against both. The briefing's straight quotation marks and
  apostrophe are shown as the site's curly ones. The Glasgow minutes stay in `tests/fixtures/coins/` for the tests
  of the CoINS reader and of reading PDFs.
- **Better entries in "Latest named votes" (the owner approved the plan on 5 December 2026; the rule is the
  implementer's).** The home page's list (decision 32) now takes, newest first and at most two from a council as
  before, only votes with a full count (every side read from the minutes: not "Only one side could be read") and a
  title that says what was voted on, while there are enough of them to fill its 20 places; the others fill the list
  only where those are too few. Every vote is still on its council's page and its own page. The rule for a title
  that says nothing (`titles.says_what`, with `titles.well_named` for both tests): an item's title, once its number,
  a trailing "(Standing Order 17)" or "- 1" and who moved or submitted it ("by Councillor Boulton") are taken off,
  that is only the minutes of a meeting (shown as "Full council meeting", "Policy committee meeting"), an agenda
  heading for business of a kind ("Motions", "Notices of Motion", "Motions for Time Limited Debate", "Questions by
  Councillors", "Urgent Business", "Recommendations of Cabinet and Council Committees"), a councillor's name alone
  ("Cllr Stuart Graham", "Councillor Kerr to move:"), or a meeting's name and date ("Planning Policy Committee - 3
  September 2026", "Council - Thursday, 16 July 2026"). A title with a subject is kept, whoever moved it ("Motion:
  Keeping the Taps Running", "Motion submitted by Cllr I Spratt - Local Government Reorganisation"). Against the live
  record's named votes of June to November 2026, it drops 135 of 461, all of them headings, names or meetings, and
  keeps the rest; the list of 5 December 2026 loses "Vote 1 of 2 on this item: Policy committee meeting", "Motion:
  Motions", "Amendment: Motions", "Planning Policy Committee - 3 September 2026", the Bury votes on "Notices of
  motion" (one of them read on one side only), "Amendment: Notice of motion submitted by councillors rob evans and
  nysia evans", "Motion by Cllr Hannah Galley: Notices of Motion", Gloucestershire's two on "Motions" and Warwick's
  "Full council meeting", and gains votes such as Sheffield's on the memberships of council bodies, Canterbury's on
  car park charges and Charnwood's motion of no confidence. The sentence under the heading says what the list is:
  "The newest named votes in the record whose minutes give every side's count and whose title says what was voted
  on, at most two from any one council or strategic authority, newest first.", and decision 32's sentence where the
  list had to be filled from the others. These words are the implementer's. `Data.latest_votes` in `api/data.py`,
  `latest_votes_text` in `api/plaintext.py`; `tests/test_sisters.py`.
- **Make it obvious that people can use and quote it (the owner: "make it obvious that people can use and quote
  this, that's the point of the site").** The footer's licence sentence now opens "Quote it, share it, use it: just
  say where it came from.", before "The code is under …". The Press page says, straight after its heading: "Use it.
  Quote it, cite it, screenshot it and share it, in print, on air or online, commercial or not. That's what it's for.
  Just say where it came from: credit Where Councils Stand and link to the page." Where the site talked about reuse,
  it now leads with the permission (the implementer's wording): the Terms' short version ("quote it, share it and use
  it freely, check the sources, and say where it came from"), their section on reuse, which begins "You may quote,
  copy, share and adapt …" and then names the licence, the Terms' and Press page's descriptions, the Press page's
  advice on citing ("Quote and cite anything on the site.", then the advice to cite the minutes too), and the About
  page's link to the Terms. This is true under the site's licences: its own text, briefings included, and its data
  are CC BY 4.0, which allows any use, in any medium, commercial or not, with credit. Two things are as they were and
  still said beside it: quotations of the minutes remain each council's copyright (decision 10; quoting them, as a
  screenshot of a briefing does, rests on the quotation and news-reporting exceptions, not on the site's licence),
  and the name and marks are not covered by the licence, though they may be used to refer to the site. The Terms
  still ask, as CC BY does, that a changed version says so. `tests/test_pages.py`
  (`test_the_site_says_plainly_that_people_can_use_and_quote_it`).

## 57. Family kit 2.8.0, and a site that sounds like a person (the owner, 5 December 2026)

The owner's direction of 5 December 2026: the family should feel like a talented developer doing good work without
much regard for how organisations have done it before, not like a government service, a think tank or a charity
built from a template, while accuracy about the data and the checking of sources never suffers and nobody named on
the site is mocked. The owner approved each change below on 5 December 2026. The words and choices marked as the
implementer's are not the owner's.

- **Kit 2.8.0 (the owner, 5 December 2026).** Synced into `web/public/family`; CI's kit job names 2.8.0.
- **The phase tag (the owner, 5 December 2026).** The kit's `phase.html` stands after the site's name in the header:
  the word "Beta", linking to the report form, which a screen reader hears as the whole phase banner of decision 56.
  The strip under the header (`wts-phase`) is gone. The report form now has a heading, "Report a problem", and an
  introduction that starts "This site is still being improved." (the rest of the introduction is the implementer's),
  so the sentence a sighted reader no longer sees in the header is the first thing at the link's end. The form's
  root is `#report-form`, inside the section `#report`, so `/corrections#report` lands on the introduction.
- **Fewer grey boxes, bigger type (the owner, 5 December 2026).** The home page has the kit's display heading. The
  home page's checking panel, a statement under the right of reply (decision 22) and the example on the page for
  people who are named are set apart by the kit's spine (`wts-panel`); the "In brief" part of a briefing and the
  routes on the page for people who are named have a rule above them, and the chips that say how a question was read
  are edged, not grey. Which part got which is the implementer's choice.
- **The home page's proof (the owner, 5 December 2026).** The three numbered steps are gone. The panel keeps its
  heading, the family's line on AI briefings and the real Wokingham example of decision 56, then the kit's line
  "Every quotation is checked word for word against the record before you see it." with "How it's checked", linking
  to the methodology's section on AI briefings, then the fold-out "How the briefings are checked" (decision 23), which
  the glossary still asks of a home page. The link "How every briefing is checked, on the methodology page" went, as
  "How it's checked" says the same. The card's label is now "In a briefing written by AI", as on the hub (the
  implementer's choice).
- **Something live beside the question box (the owner, 5 December 2026; the rule is the implementer's).** The kit's
  `wts-live` strip, beside the box from 56rem and under it on a phone, written by the server, so it is there without
  scripts. It shows one vote from the home page's "Latest named votes" (decisions 32 and 56): of the newest 8 in that
  list, those with every side's count, a title that says what was voted on, a result the minutes give that agrees
  with the count, and a plain for and against (not a Scottish motion against an amendment), the one with the
  smallest margin, the newest where two are as close. It is headed "A close vote" when the winners had no more than
  five in eight of the votes for and against; when none of them was that close, the strip shows the newest of them,
  headed "The latest named vote". Then the council and the date, the vote's heading with its result and count
  ("Motion: Keeping the Taps Running, carried 25 to 21"), linking to the vote's page, and "More of the latest named
  votes", linking to the list. Nothing in it moves or counts up. `live_vote` and `live_vote_text` in
  `api/plaintext.py`; the layout is `.home-ask` in `styles.css`.
- **Questions to try fill the question box (asked for in the brief for the owner's review, 5 December 2026).** A
  question to try was asked at once when it was clicked, which spent a briefing from the day's budget on every
  curious click; now it goes into the box, which takes the focus, as on Where MPs Stand, and nothing is asked until
  the reader presses Ask. This replaces decision 43's sentence "A question to try is asked with the choice made.",
  which described how the app then worked when the box was made to follow Where MPs Stand's; the owner had not chosen
  it on its own.
- **"Use it" (the owner, 5 December 2026).** The Press page is "Use it", at `/use-it`, its link, title and heading,
  opening with decision 56's paragraph. `/press`, `/press.html` and `/press/` are sent to `/use-it` by a 301, with any
  query kept. Its "Key facts" are "Facts in brief", and a few sentences are in the new voice (the implementer's
  words).
- **"The small print" (the owner, 5 December 2026).** The terms and the accessibility statement are one page,
  `/small-print`, with `#terms`, `#reuse` (reusing what the site publishes) and `#accessibility`, and a short list of
  them at the top. `/terms` and `/accessibility`, with `.html` or a slash, are sent to `/small-print#terms` and
  `/small-print#accessibility` by a 301, with any query kept (`MOVED` in `api/app.py`). Nothing legally or factually
  needed was dropped: who runs the site, that briefings are written by AI and must be checked, that they are not
  advice, the independence line, the reuse terms and every source's licence and attribution, fair use, the liability
  sentence, complaints and corrections, governing law, and the accessibility statement's features, testing record,
  known limitations and response times. The terms' headings went, and the fair-use list is one sentence; the
  wording is the implementer's. The page links to Status. Privacy, Corrections and "If you're named" keep their own
  pages.
- **The footer (the owner, 5 December 2026).** The kit's: About, Methodology, Use it, Corrections, Privacy, The small
  print, Status, Source code, then the independence line, the licence sentence and "Made by Rob Mitchell".
- **About (the owner, 5 December 2026; the words are the implementer's).** Rewritten in the site's own voice, with no
  shared headings: what the site is for, named votes, AI briefings in brief (the full section stays on the
  methodology page), impartiality, who makes it (Rob Mitchell, linking to his note on the hub) with the charity's
  status and the sister sites, independence, and how to report a mistake. The anchors other pages used are kept:
  `#fair`, `#impartiality`, `#running`, `#independence`, `#contact` and `#pages`.
- **The voice (the owner, 5 December 2026; the words are the implementer's).** The family glossary's "Voice" on the
  home page's panel, About, Use it, the small print, the 404 page ("We can't find a page at this address. …"), the
  corrections page and its empty log ("Nothing yet. When we put something right, it's listed here with the date."),
  and the list of councils when a name matches nothing ("No council is called “…”. Towns and villages are part of a
  council: find yours by postcode on wheretheystand.uk.", or, when other choices rule everything out, "No council we
  cover matches these choices. Try fewer of them."). Figures, findings, quotations and the method are unchanged.
- **A line on the 404 page (the owner, 5 December 2026).** "Apologies for absence were received from this page.", in
  place of the glossary's sentence since 6 December 2026 (until then, after it; the owner).
- **The report's thank-you (the owner, 5 December 2026).** "Thank you. We have your report. Every report is read by a
  person, and spotting mistakes is how the record stays right.", then its reference and the response times as before.
  It is true: reports are kept in the site's database, listed by `councils reports list` and `councils waiting`, and
  counted in the family's nightly check of what is waiting for a reply; a person decides each one
  ([`OPERATIONS.md`](OPERATIONS.md), "Reports and the corrections log").
- **A hello in the page source and a humans.txt (the owner, 5 December 2026).** Every page's head
  (`partials/head.html`) starts with a comment saying where the source is, under which licence, who made it and how
  to help; `/humans.txt` names the maker, the typefaces, the records and the source code.
- **The tab's title while a briefing is made (the owner, 5 December 2026).** "Searching the record… | Where Councils
  Stand", then "Writing… | Where Councils Stand" once the text begins, then "✓ Briefing ready | Where Councils Stand"
  when it is checked, and the briefing's own title (decision 33) again three seconds after the reader is back on the
  tab. Sources only, no records, an error or no briefing written go straight back to the briefing's own title.

## 58. A set of hand-checked named votes, planned (the owner, 5 December 2026)

Decision 15 said a test set of checked votes would be built before the beta; the site went to beta without it
(decision 56). On 5 December 2026 the owner asked for the set to be planned, not yet built. The plan is
[`CHECKED-VOTES-PLAN.md`](CHECKED-VOTES-PLAN.md): its purpose, a stratified sample of 400 votes across the systems the
site reads, close and unanimous votes, what is checked against the minutes and how, how the results are measured and
fed back into the parser, the test suite and the site's stated error rate, an estimate of the work, and five things
the owner needs to decide. The numbers and methods in it are the implementer's proposals.

## 59. Complaints, security headers, security.txt, the secret scan, fixture names, restores and the measurement test (the privacy plan of December 2026)

The charity's privacy plan (Part C, items 4 to 9; 5 December 2026), as Where MPs Stand did first (its decision 71).

- **Complaints.** The report form on Corrections gains the family glossary's choice "A complaint about how we handle
  your information", after "Remove a private person's details" and before "Something else", with its hint: the law
  asks for an electronic way to complain (Data Protection Act 2018, section 164A). It is sent and stored as the kind
  `data-protection` (not `complaint` or `privacy`, which the sister sites' older links use for other things). The
  site's check answer counts the open ones (`waiting.complaints`: a count, never a word of one), from which Where MPs
  Stand's `deploy/waiting-alert.sh` names a new one as a complaint in the owner's email. `councils reports list`
  says under one "A complaint about how information is handled (acknowledge within 30 days)". The page's list for
  a reader without scripts, who is asked to email, names the complaint too.
- **Headers.** On the server the front door (Where MPs Stand's `deploy/Caddyfile`) sets every site's security
  headers in place of the site's own, and that is where the family's set was changed. This app sent some of its own
  for when it runs without the front door: they are now the same set. Its Permissions-Policy gains `payment=()` and
  `usb=()`; it sends the front door's content security policy (`default-src 'self'`, `object-src 'none'`,
  `base-uri 'self'`, `form-action 'self'`, `frame-ancestors 'none'`; it sent none before), and while measuring the
  same with exactly the hosts in the kit's `measure-csp.json` added; and `Strict-Transport-Security:
  max-age=31536000`, with no `preload`, on answers sent over HTTPS only. `X-Content-Type-Options`,
  `Referrer-Policy` and `X-Frame-Options: DENY` are as they were. `style-src` keeps `'unsafe-inline'`, as the front
  door's does. (Replaced by decision 62: no `'unsafe-inline'`, and `base-uri 'none'`.)
- **security.txt.** `/.well-known/security.txt` (RFC 9116) with Contact, Expires a year ahead, Preferred-Languages,
  Canonical and a link to `SECURITY.md`, which puts a way round the removal of private people's names first under
  what counts. A test fails once it has expired, and the charity's nightly check warns 60 days before.
- **Secrets and fixtures.** CI's "secrets" job runs gitleaks 8.21.2, pinned by its checksum, over the repository and
  its history, and `scripts/check_fixtures.py`, which fails on an email address in the tests that is not at
  example.org, under `.example` or one of the sites' own. The tests' addresses on councils' real domains
  (barnsley.gov.uk, guildford.gov.uk and others) are now reserved ones.
- **Names in the fixtures.** The fixtures are trimmed copies of real council pages and minutes, and held the names
  of officers, board members who are not councillors and, in the redaction tests, members of the public found on the
  live site. Each is replaced by an invented name of the same shape, in the fixtures (two PDFs among them, and
  their authors), the tests, and the examples quoted in the code's comments and in these documents. Every personal
  name the tests may hold is on a reviewed list, `scripts/fixture-names.txt`, marked as a councillor (with how the
  fixture shows it), as invented or as not a name; `scripts/check_names.py`, run by the "secrets" job and by a test,
  fails on any name-shaped text that is not on it. It finds names by the site's own redaction rules with no
  councillor known (`redact.found`, which `redact.redact` is now written with: the rules are unchanged), as a list
  gives them (a line, a cell or a recorded value that is nothing but a name), and as a meeting's record and a
  PDF's details give them. It cannot find a name in running text with nothing around it that the rules know, as on
  the site itself; a name the text styles "Councillor" is taken for one; and whether a name marked councillor is
  one rests on the review, from the fixture's own words, never a register.
- **Restores.** A restore from a backup would bring back what was erased after the backup was made.
  `src/councils/erased.py` is Where MPs Stand's module, copied unchanged: a record of erasures beside the database
  (`erased.jsonl`: numbers and times, never a name or an address), kept 70 days, longer than any backup lasts. A
  backup or restore brings the record up to date first; the site erases again whatever it names when it starts,
  each night in `councils tidy`, and on `councils reapply-erased`. This site's own, in `src/councils/restored.py`:
  the suppression list is a file beside the database, so a restore leaves it, but the stored briefings come back
  as they were before a name was listed, so each of those three also rewrites the stored copies without what is
  on the list (`scrub.stored_briefings`, reading on only the rows that hold an entry's letters, so the site starts
  as quickly as before); and the record is told of the contact of a closed report in the site's old tables, while
  they are kept (`state.ERASED_TOO`).
  Not covered, and said so in docs/OPERATIONS.md: what was hidden, not erased, after the backup; the search index,
  which a restore does not touch; and the loss of the server with its data folder, where the charity's complaints
  and requests log is the record.
- **Measurement.** `scripts/measure-check.mjs` is the family's browser test, copied from the charity's
  `family/tools/`; `scripts/measure-ci.sh` runs it on a test build with the switch on (CI's "measurement" job): no
  request to a Google host before "Accept", the two buttons the same, "Reject" stores only the choice, withdrawing
  deletes the `_gcl_` cookies. All 19 checks pass on the privacy notice and the home page, under the site's own
  policy.

Tests: `tests/test_security.py`, `tests/test_erased.py`, `tests/test_observe.py`, `tests/test_statements.py`,
`tests/test_cli.py`, `web/src/__tests__/statements.test.tsx`.

## 60. The operations mailbox's address, and how long a closed report is kept (the owner, 6 December 2026)

After the privacy plan's report, the owner asked for two things.

- **The address.** The charity's operations Gmail address is no longer in this repository, which is public:
  docs/OPERATIONS.md, the one place that gave it, says "the charity's operations mailbox". The address is in the
  server's mail settings and in the charity's own operations notes. No setting, script or record of a letter here
  held it (the letters give `admin@wheretheystand.uk`). A test fails if any tracked file holds a Gmail address. The
  privacy notices still say that email goes to "the charity's email account at Google (Gmail)", which names the
  service and not the address. The address is still in this repository's history.
- **Closed reports.** A report's contact address has always gone when the report is closed, but what the reader
  wrote stayed with no limit. `councils tidy` now blanks, six years after a report is closed, what was written, the
  owner's private note and the page or briefing it was about (`src/councils/old_reports.py`, the same module on each
  site on the server, run before the record of erasures' step); the day, the kind and any public note stay, since
  the corrections log is made of them. A report still open is never touched. Both privacy notices say so ("What
  you wrote is deleted six years after the report is closed."), dated 6 December 2026.

Tests: `tests/test_old_reports.py`, `tests/test_security.py`, `tests/test_import.py`, `tests/test_pages.py`.

## 61. The privacy notices' shared blocks come from the family kit (the privacy plan of December 2026)

The charity's privacy plan of December 2026, Part C, item 10: the six sites' privacy notices share six blocks of
wording, and each site held its own copy. They are now worded once, in the family kit (kit 2.9.0, the charity's
`family/kit/privacy.mjs`), and each site takes them from the kit, so a change is made once. The owner's choices of
6 December 2026: one contact address in every notice, and one paragraph about Cloudflare.

- **The blocks.** "Data controller", the paragraph about Cloudflare, "Outside the UK", "Your rights", "Complaints"
  and, in the notice used while measurement is on (decision 36), "Measuring visits for Google's advertising grant".
  What differs between sites is a value in the charity's `family/projects.json`, not a wording: here, that Cloudflare
  carries visits to the shared server, that Anthropic writes the briefings, the sentence in "Your rights" about
  finding what the site holds, and what the site tells Google about and what it never does.
- **Where they are.** The kit's sync, given `--privacy web/privacy`, writes them into `web/privacy`: a `VERSION`
  file with a hash of the rest, `privacy.json`, five HTML files for today's notice and, under `measurement/`, six for
  the notice used while measurement is on. The folder is committed as the sync wrote it and never edited here.
  Kit 2.9.0 is also synced into `web/public/family`, and CI's kit job names 2.9.0.
- **Why the folder is not served.** The measurement set is a draft until the charity is registered and says
  "charity number NNNNNNN", so it must not be at a public address. `web/privacy` is beside the pages and not under
  `web/public`: the build copies only `web/public` and the pages it is told to build, the image the server runs
  holds only the build's output, and the server sends files from that output alone. `scripts/measure-ci.sh` checks,
  on the real build and the running site, that the folder was not copied and that no address under `/privacy/`
  answers.
- **How the notices take them.** When the pages are built, never in the reader's browser. The build's include step,
  now `web/includes.ts`, places `<!--#include privacy/rights-->` from `web/privacy/rights.html` and
  `<!--#include privacy/measurement/rights-->` from the measurement set, and `web/privacy.html` and
  `web/privacy-measurement.html` have such a line where each block's heading and paragraphs stood. The site's own
  sections between them ("Visitors", "People named in council records", "Legal basis") are as they were, in the
  same order. An include line the build can't place now stops the build, where it was left in the page as a comment:
  a mistyped one would otherwise drop a section such as "Your rights" from the notice without a word.
- **What changed for readers.** "Data controller" now opens "Where Councils Stand is a Where They Stand project."
  and ends "Contact: admin@wherecouncilsstand.com."; decision 48's notice had no contact line there. The item about
  Cloudflare under "Visitors" is the kit's paragraph: it names wherecouncilsstand.com and calls Cloudflare "our
  processor", and no longer says "(during an attack, say)" or that the security cookie is Cloudflare's "own". No
  sentence of the site's own stood in that item, so nothing is kept beside it; "Requests aren't logged." is in the
  item about Hostkey, which is unchanged, as are the items about Anthropic and email. "Outside the UK", "Your
  rights" and "Complaints" read word for word as they did. In the draft for when measurement is on, "Outside the UK"
  gains "If you accept measurement, what the Google tag sends goes to Google LLC in the United States, under the
  same certification.", the measurement section says "Google LLC, in the United States, receives" where it said
  "Google receives", and its paragraph on changing your mind ends "Withdrawing your consent does not affect
  measurement made before you withdrew it." Both notices were already dated 6 December 2026 (decision 60).
- **The list item (the implementer's choice).** The kit writes the paragraph about Cloudflare as a `<p>`, and here
  it is one item of a list, so the item holds a paragraph. `styles.css` gives a paragraph alone in a list item no
  space below it, and the item is spaced as the items beside it are.
- **Finishing the draft.** The charity number is the kit's to fill in: once the kit has it, a sync puts it in
  `web/privacy/measurement`. The date in the notice's "Last updated" line is still this site's. The site still
  refuses to start with measurement on while the built notice says `NNNNNNN` or "(draft" (docs/DEPLOY.md,
  "Measurement").

Tests: `tests/test_privacy_blocks.py` (the folder is the kit's, untouched and not served; each notice holds each
block once), `web/src/__tests__/privacy.test.ts` (the build's own include step over both notices),
`tests/test_pages.py`, `tests/test_measure.py`, `tests/test_family.py`.

## 62. After the live audit of December 2026 (the audit plan of 6 December 2026)

On 6 December 2026 the owner had an outside tool look at the live sites, and the charity's plan
(`plans/2026-12-06-audit-plan.md`) kept what held up. These are this site's items; the audit's ids are given. Only
the data page was the owner's own answer; the rest is the plan's, and the details are the implementer's.

- **WCS-02: a question that matches nothing finds no records in "Sources only".** "zzzznonexistent9999" listed 24
  records: the search by meaning always finds the passages nearest a question, however far, and the ranking lists
  them. "Sources only" now ends a question the model reads as out of scope as a briefing does (no search, and "No
  records found." with why), and also takes as out of scope a question that names nothing to narrow the search by
  (a date window aside) and none of whose words is in the minutes searched, whoever read it. It says so in its own
  words ("none of its words is in the minutes"), as the minutes were searched. `/api/search` does the same. It is
  the words that decide, not the meaning: the plan said "nothing above the relevance floor", but the embedding model
  scores "zzzznonexistent9999" as close to a sample of minutes as "bin collections" (0.62 at best for each, where
  the floor is 0.5), so on the real record a meaningless question never fell below it. A question naming a council,
  a party or a kind of meeting still lists what it names; briefings are unchanged (the model writing one says when
  its records don't answer). `rag/pipeline.py` (`nothing_relevant`), `engine.py` (`SearchResult.by_words`),
  `api/app.py`.
- **WCS-03: no PDF debris in quoted minutes, and extracts cut at a word.** `parse/clean.py` takes out control
  characters other than a tab and a new line (a carriage return, vertical tab or page break becomes a new line) and
  pdfminer's `(cid:N)` glyphs (a run between two words leaves a space; anywhere else, nothing): where a document's
  text is read (`sources/documents.py`, `pdf_text` and `minutes_text`, so new loads are stored clean), and where
  minutes text and item titles are made ready to search or show (`scrub.minutes_text`, `scrub.item_title`, so text
  stored before is served clean). "HYPER\u0002LOCAL NET ZERO INNOVATION PROGRAMME" is shown "HYPERLOCAL ...". The
  extracts kept with a named vote (`parse/votes.py`) and a long declaration (`parse/declarations.py`) start and end
  at a word, never inside one ("apman, Clarkson"), with "…" where they were cut. Stored extracts change when the
  votes are read again (`councils parse`); stored minutes keep their debris until they are loaded again, but are
  served without it.
- **WCS-04: "Reset filters" on the councils page**, shown while any of the four choices is made, beside "Try fewer
  of them" (or the line for a name that matches no council) when nothing matches. It puts all four back, shows the
  whole list, says "Filters reset. Showing all N councils." in the page's polite live region (once: the next choice
  clears it) and puts the cursor in the name box. It is the kit's secondary button, 44px tall everywhere.
- **Data and API (the owner, 6 December 2026: the plan's question 8; XF-04, WCS-06).** A short page at `/data`:
  what `/api/meta`, `/api/councils`, `/api/councils/{code}`, `/api/votes/{id}` and `/api/status` give, an example,
  the licence (the site's own text and data CC BY 4.0; what comes from councils' records under its source's terms,
  the Open Government Licence where so) and "Please be gentle" (one request at a time, keep what you fetch, say who
  you are, email before taking much). Linked from About and Use it, not the footer (the glossary's "Footer links");
  in the sitemap and the accessibility check. `/developers`, Where MPs Stand's address for its page, is sent to
  `/data` for good. `/api/openapi.json` is answered but not mentioned (the implementer's choice): it describes the
  questions, reports and statements as well, which aren't for reuse, and robots.txt keeps crawlers out of it. The
  page says the addresses are the pages' own and can change.
- **XF-07: the security policy.** The app's copy of the front door's policy (`measure.FRONT_DOOR_CSP`, decision 59)
  is now `style-src 'self'`, without `'unsafe-inline'`, and `base-uri 'none'`; the front door (Where MPs Stand's
  `deploy/Caddyfile`) is changed the same way in that repository. Before the change every page type was checked in
  Chromium at 1440 × 900, 390 × 844 and as an iPhone 13, served with the stricter header: the home page, a question
  in "Sources only" (with records and out of scope), `/councils`, a council's and an authority's page, a vote,
  `/topics` and a topic, a saved briefing, `/corrections` with its report form, `/data` and the pages of text. None
  reported a violation (a style attribute added on purpose was reported, so the check works). No page has a
  `<style>` element or a style attribute in what the server sends; React's style props are set by script, which a
  policy allows. The measured policy adds the kit's Google hosts to this one as before, and the measurement test
  passes all 19 checks under it.

Tests: `tests/test_api.py`, `tests/test_clean.py`, `tests/test_pages.py`, `tests/test_security.py`,
`web/src/__tests__/councils.test.tsx`.

## 63. What the site said about the record: one-sided votes, meetings without minutes, and legal letters (the overnight audit plan of 7 December 2026, Batch 1)

On 6 December 2026 the owner had an outside tool audit the live sites again; the charity's plan
(`plans/2026-12-07-overnight-audit-plan.md`) kept what held up. Only the wording for legal letters is the owner's
own answer (the owner, 7 Dec 2026, answer 4); the rest is the plan's, and the details are the implementer's.

- **A side that couldn't be read is never printed as 0 (A-08).** Where the minutes give the names on only one side
  of a named vote (`partial`, decision 15), the other sides used to be printed as 0 in the server's text ("For 70,
  Against 0, Abstained 0") and in the app's tally. The server now says "Only one side could be read from the
  minutes: For 70" wherever it gave the counts (a council's votes, the lists of votes by year, a vote's page and its
  description, the home page's latest votes: `plaintext.counts_text`, which `latest_result` already said). The app's
  tally prints "couldn’t read" for a side with no names (`VoteMarks.tsx`), and its lists of links say what the
  server says (`VoteLinks.tsx`). A vote whose every side was read keeps its 0s.
- **Why a meeting has no minutes (A-07, A-08).** "Minutes not published yet" was said beside every meeting without
  minutes in a council's latest meetings, however old. Each meeting now carries its cause as `councils gaps` finds it
  (`gap`, from `gaps.cause`: the cause the load recorded in `minutes_gap`, a cancelled meeting, or one inside the
  120-day refetch window), and both renderers choose the words from it (`MINUTES_GAP`, the same in `api/data.py` and
  `web/src/format.ts`): "minutes not published yet" only for a meeting in the last 120 days; "we couldn’t read its
  minutes" where its document was refused or scanned, or the cause isn't recorded; "no minutes found" where no
  minutes document was found; "cancelled, postponed or withdrawn" (withdrawn added 15 December 2026). A meeting read from its published decisions says so as
  before (decision 42).
- **A council's page says when its coverage is partial**, with the share of its meetings read and why the rest
  weren't, in the councils page's own reasons (`plaintext.partial_note`, `PartialNote` in `council.tsx`). The reason
  "Minutes text for only N% of meetings" no longer ends with the generic "(often published only as documents the
  site wouldn’t serve, or not yet)": it is followed by the causes counted from the store, most first ("Of the 268
  without: 228 no minutes document found; 34 cancelled, postponed or withdrawn; …": `data.why_no_minutes`, counted by the
  directory as `councils gaps` counts them, except that a council stored before causes were recorded counts them as
  unknown rather than working them out again).
- **Caerphilly's minutes (the cause behind 228 meetings with no minutes document).** Caerphilly's agendas introduce
  the minutes to approve with an item of their own, "To approve and sign the following minutes:-", and each set of
  minutes is a separate item named by its meeting and date ("Council held on 5th December 2023."), the document
  attached there. Neither title matched `MINUTES_ITEM`, so no minutes document was ever offered to
  `documents.choose`. Now `MINUTES_ITEM` also reads "To approve (and sign) the following minutes", the items after
  such a heading are minutes items while their titles say when a meeting was held (`FOLLOWING_MINUTES`, `HELD_ON` in
  `sources/meeting.py`), each document found there records the item's title (`earlier_minutes[].item`), and
  `choose` takes a document with no date of its own whose item's title gives the meeting's date. That was the shape
  the plan expected, and it was not Caerphilly's: after the first load on the server `councils gaps W06000018` still
  showed 226 `no_document`. Its cached agendas, sent by the owner the same day, show the real shape: the heading item
  has no title at all (its words, where any, are in the item's text), and each minutes item is titled by the meeting
  alone, "Cabinet held on 22nd July 2026.", with a document of the same title. So an item with no title is read by its
  text, and an item whose whole title is a meeting "held on" a date, the date following at once and ending the title
  (`MEETING_HELD`), is a minutes item with or without a heading before it. A report's title never has that shape
  ("Votes - Council 29th September 2026." is not taken). Tested on XML in the shape of its own agendas in
  `tests/test_minutes_gaps_shown.py`; checked by `councils gaps W06000018` after `councils load W06000018`, which
  reads the cached agendas again. With the documents found, the reload then timed out on every one: Caerphilly's
  agendas link them as `http://`, and its site answers only https (on the server, an `http://` request had no
  answer in 134 seconds; the same document over https came in a second). A document on the council's own site is now
  asked for as the site is reached (`modgov.Client._on_site`); a document on another site is asked for as linked.
  The next reload left 34 meetings `refused`: one document (Cabinet, 5 June 2024) came back as an empty 200, which
  the Modern.gov reader took for a refusal, so it asked for no document after it. As in the other readers, only a
  refusing status (401, 403, 429, 503) or a bot check's page is a refusal now; an answer with no PDF or Word
  document in it is one document that couldn't be had, logged, and the meeting's cause stays unknown.
- **Birmingham's named votes after March 2022.** Fixed in `parse/votes.py` (7 December 2026). Birmingham's CMIS site
  forbids all crawling in its robots.txt, which under decision 21 is no barrier, so its City Council minutes for 2024
  were read once each (nine documents, 44 requests, the crawler named, a second apart). An earlier note here said
  the parser was left alone because of robots.txt; that was wrong, and is corrected by this one. Its minutes have
  every recorded vote, and none was read, for four reasons: names are written "Robert Alden", with no commas, often
  three to a line in columns apart by runs of spaces, which flattening ran together into single words, so the count
  never matched and the vote was left out; a heading names its amendment with an ordinal ("For the First Amendment
  (30)"), which the headings didn't allow; the page's "OFFICIAL" marking falls inside or after a list, broken over a
  page break as "OFF8" and "ICIAL", and was read as a name; and where the PDF lost the gap between two columns two
  names run together ("Narinder Kaur Kooner Raqeeb Aziz"). `member_lines` now reads a line as two or more names
  where its words split into members' whole names in exactly one way (the stored text has its gaps closed up to
  single spaces, so the columns can't be told apart by their spacing); carries a list on past blank lines and the
  page's marking, and drops the marking after the last name;
  and takes two names straight after a heading that counts two ("Abstentions (2)"). The headings take "the first …
  sixth amendment". All ten recorded votes in the 2024 minutes now read, each side equal to its printed count, both
  from the document's text and from the text as stored; a line that doesn't split into members' names, or splits
  more than one way, is left as it was. A name the minutes misspell ("Kath Hartly") still matches no member, so a
  line holding it isn't read and its vote is left out by the count check, as before: the server's run shows how many
  remain. Tested on text in that shape
  (`test_birmingham_columns_without_commas`). On the server, `councils parse E08000025` reads the stored minutes
  again. Its 88 meetings with no minutes document are in its coverage note.
- **`with_decisions` is 0 for both.** Expected for Birmingham: CMIS publishes no decision record apart from
  minutes, so the reader never reads one (decision 42). For Caerphilly it means none of its meetings without minutes
  had a decision published in the web service's items; `minutes_probe.py agendas` shows, item by item, whether a
  cached agenda has one.
- **Corrections.** Both fixes correct what pages said about named councils and councillors, so the corrections log
  says so, dated 7 December 2026. The log takes corrections the site makes in its own code from
  `config/corrections.toml` (`[[published]]`: a day and a note), among the closed reports and withdrawn briefings by
  date (`replies.published_corrections`).
- **Legal letters (the owner, 7 Dec 2026, answer 4).** "If you’re named" said letters claiming legal liability go
  straight to the trustees, who aren't appointed yet. It now says, as the impartiality policy does: "Until trustees
  are appointed, letters claiming legal liability, such as defamation, go to the founder at admin@wheretheystand.uk;
  once they are appointed, to the trustees." No personal name and no postal address. "The trustees review the log at
  each meeting" is "once trustees are appointed, they review the log at each meeting".

Tests: `tests/test_minutes_gaps_shown.py`, `tests/test_corrections_log.py`, `web/src/__tests__/draw.test.tsx`;
`tests/seo.py` sets the partial note aside for the parity tests (8).

## 64. Briefings: every piece marked, the citation after the clause, "In brief", and topic pages held back (the overnight audit plan of 7 December 2026, Batch 2)

The charity's plan of 7 December 2026, Batch 2. The rule for topic pages is the owner's own answer (the owner,
7 Dec 2026, answer 1), as is "In brief" carrying decisions and figures only (the owner, 7 Dec 2026, answer 18); the
rest is the plan's, and the details are the implementer's. Readers' own briefings still show text with no source,
marked (the owner, 21 November 2026, answer 9).

- **Screen-reader text on every piece.** A passage with no source that runs across two bullets or lines is drawn
  in pieces. Only its last piece had the words "(no source)" for a screen reader, and the visible tag; the first
  had the id that "Show the first" goes to. Now every piece has the words, and the visible tag is once, on the first
  piece of the first such passage, where "Show the first" lands (`api/checked.py`, `components/Briefing.tsx`, the
  same).
- **Instructions "7".** A citation goes after the whole clause it supports, the names and vote tallies from the same
  source included, never before them; "In brief" carries decisions and figures only (what a council decided,
  agreed, rejected, spent or set, and the counts and amounts the minutes give), never one party's or councillor's
  charge or criticism against another (the audit's Staffordshire example), which goes in the group's section,
  attributed and cited. `INSTRUCTIONS_VERSION` is "7", so no briefing written under "6" is served again.
- **A topic's new version that names someone in text with no source is not published (the owner, 7 Dec 2026,
  answer 1).** Topic pages go live every Sunday with nobody reading them first. So where any text with no source
  (no citation given, or every citation failed: `checked.flagged`) in a new version names a person, by an honorific
  (Councillor, Cllr, Mr, Mrs, Ms, Miss, Dr, Sir, Dame, Lord, Lady, Baroness, Alderman, Cynghorydd) or by the name of
  a councillor its sources name (not inside a council's name of more than one word: "Bath and North East Somerset's
  Cabinet" held one back on 13 December 2026), or gives a vote tally (a number beside for, against, abstained, voted or members,
  or "30 votes to 12"), the new version isn't saved as the topic's, and the previous one stays
  (`topics.held_back`, after the "no records" step in `topics.refresh`). The run's log says so, with the words that
  held it back ("not published: text with no source names a person: “…”, so the previous briefing stays"), the
  topic's last check records it (`councils topics list`), and it counts as a failure, so the run exits 1 and the
  timer's alert email is sent with its log: this site's weekly report has no email of its own. The briefing was
  paid for, and is counted. (Since 23 December 2026 the topic is written once more in the same run first: decision
  88.) The methodology page says so in a sentence. The family's record of the rule is the
  charity's `family/BRIEFINGS.md`.

Tests: `tests/test_topics.py`, `web/src/__tests__/briefing.test.tsx`, `tests/test_parity.py` (the version).

## 65. Links into a council's page, table captions, one #website node, and the small print (the overnight audit plan of 7 December 2026, Batch 4)

The charity's plan of 7 December 2026, Batch 4, the Councils bullet. Fair dealing and the 600-character extracts are
the owner's own answer (the owner, 7 Dec 2026, answer 19); the rest is the plan's, and the details are the
implementer's.

- **Ids on a council's page.** Its sections have ids, for links to them: `#control` (Party in overall control, or
  Mayor, Mayors or Control on an authority's page), `#members` (Members by party, or Members), `#named-votes`,
  `#meetings` (Latest meetings), `#budget-votes` and `#votes-by-year`, the same in the server's HTML
  (`api/plaintext.py`) and the app (`council.tsx`); the app's "Meetings by year", which the server doesn't write,
  is `#meetings-by-year`. Each named vote has its own, `vote-` and its id with anything but letters, digits and
  hyphens made a hyphen (`#vote-E08000038-1-10-0`, `vote_anchor`, `voteAnchor`), given once on the page: in the
  latest 25, or else in the list of every vote by year. `tests/seo.py` sets the ids aside for the parity tests (9).
- **Captions on /councils' four tables**, read by screen readers and not shown (`wts-vh`), saying what each table
  holds; the "Not covered yet" table's headers have `scope="col"` like the others'.
- **One `#website` node on the home page.** The family kit's `publisher.html`, in every page's head, gives the
  site's WebSite node with the charity as publisher; the home page no longer adds a second of its own.
- **/data** names `gaps` (meetings without minutes text, by reason: decision 63) and `party_from_lists` (the share
  of attendance whose party came from Open Council Data's lists) among `/api/councils`' fields.
- **The methodology states decision 56's rule for "A close vote"**: of the newest eight in the latest named votes
  that have every side's count, a title, a result that agrees and a plain for and against, the one with the
  smallest margin, headed "A close vote" when the winners had no more than five in eight of the votes for and
  against; otherwise the newest, headed "The latest named vote".
- **Fair dealing (the owner, 7 Dec 2026, answer 19).** The small print says the minutes are quoted as fair dealing
  for criticism, review, quotation and news reporting (section 30 of the Copyright, Designs and Patents Act 1988).
  A topic's page quotes at most 600 characters of each passage, cut at the end of a word with "…", in the page and
  in the data its script reads (`topic_pages.extract`, `EXTRACT_MAX`); the source links to the council's minutes,
  which have the rest. Readers' own briefings and a week's briefing at its own address are unchanged.

Tests: `tests/test_pages.py` (`test_the_audits_small_fixes_of_7_december`, and the home page's structured data),
`tests/test_topics.py` (the extracts).

## 66. Kit 2.11.0: printing (the overnight audit plan of 7 December 2026, Batch 3)

The family kit's 2.11.0, copied with `node family/kit/sync.mjs --site councils` from the charity's repository (CI's
kit check is at "2.11.0"), adds the family's print rules to `kit.css`. The site's part, as the kit's README
("Printing") asks; the choices of what to mark are the implementer's:

- **`print.js`** is loaded on every page (`web/partials/head.html`, `defer`), since this site loads scripts: it
  opens every closed `<details>` (the votes by year, say) before printing where the browser can't do it in CSS.
- **`wts-print-bare`** on the links whose words are their address ("wheretheystand.uk" on About and on /councils,
  and a briefing's "Link to this briefing"), so their address isn't printed twice.
- **`wts-keep`** on vote cards: the latest votes on a council's page and the home page's latest named votes, each
  kept on one page where it fits.
- **`wts-noprint`** on the home page's "Questions to try", which are buttons that fill the question box. The kit's
  own rules already leave off the question box, the search forms and the kit's buttons; the record panel's
  "Previous source" and "Next source" are inside the panel, which the kit leaves off.

Also: a council page's partial-coverage note (decision 63) says the share of meetings read only where it is under
100%; a council partial for another reason (its record starts late) says "Partial coverage." and the reasons.
Checked by printing Barnsley's page on the fixture site to PDF (Birmingham's isn't in the fixture record).

Tests: `tests/test_family.py`, `tests/test_sisters.py`, `tests/test_minutes_gaps_shown.py`.

## 67. wts-core 0.4.1: checking rules version 3 (the overnight audit plan of 7 December 2026, Batch 2, item 1)

The site takes wts-core 0.4.1 (the wheel's address in `pyproject.toml`, `uv.lock`, and the shared workflows and
actions at `@v0.4.1` in CI), as `docs/UPGRADING.md` in wts-core says. Its one change a site sees: the checks on
briefings are version 3, in which the full stop after a person's initial ("Councillor P. Maginnis") ends no
sentence, so this site's topic pages no longer flag "Councillor P." as a sentence with no source. Reports are
stamped `"rules": 3`; the tests that expect the stamp say 3. Saved briefings stamped 2 are judged again when shown,
as before. The free replay over the kept briefings (`councils eval replay`) was run in the tests, on briefings a
stand-in model wrote; the real archive's fixtures are on the server only (`docs/EVALUATION.md`), so the owner runs
it there.

## 68. Named votes that don't add up are never shown, and names go only to the member they fit (the research plan of 8 December 2026, K2 to K4)

The live check of 8 December 2026 found councillors on the wrong side of named votes, or another councillor in
their place: Portsmouth's "voted in favour Councillor ..." read as a side given after the names, so every name was
shown abstaining; Manchester's "Voting against -" (no one) taking the abstainers' heading's names; Durham's
"spoke in favour of the Amendment" read as a vote; Renfrewshire's amendment, listed first, shown as the motion;
Dundee's "(14);" and "declining to vote"; "Hannah Brent" put on Councillor Ryan Brent; two Newports on one member.
The owner's answer (the plan, approved 8 December 2026): a vote is published only if everything the minutes print
about its counts agrees with the names read; anything else is left out and counted.

- **The guard** (`votes.refusal`, run by `extract.py` on every vote read from text): every count of a side the
  minutes print around the vote must equal the names read on that side: a count beside a heading ("For (43)",
  "FOR – 71 Members"), at the end of a list ("... and Tolland (14);"), in a sentence ("11 members having voted for
  the amendment", "31 for, 48 against and one abstention") or "carried by 4 votes to 2" (that pair in either
  order, as clerks write it both ways). And no member may be on one side twice. Each refused vote, and each vote the
  reader found but could not read, is stored with its reason in a new `refused` table; `councils parse` prints
  `refused_votes` per council. The implementer's choices: a vote whose abstainers the minutes count but don't name
  ("rejected by 47 votes to 7 with 1 abstention") is refused, not shown as partial, since its counts would be
  wrong; a list count is read only after a name that was read ("Declined to vote (1)" and "Total (36)" are not a
  list's); tables keep their own checks.
- **The reader** (`parse/votes.py`): a heading that runs into "Councillor" is a heading, not a side after names
  (Portsmouth); a dash for a side, after a side with names, is none (Manchester); who spoke is no side (Durham);
  a Scottish division's amendment is its second side in either order (Renfrewshire); a count closing a list and
  "declining to vote" (Dundee); a count after a dash ("Watson – 37", East Lindsey); headings in capitals with no
  colon (East Sussex); "Not in Favour" is against (Newham); "Absent/Did not vote", "Total in favour", "Reason for
  the decision" and "voting for and against" are no sides (Plymouth, Gosport, Dartford); "(Total: 1)" is no part of
  a name. The outcome is read only before the next "moved" or "resolved" (K5).
- **Matching names** (`Matcher.match`, K3): a first name or initials written must fit the member: "Hannah Brent" is
  never Councillor Ryan Brent, "Dean Cohen" never Philip Cohen; short forms ("Bob" for Robert) and one-letter
  differences in longer names still fit. Where several members fit, the one whose first name or all of whose
  initials the written ones are ("E M Giles"); otherwise none. "MA" is no longer taken for a degree ("McKillop
  MA"). Within one vote, where two different names were matched to one member, the member goes to the name that
  fits them best (their whole name, then their first name or its initial written first) and the other is matched
  again without them: "T Rowley" is Tony Rowley, so "Mrs A M Rowley" beside him is Margaret Rowley; "Sophia
  Choudhary" is Sophia, so "the Mayor (M.S. Choudhary)" is nobody listed; "L Newport" is Councillor L J Newport, so
  "J Newport" is nobody listed. Where neither fits better ("Mr Cole" and "Mrs Cole", "Bailie Scott" and "Scott"),
  the vote is refused rather than one member counted twice or the second dropped silently.

- **The result** (K5): `titles.outcome`, which already kept a result that contradicts the counts out of titles,
  now sets the result everywhere a vote is given (`Data._make_votes`: the vote's page, the council's page, the API,
  the plain pages and a briefing's sources). "Agreed" and "approved" count as carried, "defeated", "fell" and
  "rejected" as lost. The live check found 299 such votes.

Re-reading the live site's extracts of all 10,993 named votes with the new reader (8 December 2026). 1,127 were
read from tables and were not re-read here. Of the other 9,866, the old reader gives the live result again from the
extract for 9,086: of those, 8,248 are unchanged, 205 change (sides now read that were lost or misplaced: abstentions
read, Manchester's sides the right way round) and 633 are refused or not read (237 for a "for" count that the names
don't make, 174 for one member twice on one side, 57 for names under headings that make no vote; most are the live
site's errors: a candidate election read as a vote, "spoke in favour" read as a side). The other 780 extracts are
cut short, so only the full minutes can tell: 184 unchanged, 10 changed, 586 not read from the extract. So about 2%
of named votes change and between 6% and 11% are refused. The owner re-parses on the server and compares before
unhiding (docs/OPERATIONS.md, "After a parser fix").

Tests: `tests/test_votes_guard.py` (each from the minutes' own words), `tests/test_ocr.py`.

## 69. A briefing says what a vote was on, never that a council resolved what a motion proposed; loaded questions (the research plan of 8 December 2026, B3, B5 and answer 10)

The live check found a briefing that said Kent "resolved" what a lost motion had proposed (CNL-06). The owner's
answers (8 December 2026, the plan's B3, B5 and its answer 10):

- **Each named vote in a source** (`rag/sources.py`, `vote_blocks`) is given with what it was on, as its page labels
  it ("Amendment 2", with its mover where they are a councillor, as on the page), the minutes' own words just
  before it (at most 300 characters, from a sentence's start, with non-councillors' names removed as everywhere),
  which say what was put to the vote and who moved it, and its result only where the result agrees with the counts
  (K5). The page's list of the item's votes shows the same text.
- **Instructions version 8** (`config.py`, `rag/prompts.py`): rule 13, a motion or an amendment only proposes, and a
  briefing never says a council resolved, agreed or decided what one only proposed; a vote is reported as on what
  the words before it say. When a question takes for granted something the records supplied don't show, the first
  line of "In brief" says so, in a sentence that begins "The records supplied do not show" (which the checks take
  for a note on the evidence, so it needs no citation), not only at the end. A group's heading must fit every
  example and quotation under it. Briefings cached under version 7 are not served again.
- **A quotation not found word for word, in "In brief"** (answer 10) is shown without its quotation marks, as the
  briefing's own words, still marked "Not found word for word", and a screen reader is told "the briefing's own
  words: not found word for word in the minutes cited for them". Elsewhere it is shown as before. Both the
  server's page (`api/checked.py`) and the script (`Briefing.tsx`). The methodology says so.

The implementer's choices: the wording of rule 13 and of the two new lines; the label is left out where it only
repeats the question ("on the motion (Motion)"). Tests: `tests/test_parity.py` (what the model is sent, set aside
as deliberately changed), `tests/test_pipeline.py`, `tests/test_checked_briefings.py`,
`web/src/__tests__/briefing.test.tsx`.

## 70. A council's page leads with its decisions; finding a council by postcode; an example about control (the research plan of 8 December 2026, C1 to C4)

The owner's plan of 8 December 2026 (Batch 1, C1 to C4):

- **C1, the council page's title and description.** The title is "{Council}: councillors’ votes and decisions |
  Where Councils Stand" (for a council whose record is loaded; a strategic authority, or a council not yet loaded,
  keeps its name alone). The description starts with who is in overall control ("Labour in overall control." or
  "No overall control.") and then the latest named vote: "Latest named vote, {date}: {what it was on}, {result}."
  The result is given only where it agrees with the counts (decision 68, K5). Where that would make the description
  longer than 155 characters, the next shorter form is used.
- **C2, "Recent decisions and named votes" first.** It is the first section after the council's summary, the
  landlords' links and the button to ask: the latest meeting, with its date and a link to the latest meetings, then
  the latest 25 named votes, newest first, with a link to every named vote by year. The page's sections below it
  are as they were. Both the server's page (`api/plaintext.py`, `recent_first`) and the script (`council.tsx`,
  `RecentFirst`).
- **C3, finding a council by postcode.** A box on the councils page, in place of the line that sent readers to
  wheretheystand.uk/find. The postcode goes to the charity's lookup, and the reader goes to their council's page, or,
  where the postcode is in a district and a county, to the councils page with both named. A postcode that isn't one,
  that the lookup can't find, or a lookup that can't be reached, each has its own sentence.
- **C4, one home page example about control:** "Which party runs Bristol City Council, and how did councillors vote
  on its budget?", in place of "What has Barnsley’s full council decided about libraries?", so the examples stay six.

The implementer's choices:

- **The site's server asks the lookup** (`POST /api/find`, `api/find.py`), not the reader's browser. The family's
  content security policy lets a form post only to the site that sent it (`form-action 'self'`), and that policy is
  the front door's, in another repository. The server sends the postcode, and nothing else, to
  `https://wheretheystand.uk/find`, reads the council pages its answer links to, keeps the ones this site lists, and
  answers with a redirect (303). The postcode is never stored, logged or put in an address; only the councils found
  are (`/councils?found=...`, at most three). The lookup is given 8 seconds. The address is under `/api/`, which
  robots.txt keeps out of search engines, as every address that takes a POST is. There is no rate limit of its own:
  the lookup has one, and a refusal from it reads as "can't be reached".
- **The privacy notices** (both, dated 8 December 2026) gain one item under "Visitors" on the postcode box, linking
  the lookup's own notice (`wheretheystand.uk/privacy#postcode`).
- **Bristol** for C4: it has no overall control on the live site, and its budget meetings of February 2025 and 2026
  have 25 named votes between them. The question finds Bristol's minutes and groups by control.
- The latest named vote in the description is the first in the page's own list of named votes, which is newest
  first.

Tests: `tests/test_pages.py` (the title, the description, the section's place, the postcode box and the redirects,
with the lookup's answer faked), `tests/test_titles.py`, `tests/test_pipeline.py` (the example),
`tests/test_parity.py` and `tests/seo.py` (the council page and the home page's examples, set aside as deliberately
changed), `tests/test_privacy_blocks.py`, `web/src/__tests__/councils.test.tsx`, `web/src/__tests__/privacy.test.ts`.

## 71. Hiding the wrong votes, reading every council again, and the correction (the research plan of 8 December 2026, K1 and K6)

The plan has the owner hide what is known to be wrong before the fixes of decision 68 are deployed (K1), then read
every council again, compare, show again what now reads correctly, and add one dated correction (K6). Prepared, not
run:

- **`deploy/hide-2026-12-08.sh`** hides 321 votes, listed from the live site's own pages of 8 December 2026: both
  Manchester votes (`19919:0`, `19920:0`), Durham's `73842:0`, all 56 Renfrewshire votes, the 19 Dundee votes whose
  minutes say "declining to vote", the 73 partial votes showing only an Against or only an Abstained side (71 not
  already listed), and the 177 votes with the same member twice on one side (172 not already listed). Each note says
  what is being checked, for the reader who sees it in the vote's place.
- **`scripts/compare_votes.py`** compares a copy of the votes taken before `councils parse` with the votes after, and
  says what became of each hidden vote, with the command to show it again where it reads differently.
  `docs/OPERATIONS.md`, "After a parser fix", gives the steps in order.
- **The correction** (`config/corrections.toml`, 8 December 2026) says what the votes got wrong, with the examples
  the live check found, and what the site does now. The methodology says how a name is given to the closer fit.

The implementer's choices: the notes' wording; a vote is shown again only after the owner checks it against the
minutes, never by the script; a hidden vote the reader now leaves out stays hidden (it has no page). The correction
says every council's minutes have been read again, so it should be deployed on the day `councils parse` is run.

## 72. The Ombudsman's figures on a council's page (the research plan of 8 December 2026, C5)

The plan's C5: the Local Government and Social Care Ombudsman's figures for each council (complaints decided, the
share upheld and compliance with its recommendations, per year, from its annual review data), on the council's page,
with the source and the year, in the publisher's own terms, with no ranking and no judgement words; its reuse terms
checked first, and a link to its page for the council in their place if they don't allow reuse.

- **Its terms allow it.** The Ombudsman's copyright page (<https://www.lgo.org.uk/copyright>, read on 8 December
  2026): "You may re-use the information on this website free of charge in any format", on four conditions:
  acknowledge the source and its copyright when supplying it to others; reproduce it accurately, without amendment;
  don't use it in a misleading way; don't use it mainly to advertise a product or service. So the figures are shown,
  as published, with "© Commission for Local Administration in England" (the body that runs the Ombudsman) and a link
  to the data, and the council's own page on the Ombudsman's site is linked as well. The small print says the
  figures are the Ombudsman's and under its terms, not the site's CC BY 4.0.
- **What is shown** (`ombudsman.py`, `api/plaintext.py`, `council.tsx`): "Complaints to the Ombudsman", after who
  runs the council and before its MPs (on a council not yet read, after its links to Where Landlords Stand), for
  every council in England: a row for each year from 2018-19 (when the record starts) with complaints and enquiries
  decided, investigated, upheld, the uphold rate and compliance with recommendations ("100% of 107"); the
  Ombudsman's own words for "upheld" and for compliance quoted under it; "No investigations" (its words) and "None
  recorded" where there is nothing to give a rate of. Not the averages of similar authorities, the upheld decisions
  per 100,000 residents or the satisfactory remedy rate, which the sheets also give: the first two compare councils,
  and the plan names three figures. The API gives the same as `ombudsman` on `/api/councils/{code}`.
- **Where it comes from:** `scripts/ombudsman.py` builds `data_static/ombudsman.csv` from the yearly XLSX data sheets
  (docs/DATA.md says how names are matched; a county council that has gone is never matched to the unitary council
  that replaced it). It is run once a year by hand (docs/OPERATIONS.md, "The Ombudsman's figures"): nothing is
  fetched from the Ombudsman while a page is served or by the nightly update.
- **Checked against the primary source:** for 2023-24 to 2025-26, the years the Ombudsman also publishes as CSV,
  every figure the site keeps for every council (4,755) is what the CSV prints; 48 council-years chosen at random,
  from 2018-19 to 2025-26, were compared with the Ombudsman's own page for the council and year: 47 agree in every
  figure, and Kirklees's compliance outcomes for 2021-22 are 12 in the data sheet and 13 on its page (the site
  gives the sheet's figure, as the annual review data, with its year).

The implementer's choices: the section's name and its place; "Decided" for "complaints and enquiries decided" in
the table's heading, with the full words in the note under it; investigated as the sheet's "Not Upheld" and
"Upheld" together, as the Ombudsman's own page for each council gives it; England only, since the Ombudsman covers
no other nation (Wales's, Scotland's and Northern Ireland's public services ombudsmen publish their own figures,
not added); councils only, not strategic authorities, whose rows the sheets also have. Tests:
`tests/test_ombudsman.py`, `web/src/__tests__/ombudsman.test.tsx`, `tests/seo.py` (the section and the API's field
set aside in the parity tests).

## 73. The council parser's remaining items, and two questions that ask the opposite (the research plan of 8 December 2026, K7)

The plan's K7: the audit's parser items left after Batch 0 (none of which puts a councillor on the wrong side), the
evaluation set's pair of opposite questions (CNL-03), and the same re-read as Batch 0 after the change.

- **Casting votes (PAR-FC-04).** Where the names read make a tie and the sentences after the lists say the chair
  gave a casting vote, and to which side ("the Chair had a casting vote, which she used to vote against the
  amendment"), the result is "carried on the casting vote" or "lost on the casting vote" (`parse/votes.py`,
  `_casting`). One that was declined gives none of its own; one said of the other question (a vote on the motion
  after "in favour of the amendment") gives none; where it and the result the minutes give disagree, no result is
  shown. A casting vote shown beside sides that are not equal is not shown (`titles.outcome`, and the app's
  `shownOutcome`).
- **Role titles kept in names (PAR-FC-07).** A council's lists often write a role with a name ("David Cameron, the
  Lord Provost", "The Right Worshipful the Lord Mayor Councillor Gemma Rolstone", "Barry Rawlings - Leader of the
  Council and Cabinet Member for ...", "Elected Mayor, Gordon Oliver"), and often the role held now, not on the
  vote's date. `votes.plain_name` takes it off: names on votes' pages, meetings' attendance and briefings' source
  cards are shown without it (a peer's "Lord" is a name and stays). The matcher no longer reads a title in a name: a
  name written only as a role ("Lord Provost", "Depute Provost", "the Convener", "Mayor") is matched only to the
  member the meeting's attendance records in that role, and to no one otherwise. Before, "Lord Provost" could match
  a member listed as "..., the Depute Provost" by the last word of the name (Aberdeen, 14 December 2020, where the
  K2 guard then refused the vote, the same member being on one side twice), and a member listed as "Jay Mercer -
  Leader" could not be matched by "Mercer".
- **"Carried" said of the motion or the amendment (PAR-FC-10).** In a Scottish division between a motion and an
  amendment, "carried" alone doesn't say which: the result is now "motion carried" or "amendment carried" where the
  words say which ("Council agreed the amendment"; "the motion was lost" is the amendment carried), and none where
  they don't, nor where they speak of one of several numbered amendments. 63 live votes of 8 December showed
  "carried" where the amendment won. A result already stored as "carried" or "lost" on such a vote is no longer
  shown, until the council is read again. After a vote on an amendment, "the substantive (or original) motion was
  carried" is the next question's result, not the amendment's. A heading "For the motion" is not taken to mean the
  vote was on the motion: minutes use it for votes on amendments too.
- **Page headers and footers in PDF minutes (PAR-FC-11).** `votes.without_page_marks` takes out a line that is a
  page's number ("Page 21", "Agenda Item 7 - page 15", "The City of Edinburgh Council – 19 September 2019 Page 4 of
  46") and the line next to it where that is only what the page prints ("200224 Council Mins"): never a line that
  could be a name or a heading, and the words of a page-number line that could be names stay. Lists that ran into
  a footer were refused by the count check (East Cambridgeshire: "FOR: (9) ... Wade and Wilson Page 21 200224
  Council Mins AGAINST: (14)"). Reading PDF columns properly (about six hours more in the plan) is not done.
- **Lists that run into Falkirk's and Edinburgh's "Decision".** A list now ends before "Decision" and a capital
  ("... Webber and Whyte Decision To approve the motion"), where the last name was lost.
- **Bristol's vote table (PAR-FC-13).** Its table of 12 February 2026 has a column of surnames and one of whole names
  ("Townsend | Ani Townsend"), read as one name ("Townsend Ani Townsend"), which matched no one for four members.
  The whole name is read, with the surname column's spelling where the two differ by a letter ("Malik | Abdul
  Mali").
- **Two questions that ask the opposite (CNL-03).** `eval/questions.toml` holds "Why did Kent County Council decide to
  stop taking unaccompanied asylum-seeking children?" and "... decide to take more ...", each naming the other as
  `opposite`. `councils evaluate` reports any filter on which the two are read differently, as a problem for each,
  even where both are read wrongly: the wording takes a side, the reading must not. Each must find Kent's minutes,
  and a briefing of either says first where the records don't show what it takes for granted (decision 69).

**The re-read** (as Batch 0's, decision 68): every live named vote of 8 December (10,993) read again from its extract
with the parser before this change and after it, with the vote's members and the council's other matched members.
1,127 were read from tables (not from text); 1,217 neither parser reads from the extract, which is cut short. Of the
other 8,649: 8,568 the same; 68 with a name matched differently and every side the same (Leicester's "Soulsby (City
Mayor)" and Cambridgeshire's "Mercer" and "Raby" now matched; 19 Aberdeen votes' "Cameron" and 3 Middlesbrough votes'
"Cooke" now unmatched, as the re-read pools members from every year, where the server matches from the meeting's own
list and those of the year around it); 11 with a side's names changed, all before "Decision": 9 with the last name
of a list now read, which the minutes give and the site missed (7 in Edinburgh, 2 in Hart), and 2 with a last name
cleaned of the words after it (Falkirk's "Baillie Kerr Decision", St Albans's "T. Heritage COUNCIL DECISION That");
2 read where they weren't (Adur's and Worthing's "Abstentions: (0) Decision The Executive"); none newly refused. 331
show a different result: 240 Scottish divisions now say which of the two was carried, 43 say nothing where they said
"carried" or "lost" and the minutes don't say which, 43 say a tie was decided by the casting vote, and 5 have a
result where they had none. Every changed side, every casting vote and a sample of the Scottish results were
compared with their extracts; none says other than the minutes. East
Cambridgeshire's 26 minutes documents with named votes, read whole: 46 votes before, 50 after (the four that the
footers refused, each checked against the minutes, names and sides as printed), the other 46 unchanged. Bristol's
13 votes of 12 February 2026: 855 names now written once, 50 more matched (four members), none matched differently.

The implementer's choices: the result's wording ("carried on the casting vote", "motion carried"); a result shown
only where the minutes say it, never inferred from the counts; no result where a casting vote and the minutes'
result disagree; the opposite pair's subject, which the record holds (Kent's minutes); a pair checked only for being
read the same way, since the evidence found for two wordings may rightly differ. `scripts/compare_votes.py` now also
counts and lists votes whose result is read differently. The correction (`config/corrections.toml`) says what the
pages said that was wrong; like decision 71's, it should be deployed on the day `councils parse` is run. Tests:
`tests/test_votes_k7.py`, `tests/test_evaluate.py`, `tests/test_compare_votes.py`, `web/src/__tests__/draw.test.tsx`.

## 74. wts-core 0.4.2: checks version 4, and spelling that never changes a quotation

The site takes wts-core 0.4.2 (the wheel's address in `pyproject.toml`, `uv.lock`, and the shared workflows and
actions at `@v0.4.2` in CI), as `docs/UPGRADING.md` in wts-core says. The checks on briefings are version 4. What a
reader may see:

- Citations the model sends on a block with no words of its own, straight after a passage with none, now cite that
  passage's last sentence, which is shown as cited; before, the whole passage was marked "No source".
- The venue and date of words just cited, closing their sentence ("… [1] at the Full Council meeting on 14 October
  2025."), are no longer marked "No source". A claim after the date still is.
- A "No records found." answer has no quotation checked, so a title it echoes from the question is no longer marked
  "Not found word for word", and the strip counts no quotations.
- Making the model's own words British never changes a quotation: words in single curly marks, and in a cited
  passage every word the cited minutes spell as they are, keep the minutes' spelling. "Belize" and "Brize Norton"
  are no longer respelt at the start of a sentence.

Fewer false "No source" marks also means fewer topic briefings held back by decision 64's rule. Nothing is newly
flagged. Saved briefings stamped 3 or older are judged again when shown, as before; the recheck applies the first
three changes, and only ever clears a mark. Reports are stamped `"rules": 4`, so the share cards, whose file names
carry the rules' number, are drawn again. The tests that expect the stamp say 4 (`tests/test_parity.py`,
`tests/test_checked_briefings.py`, `web/src/__tests__/fixtures/shown-briefing.json`); no recorded briefing in
`tests/test_parity.py` holds any of the changed cases, so every report there is otherwise as before. As with
decision 67, the free replay was run in the tests on briefings a stand-in model wrote; the real archive's fixtures
are on the server only (`docs/EVALUATION.md`), so the owner runs `councils eval replay` there. Tests:
`tests/test_verify.py` (the first three changes through this site's verifier; each fails on 0.4.1).

## 75. The vote parser's third round: page numbers, elections, brackets, tables, results and matching (the research plan of 8 December 2026, K8)

Approved by the owner on 8 December 2026, after the check of the hidden votes (docs/research/unhide-check-2026-12.md).
Every fix is from minutes the site showed wrongly, with a test from their own words (`tests/test_votes_k8.py`), and
none may put a named councillor on a side the minutes don't give them (K2): where a layout can't be read safely, the
vote is left out and counted.

- **Page numbers and lost commas (Nuneaton and Bedworth).** "J. - 73 - Jackson", "K. Wilson - 58 - AGAINST" and a
  page header run into a list are taken out before a list is read; "T. Venson C. Watkins" is two names; the misspelt
  "ASTENTIONS" is a heading. A double-barrelled name written with a spaced dash ("R. Baxter – Payne", "Coates-
  Jarman" as "Coates- Jarman") is one name, everywhere.
- **Elections between nominees are left out and counted, not read.** A side headed by a person ("The following
  members voted in favour of Councillor Gemma New", "FOR COUNCILLOR W.J. HANCOX:", "the Chairman voted for
  Councillor Jordan") is a vote between people, which has no for and against: the whole vote is left out, with the
  reason "a vote between nominees (an election)", counted once for each election, not for each nominee. Reading them
  would need a page for a vote with candidates instead of sides; that is a product change, not a fix. A vote on a
  single nomination ("There were no other nominations ... The following members voted in favour") is still read.
- **Lists in brackets (Fareham).** "( I Bastable, Mrs S Bayford, ... S D T Woodward voting in favour and Councillor J
  M Englefield voting against)" is read name by name, with the side after the names.
- **Tables.** A table vote with one member matched twice on a side is left out like a text vote (Guildford); a
  table's repeated heading row is not a name (Test Valley); initials on their own are never a name ("A W G A
  Stockwell" is one member, Broxtowe).
- **Results.** A vote's result is the one said of its own question: the nearest "motion" or "amendment" before the
  result word decides which it is (Renfrewshire), "neither the motion nor the amendment ... both fell" is no result,
  a resolution after an amendment's vote is not the amendment's result, and a result the counts contradict is not
  shown (`titles.outcome` already hid it; the parser now drops it too).
- **Matching.** Letters after a full name ("Stephen Sowerby MA", "Dean Cohen BSc (Hons)": Barnet) are taken off, but
  "MA" after a surname alone stays part of the name ("McKillop MA"), as decision 68 keeps; "CouncillorThavathuray"
  is "Councillor Thavathuray"; a hyphenated surname matches its parts and a shorter first name (Wigan); "County
  Councillor" is a title (Pembrokeshire). A surname alone is still never matched where a first name conflicts (K3).
- **Words that are no side or no name.** What a councillor said they would do is not how they voted ("would not be
  voting for the proposals": Greenwich's `4672:0` shows the councillor who said it voting for, but its minutes are
  behind a check this machine can't pass, so whether the fix reads it correctly is for the server's comparison); "for the following related initiatives:" and "drawn for the Appeals Panel as
  undernoted:-" in a motion's text are no side heading, and "That the United Kingdom abstained on this vote" is no
  abstainer (Renfrewshire); "(Against: 27, For: 17)" before the lists is a count, not a list (South Ribble). A list
  ends at "Total For:" (North Hertfordshire), at "As Chair of ..." (Causeway Coast and Glens), at "18 members having
  voted" and "Interests were declared" (Renfrewshire, Manchester) and at a bracket of prose; it runs on past "in the
  chair;" (Rotherham), "the Chairman," in lower case and "(G) Hook" (Teignbridge), where it stopped before.
- **A layout not read:** a list that gives each side only after its names and a dash ("Councillors Hugh Evans and
  Mark Young – IN FAVOUR Councillor Richard Mainon – AGAINST", Denbighshire) is left out and counted; read as
  headings, it put Councillor Mainon on the side before his own.

Read again on a development machine, every live vote's excerpt (10,993) with the code before and after: 8,434 read
the same, 1,127 are tables (checked by their own totals), 135 have their sides changed and 51 only their matches, all
of them checked as corrections (names recovered or cleaned, the Nuneaton abstainers who were shown voting against,
Mansfield's and Teignbridge's missing names); 146 more read where the excerpt alone read nothing before, nearly all
as shown, and the rest corrected (North Devon's nine councillors shown against a motion they voted for, Woking's five
votes against, missing from a vote shown as 21 to 0); and 29 are now left out (elections, the Denbighshire
layout, Redbridge's garbled list, and votes whose minutes contradict their own counts). The shown result changes
for 240, nearly all from none to "carried" or "lost" that the minutes say and the counts agree with, and 40 to none
where the old result was another question's. Read again in full from 62 councils' stored and newly fetched minutes
(447 votes before): 365 the same, 49 with their sides changed, 18 with their matches, 71 with their results; 4 new
and 15 gone (elections, Guildford's table, Redbridge); 139 votes left out where 130 were.

Of the 73 votes hidden or left hidden on 8 December, 36 now read correctly and are shown again by
`deploy/unhide-2026-12-09.sh` (each checked against the minutes); the rest stay hidden: the elections, which are now
left out; Guildford and Redbridge, left out; and the votes whose minutes couldn't be fetched here (Canterbury, East
Hertfordshire, East Lindsey, Newark, Edinburgh, Teignbridge's 13633). The implementer's choices: leaving elections
and the dash layout out rather than reading them; the wording of the reasons; and the correction of 9 December
2026 in `config/corrections.toml`.

## 76. The votes the third round left out, and surnames that are titles (the research plan of 8 December 2026, K9)

Asked for by the owner on 9 December 2026, after the server's comparison of the third round (decision 75) gave 62
votes as gone. Each was read again from its minutes (docs/research/unhide-check-2026-12.md, last section): 17 had
been left out by a fault of the parser or of a check, 11 are still read under the next number in their item, 33 are
rightly left out (23 of them elections), and 1 could not be fetched. The fixes, each with a test from the minutes'
own words (`tests/test_votes_k9.py`), none of which puts a named councillor on a side the minutes don't give them:

- **"for:" in a motion's text.** "be used instead for: 2.1 Domestic Abuse Reserve" is not the heading of a side, so
  Stratford-on-Avon's eight amendment votes are read again. "for:" after an ordinary word is taken as part of the
  sentence; after a word about voting ("voted", "Members"), after a count ("three for :– Councillors ...", Hackney)
  or after punctuation, it is still a heading. Text that was wrongly read as a vote and counted as left out
  ("Declarations of Interest were received for: Alderman Duddy") is no longer counted.
- **A total that closes the vote before.** A count after "Total" that comes before a vote's first heading belongs
  to the vote before it. "Total For: 39" at the end of one vote is not the count of the next (North
  Hertfordshire). Counts after the vote's own headings are checked as before.
- **Tables with a column per side.**
  - An initial on a line of its own is part of the name below it ("D" above "Bagshaw": Broxtowe).
  - Where each name in a cell begins "Councillor", a name broken over two lines is one name ("Councillor Ramsey"
    above "Nagaty": Guildford). A role before a councillor ("The Mayor, Councillor Marsha Moseley") is dropped and the
    councillor kept. A role alone ("The Mayor") is its own member. A cell whose lines have their own commas or "and"
    is read as before.
  - A member listed twice in one column, once with their office ("Cllr Cullwick" and "Cllr Cullwick (Lord Mayor)":
    York), counted once, but only where the table's own totals count them once. Otherwise the vote is still left out.
- **Surnames that are titles.** "Alderman" and "Ald" are taken off a name only before another name ("Alderman J
  Smith"), so Pembrokeshire's Councillor Steve Alderman is "Steve Alderman", not "Steve". He was matched before only
  because the same mistake was made on both sides. "S Alderman" and "Councillor Alderman" are now matched too. A
  surname that is also a title written only before a name keeps its initials ("J Baillie" and "P Baillie":
  Southampton has two). The councillors whose surname is a title or role word in the lists of councillors
  (Alderman, Baillie, Lord, Mayor, Provost, Town, Hon and KC) were each tried. "Lord", "Mayor", "Provost", "Town" and
  "Hon" were already read and matched with a first name, an initial or "Councillor". A name that is only "Mayor" or
  "Provost" is still the meeting's mayor or provost, as it must be. "KC" is still taken as letters after a name
  (Rushmoor's Councillor Prabesh KC is matched by his full name only), since most "KC"s are King's Counsel.

Read again on a development machine:
- Every live vote's excerpt (10,993), before and after: only Pembrokeshire's 98 change, each from "Steve" to "Steve
  Alderman", the same member on the same side.
- In full, the 78 councils' stored minutes (310 votes before): 307 the same, 3 with the same name change, 22 new and
  none gone. The new ones are York 2, North Hertfordshire 1, Broxtowe 4, Guildford 7 and Stratford-on-Avon 8.
  138 votes are left out where 152 were.
- Column tables at the other councils were not read again here, so the server's comparison is their check.

York's 2 and 6 of Guildford's votes, hidden on 8 December, read correctly now. `deploy/unhide-2026-12-09b.sh` shows
them again once the comparison confirms each.

Left for another round (the first and the last done the next day, decision 77): Stratford-on-Avon's amendments
2.1, 2.2 and 2.6, whose text overlaps the vote before; column cells with an initial at the end of a line in a comma
list (Gravesham) or after the surname (Malvern Hills); and the stripping of title words in the councillor lists
(`reference/lists.py`) and in document attendance (`sources/docsite.py`), which still take "Alderman" and "Mayor"
off a surname. The implementer's choices: which words before "for:" make it a heading; trusting a table's totals to
count a member listed twice once; and the correction of 9 December 2026 in `config/corrections.toml`.

## 77. K9's follow-ups: Stratford-on-Avon's three amendments, Darlington's elections, and titles in the lists

Asked for by the owner on 10 December 2026, before K9 (decision 76) is deployed, so that one `councils parse` covers
both. Each fix has a test (`tests/test_votes_k9.py`, `tests/test_lists.py`, `tests/test_docsite.py`).

- **A count that heads the vote before's own list.** Stratford-on-Avon's amendments follow each other with no full
  stop between them, so the text checked for amendment 2.1's counts began in amendment 2.0's, and its "Abstentions
  1 vote (namely, Councillor Bromwich)" was taken for 2.1's count of 4. A count that comes before a vote's first
  heading and opens a "(namely, ...)" list of its own belongs to the vote before, as a closing "Total" already did
  (decision 76). Amendments 2.1 (10, 23, 4), 2.2 (10, 26, 1) and 2.6 (10, 23, 4) are read, each as the minutes
  print it, name by name. A count after the vote's own heading is checked as before. Where two votes in a row have
  short lists that are the same, the check can still start in the vote before; that was not found in any minutes
  here, and such a vote is left out, never shown wrong.
- **Elections set out as nominees and a dash.** Darlington's annual meeting sets out fourteen elections of chairs and
  vice chairs as "Councillor Anderson – Councillors Ali, Allen, ... (26) Councillor Tostevin – Councillors Bartch,
  ... (18) ... Councillor Anderson was duly elected". With no heading, decision 75's rule found none of them, and
  none was counted. Now, where minutes announce a named vote and speak of an election, each run of two or more
  nominees' lists, up to the sentence saying who was elected, is one election, left out and counted on the status
  page (14 there).
- **Titles in the councillor lists and document attendance.** `reference/lists.py` (matching a name to Open Council
  Data's lists, for parties and for document attendance) and `sources/docsite.py` (the plain list of those present)
  follow the vote parser's rule: "Alderman", "Alderwoman" and "Baillie" are titles before a name and the surname as
  its last word. Six councillors on the lists are affected: Steve Alderman (Pembrokeshire), Chloe Alderman (Central
  Bedfordshire), Neil Baillie (Aberdeenshire), Siobhan Baillie (Camden), and James and Peter Baillie (Southampton).
  Their full names matched before too, because both sides lost the surname, and still do. Only an initial or a
  surname alone ("S Alderman", "Councillor Baillie") is matched now where it was matched to no one. None of the six
  councils' attendance comes from documents, so the document reader stored nothing differently; parties filled
  from the lists can only gain a match. "Lord" follows the same rule (10 December 2026): every name in the lists
  of 2017 to 2026 that ends in it is a surname, twelve in all (Pendle's Dorothy Lord, Lewes's Jim and Sylvia Lord,
  Cambridge's Peter Lord and others), while before a name or a role it is a title ("Lord Provost", "the Lord
  Mayor"). No other name in the lists is read differently. "Mayor" and "Provost" are still taken off, because the
  lists write them after a name as its role ("Paul Michael Mayor", Antrim and Newtownabbey's mayor in 2017; "Cheryl
  Little - Deputy Mayor"); Fenland's Kay Mayor and the like still match by full name, as before. Pendle's attendance
  comes from its documents: a "D Lord" there was matched to no one and left out, and is matched to Dorothy Lord in
  meetings read from now on.

Read again on a development machine: the 78 councils' stored minutes, and two more sets of stored minutes (61 and 41
councils), before and after. The only changes are Stratford-on-Avon's three amendments (335 votes where 332 were)
and Darlington's 14 elections counted (149 left out where 138 were, Stratford's three fewer). Every live excerpt
(10,993) reads the same. Every name on the lists from 2017 to 2026 is matched to itself as before.

## 78. An update never takes a committee's meetings away on a wrong answer

The nightly update of 11 December 2026 left 4,729 fewer meetings in the record: 47 councils lost meetings, and 27 of
them (Sunderland, Hampshire, Hertfordshire, Croydon, Hackney, Portsmouth and others) were left with none. No council
reported an error. Guildford, whose committee list timed out and was read from the cache, kept its Executive and lost
its full council meetings, and with them every named vote (its six votes to show again, decision 76, can't be).
741 named votes went with them.

The update stores what a committee's listing gives. A listing that the site answered with something other than the
web service's XML (a firewall's challenge, a maintenance page, an error served as a success) was read with the
forgiving parser as a committee with no meetings, cached as if it were the listing, and written over what was
stored. Two guards now stand in the way:

- **Only the web service's XML is an answer** (`sources/modgov.answer`). Anything else is a failed request: it is not
  cached, and the cached listing is read in its place, as for a server that is down.
- **A listing that has lost most of a committee's stored meetings writes nothing** (`ingest._load_modgov`). Where a
  committee lists fewer than half the meetings stored of it, the council is reported with an error, nothing of it is
  written, and the next update asks again. A council that takes down one meeting still has it taken out.

What the sites sent, seen on the server: Guildford's full council listing was the service's own XML, saying
`<meetingscount> 0</meetingscount>`; Hackney's site, asked the same that afternoon, listed its council's 55
meetings. So the sites answered wrongly for a night, in their own form; the second guard is the one that holds.
It holds for councils on other systems too (CMIS, CoINS: `ingest._load_other`): Sunderland, on CMIS, lost all 159
of its meetings so on 10 December.

The meetings themselves are still in the cache, one file each, so they come back once the sites list them again:
the next update, or `councils update <council>` under the update lock.

## 79. The fifth round: names wrapped over lines, a table's own totals, columns with no heading, notes in square brackets and votes written as words (the research plan of 8 December 2026, K10)

Asked for by the owner on 12 December 2026, after 67 live votes were hidden on 11 December (`deploy/hide-2026-12-11.sh`,
33 found in the server's comparison of the fourth round, and `deploy/hide-2026-12-11b.sh`, 34 found outside it). Each
fix has a test from the minutes' own words (`tests/test_votes_k10.py`), and none puts a named councillor on a side the
minutes don't give them:

- **Names wrapped over lines of a cell.** A table's cells are read with the line breaks of the page's own wrapping,
  so one name can come as two lines. Decision 76 joined only an initial alone on its line. Now a line goes on into the
  next when it is initials, with or without a title ("B C" above "Carr", "AS" above "Khan", "Cllr D" above "Taylor"),
  ends in a particle ("M de" above "Whalley"), is a role alone ("Lord" above "Mayor (Cllr Orrell)"), ends in a hyphen,
  or leaves a bracket open. A cell that begins with "Cllr" or "Councillor" once, with no commas or "and", is one name
  ("Cllr Kallum" above "Taylor"). Surnames in capitals alone ("COX" above "DAY") stay two names. A double-barrelled
  surname broken where its hyphen was ("T Roberts" above "Thomson") is joined only where a member of the council has
  that surname (Broxtowe, King's Lynn and West Norfolk, York, Coventry).
- **A table's own totals.** A table with a column per side is checked against its own row of totals, whether it
  begins "Total" ("Total 30 0 1", or "Total" above the first count) or is numbers alone. A table whose names don't
  add up to it is left out and counted on the status page ("the table's names don't add up to its own totals"). The
  word "Total" is no longer read as a councillor (Ipswich). A table of marks whose totals disagree was left out
  before but not counted; it is counted now.
- **Headings over two columns, and columns with no heading.** `minutes.tables` sets a side's heading over each column
  it spans ("For" over two columns: Coventry), and follows any other cell that spans columns with empty cells, so that
  the rows line up with the heading. A column with no heading after a side's column is read as that side only where
  the table's own totals confirm it; otherwise the table is left out ("a side's names run on into a column of the
  table with no heading"). A table whose rows don't fit its heading (most rows longer than it, names past its last
  cell, or names only in rows shorter than it) is left out ("the table's rows don't line up with its heading"). That
  is how a table stored before this change, with a heading over two columns kept as one cell, is now read.
- **Notes in square brackets.** "... Jacob Williams and Michael Williams [22] [Councillors Di Clements and Sam Kurtz
  were not present ...]": a note in square brackets is no name, and a count in square brackets ends the list
  (Pembrokeshire).
- **A count printed after a list.** Up to now the check looked at the text up to a name's last letter, not including
  it, so no count printed after a list ("Anderson, Black and Tolland (3);") was ever checked against the names read.
  It is checked now, except where the list's own heading gives its count, as in "Abstain (4) Mr J Burden, ... Dr L
  Sullivan (33) RESOLVED that", where the "(33)" is the next paragraph's number (Kent).
- **Votes written as words.** "Name | For | Against | Abstain", with "Coates | | Against |" under it: the name is the
  nearest cell to the left that isn't a vote, the heading row ("Name", "Councillor") is no member, a TOTAL row is
  checked, and a word under another side's heading leaves the table out (King's Lynn and West Norfolk).
- A table left out keeps its number, so the votes after it in the same item keep theirs. A table left out is not
  read again from the item's text.

Read again on a development machine:
- **The hidden votes' minutes.** York's 14 meetings and Broxtowe's of 298:3084 were fetched again on 12 December,
  and the rest were read from the copies of 11 December. 38 of the 67 read as the minutes give them. Every count
  agrees with the table's row of totals, or, where there is none (Broxtowe 446:4931 and 298:3084), with the names in
  the minutes. 7 are left out, because their tables list a name fewer than their own totals, or the same name twice:
  York 12808:62018 (4), 11122:54701:3 and 12628:58216:2, and King's Lynn 3854:22782:1. Coventry's 21 and Ipswich's 1
  could not be checked: their sites refuse the development machine.
- **The other votes in the same minutes.** These read as before, with five exceptions:
  - York 11122:54701:0, 12628:58216:0 and 13092:58940:0 are now left out. Their tables list a name fewer than their
    printed totals, so the site shows each a vote short.
  - York 54701:2's Lord Mayor is now matched.
  - Broxtowe 298:3084:1, shown as 1, 1 and 1, is left out while the stored table has its heading over two columns
    as one cell. It reads as the minutes give it (22, 17, 1) once the meeting is read again.
- **The three sets of stored minutes (78, 61 and 41 councils).** Only one vote changes: York 12807:61366:2 (K Taylor
  joined; 26, 19, 1). One more is left out: Dundee's S12000042:2-20260302:minutes:1, whose minutes print "(8)" for
  the amendment while the reader put the three members declining to vote with them, 11. The site shows it so.

The new reading of headings over two columns reaches a council's stored tables only when its meetings are read again
from the cache, as the nightly update does (docs/OPERATIONS.md, "After a parser fix"). Until then, Coventry's
13534:46061:0 and Broxtowe's 298:3084:1 are left out. It was checked on the 62 pages of minutes fetched here. Among
them, only Broxtowe's 298:3084:1 reads differently, and it reads as the minutes give it.

`deploy/unhide-2026-12-12.sh` shows the 38 again once the comparison confirms each. Coventry's 21 and Ipswich's 1 stay
hidden until someone checks them against their minutes.

Left for another round: the line wraps themselves. `minutes.tables` could keep a cell's paragraphs and drop the
page's wrapping, but that changes every stored table. The implementer's choices: which lines go on into the next;
joining a double-barrelled surname only for a member who has it; trusting a column with no heading only where the
totals confirm it; passing over a count after a list whose heading gives one; and the correction of 12 December
2026 in `config/corrections.toml`.

## 80. The sixth round: a count after a full stop, two members of one surname, first names above surnames and "Total:" in every cell (the research plan of 8 December 2026, K11)

Asked for by the owner on 12 December 2026, after live votes were checked against their minutes. Each fix has a test
from the minutes' own words (`tests/test_votes_k11.py`), and none puts a named councillor on a side the minutes don't
give them:

- **A count after a list that ends in a full stop.** "..., Toms, Wallis. (23)": the count began at the full stop, so
  decision 79's check never saw it after a name. It is checked now. Darlington E06000005:3024:13812:0 (22 named against,
  (23) printed), Tunbridge Wells E07000116:5380:36499:0 (44 named, (45)) and Worcestershire E10000034:7515:30200:0 (38
  named, (37)) are left out, the minutes disagreeing with themselves. A count after a list whose heading gives one is
  still passed over (Kent).
- **Two members of one surname with nothing between them.** "Black (Matthew) Black (Phillip)" is two names
  (Lancaster E07000121:8481:53074:0: 21 abstentions, as printed, where 20 were read).
- **A first name above a surname in a table's cell.** "Patrick" above "O’Leary" is one name where each line of the
  cell is one word, in pairs, and each pair is a member's name, or a word that is no member's surname above one that
  is, among the members the vote may be matched to (as K10's double-barrelled surnames). "COX" above "DAY", or two
  members' surnames, stay two names.
- **"Total:" in every cell of a row of totals.** "Total: 23 | Total: 7 | Total: 0" is read, so K10's check of a
  table's totals applies to it.

Read again on a development machine:
- **The minutes fetched for K10 and K9** (both sets, pages and meeting records): Darlington, Tunbridge Wells and
  Worcestershire are left out; Vale of White Horse E07000180:2847:32873:0 reads 7 and 23 (24 against before),
  32873:1 23 and 7 (40 and 12 before, with first names and surnames apart) and 32874:0 25 and 5 (30 and 9 before),
  each as its table's totals. Those two read so only where Ben Mabbett, missing from the meeting's attendance, is in
  the year's around it; otherwise they are left out. Every other vote reads as before. Lancaster's site refuses the
  development machine; its excerpt reads 35, 0 and 21.
- **Every live excerpt** (10,976): only these four votes' checks change. Read again from the excerpts, only
  Lancaster's names change.
- **The three sets of stored minutes** (987 votes): none changes.

The implementer's choices: joining a first name to a surname only on the members' own names, and only where the
whole cell pairs up so.

## 81. A named vote read slightly wrongly is shown behind a health warning, not hidden

The owner's decision of 12 December 2026. Until now a named vote found wrong was hidden (`councils hide`, the right
of reply's hiding, decision 24) until the parser was fixed and the vote checked against its minutes, however small
the mistake, so a vote with one count off left a hole in the record for as long as that took.

- **Slightly wrong is shown, behind a warning.** A vote the parser has read slightly wrongly (a count one off the
  minutes' own total, one name split in two or two names run together) is cautioned: its page shows a warning in
  place of its names and counts, with a link to the minutes, and a button, "Show the vote", that shows them. Readers
  without scripts, and search engines, get the same warning, with the names and counts under a "Show the vote" they
  can open. The page's description begins "This vote may be misread from the minutes." Every list that links to it
  (its council's page, the votes near it on another vote's page, the home page's latest named votes) marks it "may
  be misread". The home page's live strip never picks a cautioned vote.
- **Wrong beyond saving is hidden, as before.** A vote with its sides swapped, its columns misread or most of its
  names missing is hidden with `councils hide`, with a note. Hiding is the shared package's (wts-core), and has not
  changed. A vote both cautioned and hidden is hidden.
- **One warning for every such vote.** "We may have read this vote wrongly from the council’s minutes. The names or
  counts below may not match the minutes exactly. Check the minutes before relying on it." No page says what is
  wrong with a particular vote.
- **The store.** The state database's own table `cautions` (src/councils/state.py, src/councils/cautions.py): the
  vote's id, when it was cautioned, and a note for the owner that is never shown. It is kept by the vote's id, apart
  from the record, so a caution outlives `councils parse` and the nightly update, and a vote that a parse takes away
  and a later one brings back is cautioned again. It is backed up with the rest of the database.
- **The commands.** `councils caution /votes/<id> [/votes/<id> ...] [--note "..."]` takes any number of votes at
  once, since each start of the container costs seconds on the server; `councils uncaution` takes the warning off;
  `councils cautions` lists them, with the notes and any vote the site has no page for now. A vote is given by its
  address, a full address or its id. One the site has no page for is cautioned all the same, with a warning.
- **The API.** A cautioned vote's `/api/votes/<id>` is served as before, with `"caution": true`; so is each cautioned
  vote in its council's `/api/councils/<code>` and among the votes a vote's page links to. The flag is given only
  when true, so nothing else changes.
- **At once, and nothing kept is made again.** The site keeps what it has made of each council (its page, its named
  votes and each vote's page) until that council's own files or the suppression list change (api/data.py). Cautions
  are not part of what is kept: like what is hidden, they are read from the database on each request and laid over
  what is kept, so a caution, and taking one off, show at once and make nothing again.
- **Briefings are unchanged.** The search, the sources of a briefing and the answers to questions still use a
  cautioned vote as they did before. A briefing that cites one does not say it is cautioned. The topic pages list no
  named votes of their own; their briefings' sources are briefings' sources.

The implementer's choices: the warning's heading ("This vote may be misread"), the words of the description, the
button that also hides the vote again ("Hide the vote"), leaving cautioned votes out of the live strip, keeping them
in the sitemaps, a second caution of a vote keeping its first date (a note given replaces the note), and a vote
written wrongly among several refusing the whole command.

## 82. The seventh round: marks half a column out from their headings, and counts in a table of their own (the research plan of 8 December 2026, K12)

Found on 13 December 2026, when the votes the nightly update read again after decision 79's tables were compared
with those before. Barnet's tables of members' marks set "Councillor" over three columns and "For", "Against", "Not
Voting" and "Absent" over two each, and each member's row as their number, first name and surname, then cells of one
column, two, two and two: every mark half a column to the left of its heading. Read by the first column of its cell,
each mark against was taken as for. E09000003:10237:33699:0 and :2 showed 59 and 60 for and none against, where the
minutes give 22 and 37, and 36 and 24; 33699:1 showed 38 and 22, where they give 2 and 36; E09000003:10837:36262:0
showed 51 for, where its table's own totals give 30 and 21. Each fix has a test on Barnet's layout with made-up
members (`tests/test_votes_k12.py`):

- **A mark across two headings is under the one at its place in the row.** A filled cell that lies across two or
  more of the heading's cells, from the first side's on, is put under the heading at its own place among the row's
  cells from there (the second cell after the name under the second heading), where that is one of those it lies
  across. Where it isn't, which side it is can't be told, and the table is left out (`minutes.tables`, `_under`). A
  table with no heading of its own, after one that has, is set out under that heading.
- **Counts in a table of their own are the table's totals.** Barnet gives each vote's counts as a table of a side's
  word and its number to a row ("For | 22", "Against | 37", "Abstain | 0", "Absent | 3", "Total | 62"). One straight
  after a table of members' votes that has no row of totals of its own becomes that row, and decision 79's check of a
  table's totals applies to it. Barnet sets the counts before a vote's table as often as after it, so a table that
  gives its own totals takes none from after it, and counts that are the next vote's can only leave a vote out, never
  pass a wrong one. A count for a side the table has no column for is not checked ("Abstain | 22" under "Not
  Voting"); the others are. On its own, the check refuses each of the three misread votes of 2 March 2021.

Read again on a development machine:
- **Every Barnet meeting with a named vote on the live site** (15 meetings, from the council's web service): the four
  votes above read as the minutes give them; 10236:33364:0 (23 and 35 read, 24 and 34 printed), 9953:29598:0 (36 and
  24 read, 35 and 25 printed) and 9955:30300:2 (24 and 36 read, 23 and 36 printed) are left out, their marks
  disagreeing with their counts; every other vote reads as before.
- **The minutes fetched for K9** (54 councils' meeting records): only Barnet's votes change.

Two of Brighton and Hove's votes changed in the same comparison (E06000043:10157:76350:0, 9562:75779:0), names added
to sides read before; Brighton's site doesn't answer the development machine, so they are checked in the next
comparison.

The implementer's choices: settling a mark across two headings by its place in the row, not by which heading it lies
more under; leaving the whole table out where that fails; and taking a table of counts only from straight after.

**Its second part, 13 December 2026.** The nightly update run with the fixes above took 16 of Ashfield's votes away,
one of Brighton and Hove's and one of the Cambridgeshire and Peterborough Combined Authority's (Barnet's came out as
above). Each was a table set out wrongly by the new step, now fixed, with tests on each layout:

- **A heading row holds nothing but headings.** Ashfield gives two members to a row, each vote as a word ("John Baird
  | For | David Martin | For"), so its first member's row was taken for the heading, and the title "Councillor:" over
  two columns above it could not be set out under it: every table was left out. A row with a side's heading in two
  cells is the heading row only where its other cells are empty, headings for members who didn't vote, or the label
  of the names' column.
- **Only the rows under the heading are set out by it.** "RECOMMENDATION F" over the "For | Against | Abstain" of one
  vote and "RECOMMENDATION H" over the next (Cambridgeshire and Peterborough) is a title, not a member's row. A table
  with no heading of its own is set out under the last one only where every row can be, and otherwise read as before.
- **"Not present" across the sides' columns is no vote.** Brighton and Hove writes "Not present" over a member's For,
  Against and Abstain cells. Read by its first column it was a vote for: E06000043:9562:75779:0 showed 20 for, where
  the minutes give 14 (and 32 and 2, as now read), and 10157:76350:0, read again after decision 79's tables, showed
  Councillors Brennan and Grimshaw voting for, where the minutes have them not present. It now reads 36 for and 14
  against, as its marks give, where the total printed under it says 38 for; that total is in a row the parser doesn't
  take for one, so the vote is shown, behind the health warning (decision 81).

Read again on a development machine with this part: the minutes of every vote the update took away (from the
server's cache, which Ashfield's site, refusing the development machine, could not give) read as before but for
Brighton's two; the minutes fetched for K9 and every Barnet meeting with a vote read as with the first part.

## 83. A CMIS site's home page is no answer for a committee's or a meeting's page

Sunderland's `councils load` of 14 December 2026, after its site came back, found its Cabinet and its Council and no
meetings, and reported no error. A committee's meetings are listed ten to a page, and each further page is reached by
posting the page before it back (docs/DATA.md, "CMIS"). Sunderland's site answers such a post with its home page,
served as a success, when the page posted back was fetched in another session, and sometimes within one. The home
page was cached as the page asked for. The next attempt read it from the cache again ("asked for page 10, got 1"),
which is how the update of 10 December lost Sunderland's Council and decision 78's retry didn't bring it back. A
first page cached so, with no meetings on it, was even taken for a committee that stopped meeting and checked again
only monthly.

- **Each page must be the page asked for** (`cmis.Client.page`, ``expect``). A committee's page holds its module's
  controls (`ViewCommitteeDetails_`), a meeting's its own (`ViewMeetingPublic_`) and a councillor's theirs
  (`ViewCMIS_Person`), as every CMIS site seen does (Essex, Luton, Norwich, Nottinghamshire, Sunderland, Warwick).
  Anything else is a failed request: it is not cached, and a cached copy without it is fetched again, so the pages
  cached wrongly before are mended by the next update. A page fetched outright is asked for again up to three times.
- **A page turned from a stale one starts again from a fresh one.** Where a committee's walk fails (a page not in
  the cache, reached only from cached pages of an earlier session), its first page is fetched again and the walk
  repeated from it (`cmis.list_meetings`); `cmis.fetch`'s second attempt does the same. A meeting's further pages of
  attendance or declarations do likewise from the meeting's page fetched again (`cmis.fetch_meeting`).

Read again on a development machine with the cache of the failed load: both committees' walks failed, were started
again and listed 88 Cabinet and 71 Council meetings, every one since May 2018.

## 84. A named vote keeps its id

A named vote's address is its agenda item's id and a number (`/votes/E06000043:9562:75779:1`), and the number was the
vote's place among those the parser read on the item. A parser that learned to read one more table on an item gave
the votes after it new numbers: in the comparison of 13 December 2026, Brighton and Hove's 9565:77133 and 8152:70297
had theirs moved along by one. A reader's saved link, a briefing's citation, and a caution, a hiding or a statement
filed under the address then showed another vote. Before the site is announced, the number is fixed
(`src/councils/vote_ids.py`):

- **Each vote is matched to the item's earlier ones.** The votes read now are paired, in order, with those the item
  had before, by who voted and how; two readings are one vote only where they share at least half their voters. Of
  the ways to pair the two lists in order, the closest overall is taken, so an amendment and the motion with the same
  members keep their order, and a vote read again with its sides corrected (Barnet, decision 82) keeps its address.
- **A vote matched keeps its number; a new one takes the next number never used on the item.** The table
  `vote_ids` (one file per council beside its votes) keeps every vote each item has had, the ones no longer read
  too: a vote a later guard leaves out and a still later parser reads again takes its number back, and no number is
  ever given to two different votes.
- **Nothing changes now.** The first time a council is read with this, its stored votes are its earlier ones.

The implementer's choices: pairing in order rather than by likeness alone; "half the voters" as the least two
readings must share; numbering a new vote after every number used rather than by its place, so the votes on one
item are listed in the order they were first read, which is the minutes' order except where a parser later read one
ahead of others.

## 85. "Apologies" or "absent" written in a side's column is no vote

Found on 14 December 2026, checking the 31 votes of Breckland's that the update of 13 December read for the first time
against the minutes, from the server's cache (Breckland's site refuses the development machine). 29 of them read as
their tables' own totals give, and one is left out as before. The other two, E07000143:4458:30098:0 and 30100:0 (the
same table, at two items), showed 40 for and one against: Breckland writes "APOLOGIES" in the For column of members who
sent apologies, and a member's row with one filled cell was read as a mark in that column. Its marks give 37 for. The
table has no totals for the check of decision 79 to catch it. The same was so at Torfaen (W06000020:5485:14774:0, from
the minutes fetched for K9), where three members "absent" in the For column made 29 for, and its minutes say "26
members voted for, and 15 voted against".

A cell in a side's column that says the member cast no vote ("Apologies", "Absent", "Not present", "Did not vote":
`votes.is_no_vote`, as decision 82 has it for such a cell across several columns) is no mark, so the member is not
read as voting (`votes.parse_tables`; a test on the layout with made-up members, `tests/test_votes_k12.py`).

Read again on a development machine: of the minutes fetched for K9, every Barnet meeting with a vote, the server's
cache of the votes taken away on 13 December and Breckland's 15 items, only these three votes change.

## 86. Roll calls a member to a line, columns given one after the other, and Scottish divisions with counts

Found on 15 December 2026, looking at why three councils had votes found and every one held back, and no named vote
shown: Chichester (203 held back), Rossendale (106) and Dumfries and Galloway (29). Each records named votes in a
form the reader didn't know, and reads them now only where the minutes' own totals agree with the names, as decision
79 requires:

- **Roll calls, a member to a line** (Chichester: "Cllr Bangert – For", "The Chair (Cllr Apel): For", sometimes
  wrapped over two lines). Five such lines or more are a roll call. Its totals must be printed straight after it
  ("For = 22", "27 Members voted in favour, 1 Member abstained", "carried by 30 votes to 4"), and each must equal the
  names listed with that vote; otherwise the vote is left out, and so is a roll call with no totals after it.
- **A table whose columns come out one after the other** (Rossendale: "Name", a column of members, "Vote", a column of
  their votes). Each name is paired with the vote in the same place. On each page both columns must be the same
  length, and at least three rows long except on the last page; the table's totals ("For: 17") must match the paired
  votes. If anything doesn't pair up or add up, the vote is left out. Rossendale's minutes of 2018 to 2020, where each
  name and its vote alternate line by line in an order the PDF doesn't keep, stay left out.
- **Scottish divisions printed with counts** (Dumfries and Galloway: "Motion – 22 votes being:- ...", "Amendment :-
  13 being ..."). These are the two sides of a division, and each count must match the names under it. Where only
  one option's names can be read, the vote is left out. Each new division starts its own vote, so a counter-amendment
  is never joined to the vote before it.

Trial loads from 2018 on a development machine: Chichester 33 named votes (7 left out: totals that disagree with
their own names, two false hits on prose, an election), Rossendale 19 (29 left out), Dumfries and Galloway 63 (27
left out: divisions between two amendments, a lone option, counts that disagree). Read again over every council
loaded in trials that day (32 councils, among them Renfrewshire, Edinburgh, Darlington and Orkney), only these three
councils' votes change, and none is lost. Tests with made-up names: `tests/test_votes_layouts.py`.

Not changed: Glasgow records counts only ("27 voted for the amendment and 47 for the motion"); Newry, Mourne and
Down's recorded-vote sheets come out of the PDF with their columns split and blank cells, so names can't be paired
with votes safely. Torridge, Hertfordshire and Salford refuse the development machine, so theirs were not studied:
they are read again by the server's next parse.

## 87. A council's documents read at the address it reads its Modern.gov site from

Decided 17 December 2026 by the owner, choosing between reading Bridgend's documents from bridgend.moderngov.co.uk
and writing to the council. Bridgend's Modern.gov site is read at bridgend.moderngov.co.uk, which answers with a valid
certificate (since 16 December 2026, #95). Its web service links documents on moderngov.bridgend.gov.uk, which put up an
Azure bot check to a development machine, and its meetings stored before the move link them on
democratic.bridgend.gov.uk, which now answers with a CDN's certificate. The same documents are served at
bridgend.moderngov.co.uk, so they are asked for there, as the council's own site.

This is the same site at another of its addresses, not a way round a refusal: the request is the same one, naming
the crawler, to an address the council publishes its Modern.gov site at. Such addresses are listed by hand, per
council, in `SAME_SITE` in `src/councils/sources/modgov.py`; a site that refuses at every address is still asked for
permission (decision 2).

## 88. A topic briefing that is held back is written once more

Decided 23 December 2026 by the owner. Decision 64's rule held back three topics on 13 December 2026 and two on 20
December, accommodation for asylum seekers both times, and each run sent the alert email. The rule stays exactly as
strict. A model asked the same thing again writes a different briefing, so a topic that is held back now gets a second
attempt before it is left for a week.

- **Once more, in the same run, judged by the same rule.** When `topics.held_back` stops a new version, the topic is
  written again from the same question, search and instructions, and the second version passes through every check and
  the same rule. If it passes it is published as any other, and the topic has not failed; the run's log says it was
  the second attempt and what held the first back. If it is held back too, the outcome is decision 64's: the previous
  briefing stays, the topic counts as failed, the run exits 1 and the alert email is sent, with both reasons in the
  log. There is never a third attempt in a run.
- **Only a version held back.** A briefing that fails and a search that finds no records are not tried again, as
  before. Where the second attempt itself fails or finds no records, the topic counts as failed, because its first
  version was held back; a failed second attempt also counts towards the two failures that stop a run.
- **Within the same limits.** The site's daily and monthly caps and the run's own limit (`[topics] max_run_usd`) are
  asked before the second attempt as before a first; where one is reached the topic is not written again, and the log
  says why. Both attempts are recorded in the spending record and counted in the run's spending.
- **A fresh answer.** The answer cache belongs to the briefing desk, which answers readers' questions; a topic's
  briefing is written by the pipeline directly, so the model is asked again. Only the provider's cache of the
  instructions may serve both, which changes the price and not the answer.
- **Cost.** About 7 cents for each topic written again: at the two or three a week seen in December, 14 to 21 cents on
  top of the usual 70. If all ten were, a run would cost about $1.40, within its limit of $2.

The methodology page's sentence says the briefing is written once more. Tests: `tests/test_topics.py`.

## 89. A busy site is not restarted

Decided 23 December 2026 by the owner. On 22 December the watchdog restarted Where MPs Stand, which had stopped
answering its health check while requests were still in progress (its decision 98). This site's check had the same
weakness: it shared the server's 40 threads with every page, so enough slow pages at once would fail it, and the
watchdog would restart a site that was only busy. No such restart has been seen here.

- **At once.** At most 24 requests are worked on at a time and the rest wait their turn (`src/councils/api/crowd.py`),
  which leaves threads for the briefings being written, which have their own limit. One that has waited 30 seconds is
  told the site is busy (503, with `Retry-After`).
- **The health check** needs no thread, so a busy site is a healthy one. It fails when every place is taken and none
  has come free for 60 seconds, and the watchdog then restarts the site as before. The log then says what each thread
  was doing, by function and line, with no address, question or name.

Tests: `tests/test_crowd.py`.

## 90. A topic's briefing is told what must be cited, and what held it back

31 December 2026. Accommodation for asylum seekers was held back by decision 64's rule on 13, 20 and 27 December, and
climate and net zero on 13 and 27 December; on the 27th decision 88's second attempts failed too. Each vote count held
back on the 27th was right (43 for and 2 abstentions at Wakefield; 37 for, 4 abstentions and 16 against at North
Northamptonshire) and is cited in the published version. The model had put it in "In brief" as the example of a
decision ("as when the recorded vote was 37 for ...") and left the citation off, which it does some weeks and not
others. The second attempt asked the same thing in the same words, so it could make the same slip.

- **The rule is unchanged.** Text with no source that names a person or gives a vote tally still keeps a version from
  being published, and a second version is judged by it as the first is.
- **Every topic briefing is told the rule** after its question: cite the search result for those very words, in "In
  brief" as elsewhere, or leave the point out (`rag/prompts.topic_note`).
- **The second attempt is given the passages that held the first back**, all of them and not only the one logged
  (at most eight, 300 characters each), to cite where they are made or leave out. They are the model's own words,
  written from the same minutes.
- **Readers' briefings are asked nothing new**, so `INSTRUCTIONS_VERSION` stays as it is.

Not tried with the live model before release: the next Sunday runs show whether it is enough. Tests:
`tests/test_topics.py`.

## 91. Briefings are written by Claude Sonnet 5.6

The owner asked on 1 January 2027 for the sites to use the newest models where they fit. Briefings are written by
Claude Sonnet 5.6, which succeeds Sonnet 5.5 at the same published prices ($2 a million tokens read, $10 written);
questions are still read by Claude Haiku 5.5, the newest Haiku. Efforts, instructions and the number of sources are
as they were, and nothing in how the site calls the model had to change: it already sets its efforts, never turns
thinking off and sends no earlier thinking back.

- **Sonnet 5.5 keeps its prices in the settings.** When Sonnet 5.6 declines a question, the provider's fallback has
  Sonnet 5.5 write the briefing, and it must be costed.
- **Cached reading costs $0.10 a million tokens on both, not the $0.20 entered here**, so the spending record has been
  slightly too high, never too low. Put right from now on; past days stay as they were recorded.
- **Briefings already written stay as they are**; the record of each keeps the model that wrote it.
- **No test run came before this**, which is the usual order (docs/EVALUATION.md, "Trying another model"): the owner
  asked for the move itself. The test set is to be run on both models afterwards. Going back is one line,
  `[answer] model`.

Tests: the recordings of November 2026 stay as they were made (`tests/test_parity.py`, `models_then`); every other test
expects the new model.

## 92. Briefings go back to Claude Sonnet 5.5

The owner asked for this on 2 January 2027, the day after the move to Sonnet 5.6 (decision 91). Where MPs Stand ran its
test set with each model that day, on the same code (its `docs/EVALUATION.md`, "Sonnet 5.6 against Sonnet 5.5"): with
5.6 a reader waited 12.4 seconds for the first words, at the median, against 4.4 with 5.5; it left 99 sentences without
a citation against 67, and cost a sixth more. Citations and quotations were as good on both.

- **This site's own test set was not run with 5.6.** It calls the model in the same way, at the same low effort for
  writing, so the same wait is expected here; the three sites stay on one model.
- **One line in `config/settings.toml`** (`[answer] model`). The price of cached reading put right with decision 91
  stays, and 5.6 keeps its price table so that a test run with it is costed.
- **Briefings written by 5.6 meanwhile stay as they are**, and the record of each keeps the model that wrote it.
- **A later model is tried on the test set before it writes for readers** (docs/EVALUATION.md, "Trying another model").
