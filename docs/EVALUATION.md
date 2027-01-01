# Evaluation: the briefing test set

The briefing test set and how to score a change against it. The set (`eval/questions.toml`) is a fixed list of
realistic questions, each with the reading a careful researcher would give it and, for some, what the evidence must
contain. Every change to how questions are read or how the minutes are searched can be scored against it, so a
change that helps one kind of question but breaks another is caught. Where MPs Stand and Where Countries Stand keep
sets like it, and `councils evaluate` is adapted from Where Countries Stand's.

It is a starter set of 42 questions (31, nine from [the audit of December 2026](#the-audit-run-of-december-2026), and a pair that ask the opposite of each other, from the research plan of 8 December 2026, CNL-03). Add to it whenever a real question is read badly or finds the wrong evidence:
the question as asked, and what it should have produced.

## Scoring

Nothing is written: no briefing, and no cost unless `--with-model` is given.

1. Reading the question. Each filter chosen is compared with `expect` in `eval/questions.toml`: the councils
   named, nations, kinds of council (county, district, unitary, metropolitan, London borough), kinds of meeting (full
   council, cabinet, policy committee), the party in overall control, councillors' parties, England's regions, the
   dates (by year), and whether the question is about how councillors voted. A filter not listed is expected to be
   empty, except a nation or kind of council that only restates the councils or regions expected ("england" beside
   councils in the North East), which narrows nothing. "default" dates
   mean the site's default range, the last four years. `<field>_any` lists readings that are equally acceptable.
2. The evidence. For questions marked `no_records` (for example, a year before the record starts in May 2018),
   nothing should be found, so the briefing says "No records found." For questions with `include`, the sources found
   must include at least one from each council listed (by GSS code).
3. Opposite questions. Two questions marked `opposite` of each other ask the same thing from opposite sides ("Why
   did Kent County Council decide to stop taking unaccompanied asylum-seeking children?" and "... to take more ...").
   They must be read the same way: a filter chosen for one and not the other (a party, a date, a kind of meeting) is
   reported against both, since the wording of a loaded question must not change which records are searched.

The questions cover topics with no filters, dates, each of the four nations, parties (who runs the council, and what
councillors of a party did), named councils and kinds of meeting, kinds of council, and a question about planning,
which the record doesn't hold.

## Running it

```bash
uv run councils evaluate                    # the built-in rules read each question (free)
uv run councils evaluate --with-model       # the model reads each question (a fraction of a penny each)
uv run councils evaluate --only kent-asylum --only tory-councils
```

It prints a line per question (`ok` or `--`, the number of sources, and what was wrong), then the totals by
category, and saves the full results under the data folder, in `data/eval/runs/` (`/data/eval/runs/` on the
server; not committed). On the server, the evidence is scored against the full record:

```bash
cd /opt/wherecouncilsstand/deploy
docker compose run --rm -T app councils evaluate
```

The evidence checks mean something only on the full record. On a development machine, `scripts/fixture_site.py` makes a
small made-up record (three councils and a strategic authority) that the questions can be read against, but the
councils in `include` are mostly not in it.

`--with-model` makes one call per question to the model that reads questions (the `query_parse_model` in
`config/settings.toml`), about 40 small calls. It is never run in CI.

## With each briefing written: `councils eval`

`councils evaluate` writes no briefing, so it cannot say whether a change made briefings better or worse. The
shared package's harness (`wts_core.eval`, with this site's questions and scoring: `CouncilsEval` in
`src/councils/evaluate.py`) asks every question of the real pipeline, has the model write each briefing, and
reports for each question and overall: what the checks found (citations that do not hold, sentences with no
citation, quotations not found word for word, loaded words), the spread of sources across the groups, the time to
the first word and to the end, and the cost. The two scores above (how the question was read, and the evidence) are
given beside them. A question is asked of the pipeline itself: never from the answer cache, never counted against
a reader's limits and never saved as a briefing.

```bash
uv run councils eval run                          # every question; saved under the data folder, data/eval/runs/
uv run councils eval run --only bins-weekly --only kent-asylum
uv run councils eval run --record-fixtures eval/fixtures     # also keep each briefing, for replay
uv run councils eval compare data/eval/runs/A.json data/eval/runs/B.json
uv run councils eval replay eval/fixtures         # the checks again over kept briefings: free, no model
```

Runs are saved under the data folder because on the server nothing else can be written to: saved beside the
code, a run would spend its money and then fail to save.

A run costs money. It makes two calls to the model for each question (one to read it, one to write the
briefing): 31 questions is roughly the cost of 31 briefings, about $2 on the full record
([the first baseline](#the-first-baseline-on-the-real-archive-19-november-2026)). No run starts without a limit:
`[eval] max_cost_usd` in `config/settings.toml` (3 US dollars), or `--max-cost`. Once the spending reaches the limit
it stops cleanly: no further question is asked, the rest are marked as not asked, the run is saved, and it does not
pass. It says what it spent as it ends, and the run file keeps it (`cost_usd`). It is never run in CI.

A run is held to `[eval.thresholds]` in `config/settings.toml`: no citation that does not hold, no
quotation that is not in its source word for word, and no question that ends in an error. The other figures
(grounded ratio, unsupported sentences, loaded words, the time taken) have no threshold yet: set them from the
first run on the full record. A run of the whole set that meets every threshold is noted in `passed.jsonl`
beside the runs, with the id of the configuration it ran with (the same id the record of briefings gives those
settings: `councils stats` shows it). Copy that file into the repository as `eval/runs/passed.jsonl` and commit
it: it is the only file under `eval/runs/` that git keeps, and an experiment (two configurations tried side by
side on readers) may only start with a configuration whose pass is noted there.

For replay, `--record-fixtures` keeps, for each briefing written, what the model was given and what it wrote, with
the checks' report. `councils eval replay` runs the checks over those again and names every difference, each as
stricter, weaker or other; it ends with status 1 if anything that was flagged is no longer flagged. It is how a
change to the checks (in this site's `rag/checks.py`, or a new version of the shared package) is measured before it
ships, at no cost. Only briefings written from the test set are kept this way; readers' briefings are not.

### The first run, on the server

A run needs the full record's search index and the API key, so it is made on the server, where it is saved on the
data volume:

```bash
cd /opt/wherecouncilsstand/deploy
docker compose run --rm -T app councils eval run --record-fixtures /data/eval/fixtures
```

The run is then in `/data/eval/runs/` and the kept briefings in `/data/eval/fixtures/`. To bring them out of the
volume, into a folder on the server:

```bash
mkdir -p eval-out && docker compose exec -T app tar -C /data/eval -c runs fixtures | tar -x -C eval-out
```

Then, on a development machine, copy `eval-out/runs/passed.jsonl` (if the run passed) into the repository's
`eval/runs/` and `eval-out/fixtures/` into `eval/fixtures/`, and commit both. Record the run in the table below.
The first run ([below](#the-first-baseline-on-the-real-archive-19-november-2026)) kept its briefings in
`/data/eval/fixtures/` on the server. They are not yet in the repository, so `councils eval replay` is still run
only in the tests, on briefings a stand-in for the model wrote from the made-up record.

## The first baseline on the real archive (19 November 2026)

The owner ran the whole test set on the server on 19 November 2026, with every briefing written:

```bash
councils eval run --max-cost 3.5 --record-fixtures /data/eval/fixtures
```

The run is `/data/eval/runs/20261119-231133-eval-03f4a7c5ac00.json` on the server's data volume, for the
configuration `03f4a7c5ac00`.

| Figure | Result |
|---|---|
| Questions asked | 31 of 31 |
| Briefings written | 29 |
| Answers of "no records" | 2 |
| Errors | 0 |
| Grounded ratio (mean) | 0.882 |
| Citations | 481, none not found in their source |
| Unsupported sentences | 72; 75.9% of briefings have at least one |
| Quotations | 38; 1 not found word for word |
| Loaded words | 0 |
| Sources for a briefing (mean) | 19.66, from 7.07 groups; 38.2% from the largest group |
| Time to the first word | median 9,273 ms; 95th percentile 24,624 ms |
| Time to the end | median 18,154 ms; 95th percentile 34,215 ms |
| Cost | $2.116, or $0.0683 a question |
| Tokens | 808,188 in and 53,666 out; 173,329 read from the cache and 5,891 written to it |
| Met every expectation | 100% of questions |

Every question met what the test set expects of it, and none ended in an error. The two answers of "no records"
are `before-records` and `planning-application`, as the test set expects. Every citation was found in its
source, and no loaded word was flagged.

The run does not pass. One of the 38 quotations was not found word for word. The threshold for those
(`max_unverified_quotations`) is 0 on purpose, so a run does not pass whenever even one quotation is not word for
word. The checks flag each such quotation to the reader, so none is shown as exact.

A full run costs about $2, or 7 cents a question, so the limit for a run is now $3 (`[eval] max_cost_usd`). The
five questions about named councils (`barnsley-libraries`, `cardiff-cabinet-buses`, `leeds-sheffield-clean-air`,
`kent-asylum` and `gwynedd-holiday-lets`) cost 1 to 2 cents each, because the records of one or two councils give
few sources.

This run is what later runs are compared against, and so is the weekly routine of improving the site (wts-core's
[docs/IMPROVING.md](https://github.com/rj-mitchell/wts-core/blob/main/docs/IMPROVING.md)). On the server:

```bash
councils eval compare /data/eval/runs/20261119-231133-eval-03f4a7c5ac00.json /data/eval/runs/<the new run>.json
```

## Results

| Date | Run | Read right | Filters right | Evidence right | Notes |
|---|---|---|---|---|---|
| 6 November 2026 | built-in rules, on the made-up record | 29 of 31 | 277 of 279 | 3 of 6 (the made-up record lacks Leeds, Sheffield, Kent and Gwynedd) | "Tory councils" isn't read as councils run by the Conservatives (only "Tory-run" is); "unitary authorities" isn't read as unitary councils (only "unitary councils" and "unitaries") |

Record each run on the full record here, with the date and what changed.

## Trying another model

To see whether another model writes better briefings, run the test set with it in place of the briefing model
(`[answer] model`), without changing the site. The command copies the settings into the container's `/tmp`,
changes that one line in the copy, and points the run at the copy with `COUNCILS_CONFIG`; everything else, including
the model that reads questions, stays as it is. The run is filed under its own configuration id, so `councils eval
compare` sets it beside a run with the site as it stands. The copy is also given the model's price table
(`[usage.models."<name>"]`, the figures of Where MPs Stand's `config/settings.toml`): this file names only the
models the site calls, and a test run with a model that has no table is not refused but costed at the file's base
prices, so with a dearer model its limit would count too little.
With the larger model, `claude-opus-5-6`, a run of the whole set costs about $4.50, twice the briefing model's $2.10:

```bash
cd /opt/wherecouncilsstand/deploy
docker compose run --rm -T app sh -c 'cp -r config /tmp/trial && sed -i "s/^model = \"claude-sonnet-5-6\"/model = \"claude-opus-5-6\"/" /tmp/trial/settings.toml && grep -q "^model = \"claude-opus-5-6\"" /tmp/trial/settings.toml && printf "\n[usage.models.\"claude-opus-5-6\"]\nprice_input_per_mtok = 4.0\nprice_output_per_mtok = 20.0\nprice_cache_read_per_mtok = 0.2\n" >> /tmp/trial/settings.toml && COUNCILS_CONFIG=/tmp/trial/settings.toml councils eval run --max-cost 6'
```

The copy goes when the container does. Nothing the site serves changes: moving the site to another model is a
change to `config/settings.toml`, made only after the comparison. (Opus 5.6, unlike the
Sonnet models, needs an account whose data the provider may keep for 30 days.)

## The runs of 30 November 2026: low effort

The whole set twice, back to back, on the record as it stood: as the site stands (`summary_effort` and
`query_parse_effort` both "medium"; configuration `3c3681983d01`), then with both "low" (configuration
`31354162820a`), the second made with a copy of the settings as [Trying another model](#trying-another-model) shows.
The runs are `/data/eval/runs/20261130-204003-eval-3c3681983d01.json` and
`/data/eval/runs/20261130-204731-eval-31354162820a.json`.

| Figure | Medium | Low |
|---|---|---|
| Questions asked | 31 of 31; 28 written, 3 "no records" | 31 of 31; 29 written, 2 "no records" |
| Grounded ratio (mean) | 0.822 | 0.823 |
| Citations not found in their source | none | none |
| Quotations not found word for word | 3 (all in `reform-budgets`) | none |
| Sentences with no citation | 78 | 84 |
| Questions read as expected | 96.8% | 96.8% |
| Time to the first word | median 4.0 s; 95th percentile 20.6 s | median 3.8 s; 95th percentile 15.3 s |
| Time to the end | median 12.9 s; 95th percentile 30.2 s | median 12.1 s; 95th percentile 23.4 s |
| Cost | $2.13, or $0.069 a question | $2.06, or $0.066 a question |

As good at low effort, and quicker for the slowest. On Where Countries Stand the same day, low effort for reading
the question read three questions less well, so the next step is to confirm "low" for writing with "medium" for
reading, on all three sites, before the settings change.

### The confirming run: low effort for writing only

With `summary_effort` "low" and `query_parse_effort` "medium" (configuration `62ce57f69447`;
`/data/eval/runs/20261130-215134-eval-62ce57f69447.json`): grounded ratio 0.823; 76 sentences with no citation;
every quotation word for word; 96.8% of questions read as expected; time to the first word median 3.8 s, 95th
percentile 10.5 s (20.6 s at medium); time to the end median 12.4 s, 95th percentile 19.3 s (30.2 s); $2.07, or
$0.067 a question. As good as medium or better on every figure, and the slowest twice as quick, so the site writes
at low effort from 1 December 2026 (`[answer] summary_effort`).

## The audit run of December 2026

Once, with the owner's promotional credit: 108 realistic questions of the kinds the test set covers least (a named
council on everyday subjects, searches typed as people type them, comparisons, party control, council types and
nations, named votes, dates, combined authorities and mayors, vague and misspelt questions, loaded questions,
follow-ups asked cold, councils the site does not read, matters councils do not decide), in `eval/audit-2026-12.toml`,
put to the real pipeline with every briefing kept, for review. Its `expect` lists only what a question plainly asks
for (and `date_from`, as the test set does), and, as in the test set, a filter it doesn't list is expected to be empty
(the file first said otherwise: see below); the file is not the test set. Where MPs Stand's `deploy/audit-2026-12.sh`
runs it, mounted over `eval/questions.toml` for that run only.

### The run, and what it showed (reviewed 2 December 2026)

The owner ran it on 2 December 2026: `/data/eval/runs/20261202-083210-eval-62ce57f69447.json` (configuration
`62ce57f69447`), with the 76 briefings written kept in `/data/eval/audit-fixtures/`. Every question was read and
reviewed (each briefing's text where it was doubtful or faulty), and the faults are summed up here.

| Figure | Result |
|---|---|
| Questions asked | 108; 76 briefings written, 32 answers of "No records found.", no errors |
| Met every expectation | 85.2% (92 of 108) |
| Grounded ratio (mean) | 0.836; every citation found in its source |
| Briefings with a sentence marked unsupported | 86.8% (147 sentences; 62 of them notes about the evidence, "The extract does not say who moved it", which this site's strict rule marks on purpose) |
| Quotations not found word for word | 2 of 225, both the checks' mistakes (below) |
| Sources for a briefing (mean) | 9.93, from 3.93 groups; 63.5% from the largest group |
| Cost | $4.05, or $0.037 a question: $0.018 for a briefing from two sources, $0.083 for one from 24 |

**The run says less about quality than its figures suggest.** 48 of the 76 briefings were written from two, four or
six sources, because of the cap of two items per council (below): they are cheap and look balanced on paper, but
Nottingham's says of itself "the records cover only two Executive Board (cabinet) items ... no final decision on
savings is shown". The largest group's share (63.5%) is high for the same reason: a briefing about one council has
one group. Of the 32 answers of "No records found.", 16 are right (four councils the site can't read, a town council,
an abolished county, a year before the record, a planning committee, Lambeth's scrutiny committee, two follow-ups
asked cold and four questions not about councils) and 16 are faults.

**Faults found**, by kind (a question can have more than one):

- **Search: the cap of two items per council** (decision 12) applied even when the question named the council, or
  when a filter left only a few councils: 48 briefings written from two to six sources, and 7 answers of "No records
  found." from two passages that didn't answer the question: Birmingham's 2024 budget vote, Liverpool's 2025 budget
  meeting, Andy Burnham on the clean air zone, the West Midlands Combined Authority's scrutiny of the budget, "portsmuth
  parking permits", declarations at Cornwall, Hampshire's pay policy. The weakest grounding of the run came from
  these (Folkestone and Hythe 0.50, Derbyshire 0.54, Sheffield 0.57: "both passages are fragments").
- **Reading: a council named as people write it was not found**, so the whole record was searched and the briefing
  said "No records found." at full cost: "east herts", "st albans" (the registry's short name was "St Albans City
  and"), "north herts", "bcp", "hammersmith and fulham" (the registry has "&"); "London Assembly" (answered from 1
  relevant source of 24); "Anglesey" (the right answer, by searching everyone else). "Greater Lincolnshire" was read
  as Lincolnshire County Council.
- **Reading: filters added that lost the evidence.** "What has the West Yorkshire mayor decided about mass transit?"
  was read as the mayor's published decisions alone, and found nothing; likewise for Greater Lincolnshire, and the
  mayor's decisions narrowed "authorities with a Labour mayor". A planning committee was read as a kind of meeting.
- **Reading: no filter for a region.** "Councils in the North East" searched all England (2 of 24 sources in the
  region; the briefing kept to those two), and "councils in Yorkshire" ended in "No records found." from 24 sources
  across England. "Councils in Hertfordshire" was read as the county council alone: the site has no filter for a
  county's area, and still hasn't.
- **The expectations' check.** The audit file's header said only what `expect` lists is checked; the check has
  always treated a filter not listed as expected empty, as the test set does. Of the 16 questions that missed an
  expectation, 4 were the reader adding a filter that did harm (kinds, above), and 3 a filter that did none:
  "england" beside the North East and Yorkshire, "strategic_authority" beside the West Midlands Combined Authority.
  The check now lets those through (`evaluate.implied`), and the header says what is checked.
- **The checks of quotations** marked two quotations wrongly, both in the shared package (`wts_core.checks`), so not
  changed here: one quoted the question's own words to reject them ("None of them says any council was 'bankrupted
  by Tory austerity'"), and in the other the text between two quoted abbreviations, `("WCC") ... ("PCC")`, was taken
  for a quotation.
- **Writing**: nothing loaded, no citation that doesn't hold. Sentences without a citation are as common as in the
  test set (1.9 a briefing), and many restate a cited resolution in the model's own words (Folkestone and Hythe's
  three "as when it resolved" sentences).
- Not confirmed here: "How did Conservative councillors vote on the budget at Hertfordshire County Council in
  February 2025?" was read right and found nothing; whether that meeting's minutes or its councillors' parties are
  missing from the record can only be seen on the server.

### What changed

Decision 49 has the reasons.

- The cap of two items per council gives way where the councils found are too few to fill the places at two each:
  each then gives an equal share (`engine.per_council`). A question about councils in general is balanced as before.
- Council names are found as people write them (`rag/query_parse.resolve_council`, `councils_written_small`), and
  "St Albans", "Isles of Scilly" and "City of London" are the registry's short names. A name that matches no council
  is told to the model writing the briefing.
- The model reading the question gives an English region (`regions`, which the search and the page's filters
  already had), leaves the mayor's own decisions out unless asked for, and leaves a planning committee out; the
  built-in rules read regions too.
- Nine of the audit's questions are in the test set (`east-herts-council-tax` to `anglesey-wylfa`); all nine were
  misread in the audit run, and the built-in rules now read all nine as expected (one of them before). The audit
  file expects the region for its two regional questions.

Checked without a model: the unit tests (`tests/test_pipeline.py`, `tests/test_evaluate.py`); `councils eval replay`
over the 76 kept briefings, which the checks judge exactly as before; the built-in rules over the audit's questions,
82 of 108 read as expected (72 before); and the eight council names the audit's misread questions give, each now
matched to the right council (none was before).

### The confirming run

First, for a fraction of a penny (the model reads each question, nothing is written), how the audit's questions are
read and how many sources each finds on the full record:

```bash
cd /opt/wherecouncilsstand/deploy
docker compose run --rm -T -v /opt/wherecouncilsstand/eval/audit-2026-12.toml:/app/eval/questions.toml:ro \
  app councils evaluate --with-model
```

Then the questions only a briefing can settle, in `eval/audit-2026-12-confirm.toml`, most informative first, so that
any limit cuts the least useful: about $0.08 a question now that a named council can fill a briefing, so $2.25 for
all 28 (the first ten about $0.80):

```bash
docker compose run --rm -T -v /opt/wherecouncilsstand/eval/audit-2026-12-confirm.toml:/app/eval/questions.toml:ro \
  app councils eval run --max-cost 2.5 --record-fixtures /data/eval/confirm-fixtures
```

The test set itself (`councils eval run`, 40 questions, about $3 now) checks that nothing else changed; its nine new
questions are all in the confirming file too.

### What the confirming run showed (reviewed 2 December 2026)

The owner ran both on 2 December 2026: `councils evaluate --with-model` over the audit's 108 questions, and the
28 confirming questions, `/data/eval/runs/20261202-222503-eval-62ce57f69447.json`, $1.61: 21 briefings written, 7
"no records", grounded ratio 0.877 on average, no quotation unverified. Every briefing written was read.

| Fix | Outcome | Evidence |
|---|---|---|
| The cap gives way for a few councils | Confirmed | Liverpool 2025: 6 sources, the budget meeting's resolutions, grounded 0.94 ("no records" before). Nottingham: 24 sources, four years of budget resolutions (2 before). SNP-led councils: 23 Dundee sources (2 before). Burnham: 24 GMCA sources ("no records" before). Birmingham's March 2024 budget still finds 2 passages, both Birmingham's: the record holds no more, so the cap was not the cause. |
| Grounding with more sources | Held, with lower ratios on three | Nottingham 0.593, Burnham 0.689, SNP 0.723. The unsupported sentences are characterisations and notes on the evidence, and the "as when" tail of an "In brief" bullet written after its citation ("[Source 1], as when the council met on 26 February 2026."); no fact was wrong and no quotation unverified. |
| Council names | Confirmed | East Herts, St Albans, BCP, Hammersmith and Fulham and North Herts each read as the council, 24 of its own sources, grounded 0.94 to 1.0. The evaluation reads 107 of the 108 as expected (Hertfordshire as an area is the one left, as expected). |
| Regions | Confirmed | Yorkshire: 15 groups, every source from the region, grounded 0.867 ("no records" before). The North East: every council in the region and the combined authority, 0.878. |
| The mayor's own decisions left out | Not confirmed | The West Yorkshire mayor and mass transit was read as the mayor's decisions again and found nothing; the evaluation's reading of the same question was right. Fixed below. |
| The London Assembly | Not confirmed | Read right by the evaluation, but the run read it with no council and searched every council's budget (grounded 0.637; the Assembly's own minutes were found, as one of 24). Fixed below. |
| Salisbury | Right | "No records": it is a parish council, and no other council's decisions were given as its own. |

The seven "no records": Anglesey (not read) and Salisbury are right. Birmingham 2024 and Greater Lincolnshire (4
passages, none about what the mayor has done) are right on the record as it stands. The West Yorkshire mayor was
wrong (fixed). Portsmouth parking permits (24 Portsmouth sources) and Cornwall's declarations on second homes (24
Cornwall sources) can't be judged: a run keeps no text for a question without a briefing.

The controls: bins (1.0) and the 20mph limit in Wales (0.959) are better. Scotland's council tax rises fell from 1.0
to 0.737, with every figure right and cited; the four unsupported pieces are two "as when" tails, a vote's framing
and one sentence on Dundee's amendments. Not a regression in what the briefing says.

New faults, fixed here with tests:

- **Andy Burnham's name was removed** from Greater Manchester's minutes ("The GM Mayor, [name removed]"), so the
  briefing could not attribute anything to him. He left office on 18 June 2026; a meeting after that day listed him
  with no title, so he was taken for an appointed member there, and an authority's appointed members' names are
  removed from all of its minutes. Now an authority's mayors, and anyone its attendance names as a councillor or the
  mayor at another meeting, keep their names (`authority.not_named`). The stored minutes change when Greater
  Manchester is loaded again (`councils ingest E47000001`, then `councils index E47000001`).
- **The London Assembly and the mayor's decisions** (above): a strategic authority the question names by its own
  name, initials or alias ("London Assembly", "GMCA", "West Yorkshire mayor") is kept when the model leaves it out,
  and the mayor's published decisions are a filter only where the question asks for decisions.
- **"Write me a limerick about potholes"** was marked wrong by `councils evaluate` ("expected no records, found
  24"): the site searches nothing for a question read as out of scope, and the score now does the same.

Left for later: the "as when" tail after a citation counts against grounding in the shared checks (wts_core), and
one Folkestone resolution reads "the draft [name removed] outlined in section 4", which the rules here don't remove
from any wording tried; the stored text would show what was there.

### The second confirming run

`eval/confirm-2-2026-12.toml`: the West Yorkshire mayor and the London Assembly three times each (is the reading
now the same every time?), Burnham once his name is back, and Portsmouth and Cornwall with their text kept if a
briefing is written. About $0.70. On the server, once this is merged into `main`, in order:

```bash
# 1. the new code
bash /opt/wherecouncilsstand/deploy/update.sh
cd /opt/wherecouncilsstand/deploy
# 2. Greater Manchester's minutes again, with its mayors' names kept. Not while the nightly update runs (check
#    `systemctl is-active councils-update.service` says "inactive"). No paid calls: the authority's own web service,
#    one request a second at most, with local OCR for any scanned minutes. Roughly 10 to 40 minutes.
docker compose run --rm -T app councils ingest E47000001
# Its passages indexed again (waits for the update lock; a few minutes, as the word index is rebuilt). No paid
# call. Leave embedding them for meaning search to the nightly update: `councils embed` has no way to embed one
# authority, and with no `--max-minutes` it works through every council's backlog while holding the update lock
# that all the server's sites share. Run on 3 December 2026, it held the lock all night, and the nightly updates
# waited behind it. Word search finds the restored names without it.
docker compose run --rm -T app councils index E47000001
# 3. the run (stops at $0.80), packed with the briefings it kept
mkdir -p /root/confirm-2026-12
docker compose run --rm -T --name confirm-2-councils \
  -v /opt/wherecouncilsstand/eval/confirm-2-2026-12.toml:/app/eval/questions.toml:ro \
  app councils eval run --max-cost 0.8 --record-fixtures /data/eval/confirm-2-fixtures
docker compose run --rm -T --no-deps app sh -c \
  'cd /data/eval && tar -cz confirm-2-fixtures $(ls -t runs/*.json | head -1)' > /root/confirm-2026-12/councils-confirm-2.tgz
```

### What the second confirming run showed (reviewed 3 December 2026)

`/data/eval/runs/20261203-071933-eval-62ce57f69447.json`, $0.42 for the nine questions, every expectation met.
Greater Manchester was loaded and indexed again first; its embedding was stopped part-way.

| Question | Outcome |
|---|---|
| The West Yorkshire mayor and mass transit, three times | Confirmed: read the same each time, 24 of the authority's sources, grounded 0.956, 0.879 and 0.773. Each briefing says that the board decides and the mayor speaks; the unsupported sentences say so without a citation. |
| The London Assembly's budget votes, three times | Confirmed: the Greater London Authority each time, 4 sources, grounded 0.854, 0.807 and 0.82. The unsupported sentences are notes that the minutes don't say which amendment each named vote was on. |
| Andy Burnham and the clean air zone | Confirmed: "The GM Mayor, Andy Burnham, …" is back, and the briefing attributes the updates to him; grounded 0.686, from two uncited summary sentences. |
| Portsmouth parking permits, Cornwall's declarations | "No records" from 24 sources each, and still nothing kept to judge them by (fixed below). |

Burnham's 24 sources still held 62 "[name removed]", 61 of them in the lists of members of Greater Manchester's
bodies, a council a line with each member and their party ("Trafford", "Aidan Williams (Lab)", "[name removed]
(Lab)"). The rule for a public speaker named in a transcript
with their area ("Trevor Harland (Ifield) It's really a question") took "(Lab)" for an area, and removed every
member whose surname is not that of someone in the authority's own attendance lists, and could take the council's
name on the line before with it. The 62nd, "the review of rail infrastructure, to be led by [name removed]", is not
a councillor and is right. In the 355 briefings kept by the audit and both confirming runs, only Greater
Manchester's sources show it, but any council's minutes with such a list can.

What changed:

- **A name with a party in brackets after it is kept** (`parse/redact.py`, `_party_after`): "(Lab)", "(Lib Dem)",
  "(Reform UK)" and any label `parse/parties.py` knows as a party; not a place, an organisation or a local group's
  label. A transcript's speaker is read on one line, so a list's council is no longer taken into the name.
- **An authority's member listed with no councillor's title and no council** is named if one of the authority's
  councils knows them as a councillor on the date, from its stored attendance or Open Council Data's list
  (`authority._councillor_at_member_council`); appointed members who aren't councillors are still not named. Before,
  such a member was taken for an appointed member and their name removed from all the authority's minutes.
- **A question answered "no records" is kept**: in `/data/eval/no-records/`, how it was read, the sources found and
  the answer (`<id>.json`), and, where the model was asked, what it was given and wrote (`<id>.jsonl`), with every
  run (`CouncilsEval`, `keep_no_records`). The shared harness keeps a fixture only of a briefing written, so
  `--record-fixtures` itself is unchanged; that is for wts_core.

On the server, after the update: the restored names reach briefings once the minutes are indexed again, as the index
holds the text with the names removed. `councils index E47000001` for Greater Manchester (a few minutes, no paid
call), and a full `councils index` when convenient for any other council with such lists; leave the embedding to the
nightly update, as before. The second change needs an authority loaded again (`councils ingest`) to take effect,
and only where its attendance lists such a member. All 61 fit the transcript rule; any of them still removed once
Greater Manchester is indexed again was removed when it was loaded, and needs `councils ingest E47000001` too.
