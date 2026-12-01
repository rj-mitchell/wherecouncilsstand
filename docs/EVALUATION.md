# Evaluation: the briefing test set

The briefing test set and how to score a change against it. The set (`eval/questions.toml`) is a fixed list of
realistic questions, each with the reading a careful researcher would give it and, for some, what the evidence must
contain. Every change to how questions are read or how the minutes are searched can be scored against it, so a
change that helps one kind of question but breaks another is caught. Where MPs Stand and Where Countries Stand keep
sets like it, and `councils evaluate` is adapted from Where Countries Stand's.

It is a starter set of 31 questions. Add to it whenever a real question is read badly or finds the wrong evidence:
the question as asked, and what it should have produced.

## Scoring

Nothing is written: no briefing, and no cost unless `--with-model` is given.

1. Reading the question. Each filter chosen is compared with `expect` in `eval/questions.toml`: the councils
   named, nations, kinds of council (county, district, unitary, metropolitan, London borough), kinds of meeting (full
   council, cabinet, policy committee), the party in overall control, councillors' parties, the dates (by year), and
   whether the question is about how councillors voted. A filter not listed is expected to be empty. "default" dates
   mean the site's default range, the last four years. `<field>_any` lists readings that are equally acceptable.
2. The evidence. For questions marked `no_records` (for example, a year before the record starts in May 2018),
   nothing should be found, so the briefing says "No records found." For questions with `include`, the sources found
   must include at least one from each council listed (by GSS code).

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
`config/settings.toml`), about 31 small calls. It is never run in CI.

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
With the larger model, `claude-opus-5-5`, a run of the whole set costs about $4.50, twice the briefing model's $2.10:

```bash
cd /opt/wherecouncilsstand/deploy
docker compose run --rm -T app sh -c 'cp -r config /tmp/trial && sed -i "s/^model = \"claude-sonnet-5-5\"/model = \"claude-opus-5-5\"/" /tmp/trial/settings.toml && grep -q "^model = \"claude-opus-5-5\"" /tmp/trial/settings.toml && printf "\n[usage.models.\"claude-opus-5-5\"]\nprice_input_per_mtok = 4.0\nprice_output_per_mtok = 20.0\nprice_cache_read_per_mtok = 0.2\n" >> /tmp/trial/settings.toml && COUNCILS_CONFIG=/tmp/trial/settings.toml councils eval run --max-cost 6'
```

The copy goes when the container does. Nothing the site serves changes: moving the site to another model is a
change to `config/settings.toml`, made only after the comparison.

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
follow-ups asked cold, councils the site does not read, matters councils do not decide), in
`eval/audit-2026-12.toml`, put to the real pipeline with every briefing kept, for review. Its `expect` lists only
what a question plainly asks for (and `date_from`, as the test set does), and only that is checked; the file is not
the test set. Where MPs Stand's `deploy/audit-2026-12.sh` runs it, mounted over `eval/questions.toml` for that run
only.
