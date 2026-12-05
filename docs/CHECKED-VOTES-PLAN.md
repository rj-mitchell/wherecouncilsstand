# A set of hand-checked named votes: the plan

A plan, not yet built. Decision 15 (6 November 2026) said a test set of checked votes would be built before the
beta; the site went to beta on 5 December 2026 without it (decision 56), and on 5 December 2026 the owner asked for
it to be planned (decision 58). This page says what the set is for, how its votes are chosen and checked, how the
results are recorded and used, what it costs, and what the owner needs to decide before it is built.

## Purpose

The site says, on its methodology page and elsewhere, that about 1 named vote in 100 has a councillor on the wrong
side. That figure comes from three samples of 100 votes checked by hand in November 2026 ([`PILOT.md`](PILOT.md), "A
check of 100 votes, then 100 more"), each drawn after the fixes the one before it found. Those checks were made
once, written up and set aside. Nothing holds the reading to them: a change to the parser today could make the
figure worse and no test would fail.

The set does three things:

1. **Measures.** A fixed set of named votes, each recorded as the minutes have it, member by member, by someone who
   read the minutes. The parser's output is compared with it, field by field, so the site's stated error rate is a
   measurement with a date, not an estimate from the last fix.
2. **Guards.** The comparison runs in the test suite on every change, from stored copies of the minutes, so a change
   to the reading that puts one member on the wrong side of one checked vote fails, as a change to how questions are
   read is scored against the briefing test set ([`EVALUATION.md`](EVALUATION.md)).
3. **Covers what the samples missed.** The November samples were random across loaded councils, so most votes were
   from Modern.gov sites and many layouts appeared once. The set is drawn so that every system and every layout the
   parser reads is in it more than once.

## How many votes, and how they are chosen

**400 votes**, from at least 120 councils and authorities. 400 is enough to show a wrong-side rate under 1 in 100
with reasonable confidence if none or one is found (with 0 in 400, the 95% upper bound is about 0.75%), and enough
for each system to have its own rate. It is about four times the work of one November sample (see "Effort").

They are drawn at random, with a fixed seed recorded with the set, from the live record's named votes, in strata so
that the small groups are not lost among Modern.gov's votes:

| Stratum | Votes | Why |
|---|---|---|
| Modern.gov councils | 160 | 334 of the 382 bodies in the registry; most of the record |
| CMIS councils | 70 | 33 councils, with their own document layouts and tables |
| CoINS councils | 40, or every vote if fewer | 4 councils, read by a different reader |
| Councils' own websites (decision 41) | 40, or every vote if fewer | No member lists in the minutes; names matched more loosely |
| Strategic authorities and Wales's corporate joint committees | 30 | Members from several councils; parties from their own councils |
| Read from scanned minutes (decision 40) | 30, or every vote if fewer | Words read from images; read strictly |
| Tables (one row per member, or one column per side) | 30, from any system | One vote in seven; the excerpt often shows only a summary |

A vote can fall in two strata (a CMIS table); it is drawn for one and counted in both. Within each stratum:

- **At most two votes from any one council**, so a council with many votes does not dominate.
- **Close and unanimous votes both.** About half the votes in each stratum are drawn from votes whose winning side had
  no more than five in eight of the votes cast, and half from the rest. A close vote is where a member on the wrong
  side changes what a reader concludes; a unanimous vote tests the cases where a side is "None".
- **Every kind of vote question**: motions, amendments, recommendations and budget votes, and Scottish councils'
  choices between a motion and an amendment, in proportion to the record, with at least five of each.
- **Partial votes too** (only one side could be read): the set records what the minutes say of the other sides, so
  the check also measures whether "partial" is right.
- **Votes the parser left out.** A further 40 passages that look like named votes but which the parser read as none
  (the rules that leave a vote out: counts that disagree, no "for" side, a member on two sides), drawn the same way,
  so that the set measures what is missed as well as what is misread.

The sample is drawn by a new option of the existing `councils pilot-check` command (for example
`councils pilot-check --set --seed <n>`), which writes the list of vote ids and the strata, so that the draw can be
repeated exactly.

## Who checks, and how

**Who.** The maintainer, or a volunteer the owner chooses, working from a checking sheet the tool writes. Each vote
is checked once in full; one vote in ten, chosen at random, is checked again by a second person without seeing the
first answer, to measure the checkers' own error rate. Where they disagree, the minutes decide and the disagreement is
noted. No AI is used to check the votes: the point of the set is that a person read the minutes.

**Against what.** The council's own published record, as the vote's page links to it: the minutes page on the
council's site, or the PDF of the minutes. A copy of the document as read (the cached response, already kept by the
readers) is stored with the set, with its address and the date it was fetched, so the check can be repeated after a
council changes or removes the page. The checker reads the record, not the site's excerpt: the excerpt is where the
parser might have gone wrong.

**What is recorded for each vote**, as the minutes give it:

| Field | What the checker writes |
|---|---|
| The vote | Its item, and which vote on the item it is, where there is more than one |
| Whether it is a named vote at all | A vote by name, or something else (an election of a person, a list of sponsors, a block vote) |
| The question | Motion, amendment, recommendation, budget, or a motion against an amendment |
| Each member named, and their side | Every name, as written, with its side: for, against, abstained, or named as not voting |
| Each member's identity | Which councillor the name is, where the minutes make it clear |
| The counts the minutes print | For each side, where printed |
| The result | Carried, lost, or not given |
| Whether every side is named | For the site's "Only one side could be read" |

The checker writes nothing from the site's own page into the sheet; the comparison with the parser's output is made
afterwards, by the tool.

## How results are recorded and measured

The set is kept in the repository as data (`tests/fixtures/checked_votes/`): one file a vote with the fields above,
the checker, the date checked and the stored copy of the minutes. Nothing in it is personal beyond councillors' names
and votes, which the minutes publish.

A tool (`councils checked-votes`) parses each stored copy as the site would and compares, field by field. It reports:

- **The wrong-side rate**: votes with at least one member on the wrong side, out of all checked votes, and members on
  the wrong side out of all members named. This is the figure the site states.
- **Per field**: members missed, names read that are not members, names matched to the wrong councillor, counts
  wrong, results wrong or missing, "partial" wrong, things that are not votes read as votes, and votes missed.
- **Per system and stratum**: each of the above for Modern.gov, CMIS, CoINS, councils' own websites, authorities,
  scanned minutes and tables, with the number checked beside each rate, so a small group is not over-read.
- **For close votes separately**: whether a member on the wrong side would have changed the result shown.

Each run's date and figures are written up in `docs/PILOT.md`, in a new section, "The checked set".

## How it feeds back

- **Into the parser.** Every wrong-side error and every misread layout becomes a test built from the real wording,
  as in November, and the fix is made against the whole set: a fix that mends one vote and breaks another fails.
- **Into the test suite.** A test runs the comparison on every change (fast: the stored copies are parsed, nothing is
  fetched). It fails on any vote with a member on the wrong side that was right before, and on a rise in any field's
  error count. A deliberate change to an answer in the set is made in the set's file, with the reason, as golden
  outputs are changed today.
- **Into what the site says.** The methodology page's "about 1 vote in 100" is replaced by the set's measured
  figure, with its date and the number of votes checked ("In a set of 400 named votes checked by hand against the
  minutes in [month], [n] had a councillor on the wrong side"), and the per-system rates where they differ. The same
  sentence goes on the Use it page's facts and in the README. Decision 15's figure is updated, and `PILOT.md`'s open
  item is closed.
- **Into corrections.** A wrong vote found by the check that is on the live site is put right through the
  corrections route, and appears in the corrections log like any other.
- **Kept fresh.** Fifty new votes are added each quarter, from councils and layouts new since the last draw, so the
  set follows the record as it grows.

## Effort

These are the implementer's estimates, not measured: a vote of the usual kind takes about three minutes to check against its minutes, and a table about ten.

| Work | Time |
|---|---|
| The draw, the stored copies and the checking sheet (`pilot-check --set`) | 1 to 2 days |
| Checking 440 passages (400 votes and 40 left out), about one in seven a table | 30 to 35 hours |
| Checking one in ten a second time | 3 to 4 hours |
| The comparison tool, the test, and the page's new figure | 2 to 3 days |
| Fixing what the check finds | Unknown; November's checks found 2 to 9 wrong-side votes in 100, each fixed in an hour or two |
| Fifty new votes a quarter | 3 to 4 hours a quarter |

In all, about two weeks of work for one person, of which the checking itself is about a week.

## What the owner needs to decide

1. **The size.** 400 votes (this plan), or a smaller first set of 200 that shows a rate under about 1.5 in 100 and
   can grow. Smaller is quicker; it can't separate the systems as well.
2. **Who checks.** The maintainer, a volunteer, or paid help; and whether a second person checks one vote in ten.
3. **What the site says meanwhile.** Whether the methodology page and the README should say now that a checked set
   is being built, and when.
4. **The bar.** What wrong-side rate the site accepts, and what happens if the set finds more than 1 in 100 (for
   example, holding back votes from a system until it is fixed, as scanned minutes are read strictly today).
5. **Storing the minutes.** Whether stored copies of 440 councils' documents may be kept in the public repository
   (they are the councils' copyright; a short extract is shown on the site today, decision 10), or kept on the server
   and out of the repository, with only the checked answers public.
