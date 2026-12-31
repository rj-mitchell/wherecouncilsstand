# Operations

How the maintainer runs Where Councils Stand on the server once it is installed: the nightly update, the website
and its spending limits, reports and statements, statistics, deletion, and the state database. Installing the site
and deploying new code are in [`DEPLOY.md`](DEPLOY.md).

Commands are run on the server in `/opt/wherecouncilsstand/deploy`. Any `councils` command runs in a one-off
container: `docker compose run --rm -T app councils <command>`.

## The nightly update

`councils update` brings every council already loaded up to date. `councils-update.timer` runs it every day at
03:17 UTC, when councils' servers are quietest.

### The steps of a run

First, Open Council Data's yearly lists of councillors are fetched if a year isn't held, or the newest is over 30
days old (decision 37, [`DATA.md`](DATA.md)): at most ten small files, from one site.

Then, for every loaded council, 20 at a time and one request at a time to each council's server:

1. The committee list is fetched again if the cached one is more than a week old. A new or renamed full council
   or cabinet is picked up by the rules in `committees.py`.
2. Each committee's meetings since May 2018 are listed again, so new meetings appear.
3. New meetings are fetched, and so are meetings from the last 120 days (`[modgov] refetch_days`), because minutes
   can change or be published late until they are approved at the next meeting. Older meetings come from the cache.
4. Minutes published only as a document are read for meetings older than three weeks, where the council serves
   documents. A document that is a scan is read by OCR, once ("Scanned minutes", below).
5. Attendance records with no party of their own are given the party Open Council Data lists for the year, where
   its rule allows (decision 37).
6. Named votes and declarations are read again for each council whose stored meetings changed.
7. The search index is updated for each council that changed. Passages whose text is unchanged keep their vectors.
   New and changed passages are embedded for meaning search for up to `--embed-minutes` (60 on the server), and
   the rest on the next run. The new rows are merged into the indices, and index files superseded more than an
   hour ago are deleted. If nothing changed, the index isn't touched.
8. Where MPs Stand's list of current MPs (`https://wherempsstand.com/api/people`) is fetched again, for the MPs
   whose seats overlap each council's page (decision 31), into `data/mps.json`. If that site can't be reached, or
   answers with something that isn't a list of MPs, or with fewer than half as many as the last copy, the last good
   copy is kept (or, before the first good fetch, the one kept with the code, `data_static/mps.json`). The pages
   read the new copy at once; nothing is asked of Where MPs Stand while a page is served.
9. A summary is printed and appended to `data/updates.jsonl`. A run takes about 50 minutes:

   ```json
   {"finished": "2026-10-25T21:05:01", "minutes": 51.7, "councils": 214, "changed": 17, "new_meetings": 23,
    "failed": ["E07000072", "E07000076"], "not_fetched": {"S12000014": 1}, "robots": [],
    "passages_embedded": 9927, "still_to_embed": 0,
    "index": "merged", "mps": {"mps": 650, "unmatched": []}, "lists": {"years": [2017, 2018, 2019, 2020, 2021,
    2022, 2023, 2024, 2025, 2026]}, "needs_attention": false}
   ```

   `"not_fetched"` gives, for each council that was updated but for some of its meetings, how many meetings its
   server failed on. What was stored of them is kept and they are asked for again the next day, so this doesn't
   make the run need attention.

   `"lists"` gives the years of Open Council Data's lists held (decision 37), and under `"failed"` any year that
   couldn't be fetched, with the reason. A failed year doesn't make the run need attention: parties already filled
   from the lists are worked out again from the copies held.

   `"mps"` gives how many MPs the list had and the seats overlapping a council that no MP on it sits for (a vacant
   seat, or a seat the two records name differently), or, if the list couldn't be had, `"error"` and the date of the
   copy kept (`"kept"`). Neither makes the run need attention.

   It exits with status 1 if `needs_attention` is true: more than a tenth of councils, and more than five, failed.

### Built to keep working

| Risk | What happens |
|---|---|
| A council's server is down, slow or refuses a request | A cached response is used instead. If something needed isn't cached (today's meeting list, a new meeting), that council is left as stored and listed under `failed`, and tried again the next day. |
| A council's server fails on one meeting, or on a meeting's minutes document | The rest of the council is updated. That meeting keeps what was stored of it (a new one waits), is counted under `not_fetched`, and is asked for again the next day. Until 30 November 2026 one such meeting stopped the council's whole update, as one document did Falkirk's every night. |
| A council's meetings keep timing out | After two in a row (`timeouts_in_a_row` in `config/settings.toml`), that council is stopped for the night and nothing is stored for it. |
| Many councils fail at once | More likely a problem on the server (the network, the disk). The run exits 1. |
| A run is interrupted | Each council is written only when its update is complete. The next run carries on, and embedding resumes where it stopped. |
| A council moves full council or cabinet to a new committee | Picked up within a week if its title follows the usual patterns. Otherwise add it to `data_static/committees.csv`. |
| A council relabels a party | Mapped by the rules in `parse/parties.py`, or listed by `scripts/party_labels.py` for a decision. Run `councils parties` after changing either. |
| The vote parser improves | `councils parse` reads every council's stored minutes again (20 to 30 minutes on the server), with no downloads. Compare before showing anything hidden again ("After a parser fix", below). A change to which tables are kept as possible votes (`vote_tables` in `parse/minutes.py`) reaches the store only when each council's meetings are read again from the cache, as the nightly update does: run `councils parse` after that update, not before, or a table stored in part (the first half of one split by a page break) is read as a whole vote. |
| The site is busy while the run rewrites the store, one council at a time | The site keeps what it has made of each council (its page, its named votes and each vote's page) until that council's own files change, or the suppression list does, so a change to one council never makes the others' pages again. The list of councils is built again when any council changes, and while that happens requests are given the list as it was. The sitemaps are kept until the record or what is hidden changes, and so are the home page's latest named votes (or until the suppression list changes), which are made from each council's kept votes. Until 21 November 2026 every change threw away every council's pages, and on 20 November, with a slow rule in `parse/redact.py`, the site stopped answering during the run. |
| Open Council Data can't be reached, or answers wrongly | Its yearly lists are kept as last fetched, so parties taken from them stay as they were; the summary's `"lists"` names the year that failed. |
| Where MPs Stand can't be reached, or answers wrongly | Its list of MPs is kept as last fetched, so the MPs on councils' pages stay as they were; the summary's `"mps"` says why. |

Nothing is ever deleted because a server didn't answer.

### Scheduling and alerts

```bash
systemctl list-timers councils-update.timer       # when it runs next
journalctl -u councils-update.service -n 100      # the last run's output
systemctl start councils-update.service           # run one now
docker compose run --rm -T app tail -n 5 /data/updates.jsonl
```

Every site's update on the shared server takes the same lock (`/var/lock/wheretheystand-update.lock`) and waits
for it, so only one runs at a time. A run can therefore start late; while it waits, `systemctl status
councils-update` shows it as "activating".

`councils index` takes the same lock itself (decision 29), so it never runs beside an update: started while one
runs, it says "Waiting for the server's update lock", and carries on by itself when the update ends (Ctrl-C stops
waiting). The containers see the lock through a read-only mount of the server's `/var/lock` (`docker-compose.yml`).
If the lock file isn't there, as after a restart of the server before any update has run, the command does nothing
and says so; make the file with `touch /var/lock/wheretheystand-update.lock` and run it again.

If the update, the backup, the weekly report or the topic briefings' run fails, the server emails the charity's
operations mailbox with the result and the last log lines, at most once every six hours (Where MPs Stand's
[`docs/HOSTING.md`](https://github.com/rj-mitchell/wherempsstand/blob/main/docs/HOSTING.md), "Email from the
server"). A backup timer that stops running sends no failure of its own, so `councils-backup-check.timer` runs
`councils backup-check` every day at 11:47 UTC. It fails, and so sends the same email, if the last backup or off-site
copy is over two days old or the last off-site copy failed.

### Problems a run reports

- The same councils under `failed`, day after day. Their server is down or refusing requests. `councils list
  --status ok` shows each council's meetings site, to check by hand. A council that has moved to a new address needs
  `data_static/councils.csv` rebuilt (`scripts/build_councils.py`).
- The same council under `not_fetched`, day after day. One of its meetings or documents answers with an error.
  `journalctl -u councils-update.service | grep <its code>` names the meeting and the address. Nothing stored is
  lost; if the address is broken on the council's own site, there is nothing to do but tell the council.
- `needs_attention`. Check the network from the server, then the disk (`df -h`), then the log.
- `still_to_embed` keeps growing. Raise `--embed-minutes` in `councils-update.service`, or run `councils embed`
  on its own.
- A council under `robots`. This happens only with `[robots] obey` switched on (it is off, decision 21): the
  council's robots.txt has started to forbid reading it, and nothing was read or changed.
- Seats under `"mps"` `"unmatched"`. A seat is vacant, or Where MPs Stand spells its name differently from the ONS
  lookup: that seat is listed on council pages without a link until it has an MP on the list. A name that differs
  needs a rule in `seat_key` (`src/councils/sisters.py`). After a boundary change, rebuild the seats with
  `scripts/mp_links.py` ([`DATA.md`](DATA.md)).
- A council's meetings suddenly drop to zero. Its committees have probably been renamed. Look at its committee
  list (`zcat /data/raw/modgov/<GSS>/committees.xml.gz`) and add the new titles to `data_static/committees.csv`.
- "OCR is not available" in the log. The image has lost Tesseract, or its language data: scanned minutes are not
  read, and nothing else is affected ("Scanned minutes", below).

### Adding councils

The update reads only councils already loaded. To add some (a council whose site has started to answer, or new
rows in the registry), load them once by GSS code or name, then run the update so they are indexed:

```bash
flock /var/lock/wheretheystand-update.lock docker compose run --rm -T app \
  councils load E08000025 E10000012 --workers 20 | tee /tmp/load.jsonl
systemctl start councils-update.service
```

Each line of `/tmp/load.jsonl` should have `"error": ""`; run a council that failed again with `councils ingest
<GSS>`. A site that refuses (403, a bot check) is left for a letter ([`outreach/`](../outreach/)), never worked
around. Load strategic authorities after their constituent councils, because their members' parties come from
those councils' records; `--type strategic_authority` loads them all, Wales's corporate joint committees among them
(decision 38). Run `councils lists` first if the data folder has none of Open Council Data's lists yet: a joint
committee's member is named only where a list, or their council's record, shows they are a councillor.

### Why meetings have no minutes

A council is rated "Partial" on the councils page when under 70% of its meetings have minutes text. `councils gaps`
says why, council by council, so that the maintainer can see where work would gain the most. It reads only the store
and the cache in the data folder, and asks nothing of any council's site:

```bash
docker compose run --rm -T app councils gaps > /tmp/gaps.jsonl      # every loaded council
docker compose run --rm -T app councils gaps E08000025 "Essex County Council"
```

It prints one JSON line for each council and a last line of totals, the councils with the most meetings to gain
first (the figures here are made up):

```json
{"gss": "E08000025", "name": "Birmingham City Council", "meetings": 412, "without_minutes": 131, "not_yet": 6,
 "cancelled": 3, "refused": 97, "scanned": 4, "no_document": 19, "unknown": 2, "to_gain": 122,
 "with_decisions": 31, "recorded": true}
```

Each stored meeting with no minutes text is counted under one cause:

| Cause | What it means |
|---|---|
| `not_yet` | The meeting is newer than 120 days (`[modgov] refetch_days`), so its minutes may not be approved yet. The update reads them when they come |
| `cancelled` | Its stored status says it was cancelled, postponed or withdrawn, so there are no minutes to find |
| `refused` | A minutes document was found for it, but the site refused to serve documents to the crawler. A letter is the remedy ([`outreach/`](../outreach/)), never a way round |
| `scanned` | Its minutes document was fetched and held under 200 characters of text, and OCR gave none either (decision 40), or the document was too long to read or OCR isn't installed |
| `no_document` | No minutes document was found for it, on its own page or on a later agenda. The minutes may be published elsewhere on the site, or under a title the reader doesn't know |
| `unknown` | The store and the cache can't tell: a request for the document failed, or it wasn't a PDF |

`to_gain` adds up the last four: `not_yet` comes by itself and `cancelled` never will.

`with_decisions` counts the meetings without minutes that are read from the council's published decisions instead
(decision 42). They are still counted under their cause, because the minutes are still missing.

The last four causes are recorded with each meeting when its council is loaded or updated (`minutes_gap` in the
meetings table), from 29 November 2026. A council stored before then has `"recorded": false`. For those, a
Modern.gov council's `no_document` and `scanned` are worked out again from the stored agendas and the cached
documents. A document that was found and isn't in the cache counts as `unknown`, because nothing kept says whether
it was refused, and so does every such meeting of a council on CMIS, CoINS or its own website. The totals line then
lists those councils (`not_recorded`) with a note. The next update records the cause for every council. That one
night every council's stored meetings change, so every council is indexed again, as `councils index` does.

To see why, for one council, look at what the store and the cache hold (`scripts/minutes_probe.py`, which asks
nothing of any site). `agendas` prints, for its newest meetings without minutes, the cached agenda of the committee's
next meeting item by item: where a minutes document is looked for, and whether the reader takes each item for a
minutes item. `votes` prints the passages of stored minutes since a date that announce a vote in an item where no
named vote was read, as the parser saw them. The image doesn't hold the scripts, so their folder is given to the
container:

```bash
docker compose run --rm --no-deps -T -v /opt/wherecouncilsstand/scripts:/app/scripts:ro app \
  python scripts/minutes_probe.py agendas W06000018 --limit 3
docker compose run --rm --no-deps -T -v /opt/wherecouncilsstand/scripts:/app/scripts:ro app \
  python scripts/minutes_probe.py votes E08000025 --since 2022-04-01 > /tmp/birmingham-votes.jsonl
```

Minutes text is the council's own and may name members of the public: what it prints is for the maintainer, never a
fixture as it stands (`scripts/check_names.py`).

### Surveying councils with no meetings system

Thirty-four councils in `data_static/councils.csv` have the status `none` (29 November 2026): no meetings system the
site can read was found for them, and most publish their minutes as documents on their own websites.
`scripts/survey_sites.py` looks at each one's website to learn what a reader for it would need: the page that lists
its meetings, the site's software, the page's layout as `sources/docsite.py` reads layouts (`sections`, `listing` or
`other`), how many links on it look like minutes, and whether one minutes document has text or is a scan. A link to
a meetings system the registry missed (Modern.gov, CMIS, CoINS or Public Minutes) is the most useful thing it can
find, and is in the `meetings_system` columns.

It is run once, from the server, because many councils' sites answer the server and refuse other networks. The
image doesn't hold the scripts, so their folder is given to the container. It takes a few minutes:

```bash
docker compose run --rm --no-deps -T -v /opt/wherecouncilsstand/scripts:/app/scripts:ro app \
  python scripts/survey_sites.py --out - > /tmp/own-websites-survey.csv
docker compose run --rm --no-deps -T -v /opt/wherecouncilsstand/scripts:/app/scripts:ro app \
  python scripts/survey_sites.py E07000032 S12000041 --out -      # only the councils named, by GSS code
```

A line for each council is printed as it finishes, and the CSV has one row per council, with a `notes` column and
the date of the run (`surveyed`). Copy the file into the repository as `docs/research/own-websites-survey.csv` and
commit it.

The survey asks at most six things of a council (its home page, up to four pages further in, and one minutes
document) and reads its robots.txt once. It makes its requests as the readers do: with the crawler's own user agent,
one at a time to a site, at least a second apart, and longer where robots.txt asks. A site that answers 401, 403 or
429, or with a bot check's page, is not asked again: its row's `status` is `refused`, with what was found before.
Such a council is a matter for a letter ([`outreach/`](../outreach/)). The other statuses are `ok`, `unreachable`,
`robots` (only with `[robots] obey` on), `no website` and `error`. Nothing written carries an IP address: anything
shaped like one is taken out of every row and every line printed, because a refusal's page can quote the address it
refused.

### Scanned minutes

Minutes published only as scanned images are read by OCR (decision 40; [`DATA.md`](DATA.md), "Scanned minutes").
What the maintainer needs to know:

- **The image.** The Docker image has the Tesseract program with English and Welsh language data (`Dockerfile`).
  To check it: `docker compose run --rm -T app tesseract --list-langs` lists `eng` and `cym`. Outside the image
  (a developer's machine) OCR is used if `tesseract` is installed and skipped if it isn't.
- **The first runs.** The scanned documents skipped until now are already in the cache of councils' responses, so
  they are read by the nightly updates that follow the change, with no new requests to councils. OCR takes a few
  seconds a page and one document is read at a time, so an update reads at most 1,500 pages
  (`[documents] ocr_max_pages_a_run`) and leaves the rest for the next night. Expect the first updates to run
  longer, perhaps by an hour or two (it has not been timed on the server yet), and to say in the log "left for the
  next run". Each council whose minutes gain text is indexed and embedded again, as after any change.
- **The cache.** Each document's text is kept in `/data/raw/ocr`, a few kilobytes a document, so it is read once.
  Deleting that folder (`rm -rf /data/raw/ocr`) makes every scanned document be read again, over the next runs.
- **The settings.** `[documents]` in `config/settings.toml`, or `/data/settings.local.toml` on the server.
  `ocr = false` switches OCR off: scanned documents are no longer read, and the text already read from them leaves
  the record as each council is next updated (the cache is kept, so switching it on again costs no reading).
  `ocr_max_pages` is the longest document read (80 pages). `ocr_max_pages_a_run` is the most pages a run reads (0
  for no limit). `ocr_languages` is the language data to read with (`"eng"`; `"eng+cym"` reads Welsh as well, more
  slowly, and each document is then read again).
- **A vote from a scan that is wrong.** Report it as any other ("Reports and the corrections log"), and hide the
  vote meanwhile ("Hiding a page"). The rule keeps a vote only where every name matches a member and the printed
  counts agree, so a mistake means a layout the rule doesn't yet cover: it belongs in `tests/test_ocr.py`.

### Disk space

The data folder holds the stored meetings (Parquet), the search index, and a cache of every response from councils'
servers, so that each meeting is fetched once. The index cleans up after itself on each update (`councils
optimize` does the same by hand, while the site keeps serving). Cached responses are gzipped, except meeting
documents (PDFs), which barely compress.

Modern.gov responses cached before November 2026 are plain XML, and each is replaced by a gzipped copy when next
fetched. To compress them all at once (it waits for any site's update, and can be stopped and run again):

```bash
flock /var/lock/wheretheystand-update.lock docker compose run --rm -T app sh -c \
  'find /data/raw/modgov -name "*.xml" -print0 | xargs -0 -r -n 200 gzip -6'
```

### Commands

`councils --help` lists every command. The ones used in running the site:

| Command | What it does |
|---|---|
| `councils update [councils]` | The nightly update, for every loaded council or the ones named |
| `councils load` | Load councils not yet in the store (`--resume` carries on a first load) |
| `councils gaps [councils]` | Why stored meetings have no minutes text, council by council, from the store and the cache alone ("Why meetings have no minutes", above) |
| `councils parse` | Read votes and declarations again from stored minutes (after parser changes) |
| `councils parties` | Map stored party labels again (after `parse/parties.py` or `data_static/parties.csv` change), and fill parties from Open Council Data's lists again |
| `councils lists` | Fetch Open Council Data's yearly lists not yet held (the nightly update does this itself) |
| `councils index` | Rebuild the search index for all councils, keeping the vectors of unchanged passages. Waits for the server's update lock |
| `councils embed` | Embed passages not yet embedded (`--again` after a change of embedding model). Waits for the server's update lock, as `councils index` does |
| `councils optimize` | Compact the search index and delete superseded files |
| `councils reports`, `councils withdraw` | Reports, takedown requests and complaints about how information is handled, and withdrawn briefings |
| `councils statements` | Statements under the right of reply |
| `councils hide`, `unhide`, `hidden` | Hide a page while a concern about it is decided |
| `councils caution`, `uncaution`, `cautions` | Show named votes read slightly wrongly behind a health warning ("A named vote read wrongly: caution or hide") |
| `councils suppress add`, `suppress list` | Remove a name or phrase the automatic rules missed (the suppression list) |
| `councils waiting`, `would-lapse` | What is waiting for a decision, and what the next tidy would lapse |
| `councils stats`, `weekly-report`, `propose-questions` | How briefings went, and test questions proposed from readers' own |
| `councils tidy` | The nightly deletion, after each backup |
| `councils backup`, `backup-check`, `offsite`, `restore` | The state database's backups |
| `councils reapply-erased` | After a restore: erase again what was erased after the backup was made ("Putting a backup back", below) |
| `councils evaluate`, `councils eval` | The briefing test set ([`EVALUATION.md`](EVALUATION.md)) |
| `councils topics list`, `topics refresh` | The topic briefings: when each was written, and writing those that are due ("Topic briefings", below) |

`list-reports`, `close-report`, `list-statements`, `publish-statement`, `decline-statement`, `update-statement` and
`withdraw-statement` are older names that still work; each first says, on standard error, what it is called now.

## Running the website

The website and its API are one service, `councils serve` (FastAPI, in `src/councils/api/`). It serves the built
pages from `web/dist`, reads the same data folder as the update, and keeps its own small database,
`data/state.db` ("The state database", below). When the update changes the data, the service notices within a
request or two.

On the server it runs in a container behind the charity's shared front door ([`DEPLOY.md`](DEPLOY.md)).
`--behind-proxy` takes each visitor's address from `X-Forwarded-For`, which the front door sets from Cloudflare's
header; the container's port is reachable only over the server's Docker networks. The address is turned at once
into a daily visitor code and never stored, and requests are not logged. The code is kept on that day's spending
rows only, to count a visitor's briefings. After its day, a spending row keeps its day, model, token counts and
cost, and nothing that says who it was for or at what time.

Measurement for Google Ad Grants is built and off (decision 36): `[ads]` in `config/settings.toml`, or
`COUNCILS_ADS_MEASUREMENT` and `COUNCILS_ADS_TAG` in `deploy/.env`. What the owner does to turn it on, in order, is in
[`DEPLOY.md`](DEPLOY.md), "Measurement".

### Share cards of saved briefings

A saved briefing with a written answer has its own link preview, `/b/<id>/card.png` (decision 34): drawn the first
time it is asked for, with no AI, by `src/councils/cards.py`, and kept as `data/cards/<id>.v<card version>.r<rules
version>.png` (about 60 KB each). A card is never drawn for a briefing that is missing, withdrawn, hidden while a
concern is decided, or has no written answer, and an existing card is not served for one. The folder holds nothing
that is not in the saved briefing itself and is not backed up: deleting it (`docker compose exec app rm -rf
/data/cards`) loses nothing, and each card is drawn again when next asked for. A change to what a card shows raises
`CARD_VERSION`, so cards are drawn afresh; the old files can then be deleted the same way. A topic's page has its
own card too, `/topics/<slug>/card.png`, titled with the topic's question and kept as `data/cards/topic-<slug>-<id>…`;
when a new week's briefing's card is drawn, the topic's older cards are deleted.

### Topic briefings

Ten standing questions in `config/topics.toml`, each with a page at `/topics/<slug>` holding its latest briefing,
written afresh every week (decision 35). `councils-topics.timer` runs `councils topics refresh` every Sunday at 21:43
UTC. It writes each topic whose briefing is six days old or more (or never written), through the same pipeline and
checks as a reader's briefing, and keeps each as a saved briefing at its own address. It does not take the server's
update lock: it writes only saved briefings, as the site does all day, and reads the search index.

What it does with each topic is printed, one line each, and the last line says how many were written and what they
cost. A briefing that fails, or a search that finds no records, leaves the topic's last good briefing in place; two
failures in one run stop it. A briefing with text with no source that names a person or gives a vote tally is not
published (decision 64): the topic is written once more in the same run, told which
passages those were (decision 90), and judged by the same rule (decision 88).
If the second passes it is published, the topic has not failed, and its line says "written at the second attempt"
and what held the first back. If not, the last good briefing stays, the topic counts as failed, and its line gives
both reasons, or the limit that stopped it being written again. A topic whose search finds exactly the passages its
current briefing used is not written again. The command exits 1, and the alert email is sent, when a topic failed or
the run stopped early: at the site's daily or monthly spending cap (it asks before each topic, and before writing
one again, counting the briefing about to be written at `[usage] briefing_estimate_usd`), or at the run's own limit,
`[topics] max_run_usd` ($2). Each briefing costs about 7 cents, so a week's ten cost about 70 cents (about 55p), and
each written again about 7 cents more, recorded in the spending record as kind `topic` and counted in the weekly
report's spending.

```bash
docker compose run --rm --no-deps -T app councils topics list        # each topic, its current briefing, the last run
docker compose run --rm --no-deps -T app councils topics refresh     # write those that are due, now
docker compose run --rm --no-deps -T app councils topics refresh --only adult-social-care --force   # one, again
systemctl list-timers councils-topics.timer                          # when it runs next
journalctl -u councils-topics.service -n 50                          # the last run's output
```

On a new server, or the first time this is deployed, no topic has a briefing yet: their pages say so, are kept out of
search engines and the sitemap, and the home page lists none. Run `councils topics refresh` once by hand (about ten
minutes) rather than wait for Sunday.

A topic briefing is a saved briefing, so the usual commands apply to it: `councils withdraw <id>` takes it down (the
topic's page then shows the week before's, or none), and `councils hide /b/<id>` hides it while a concern is decided
(the topic's page then shows the note in its place and leaves search engines). The page links to each week's
briefing at its own address.

To add a topic, add an entry to `config/topics.toml` (its slug, title, question, description and search; the
comments at the top of the file say what each is), with a line in decision 35 saying why, keep its question in the
form the others take ("What have councils discussed and decided about … over the past twelve months?",
`tests/test_topics.py` checks it), deploy, and run `councils topics refresh --only <slug>`. Never change a published
topic's slug: links and search engines know its page by it. To retire one, remove its entry: its page then answers
404, and its briefings stay at their own addresses.

### Costs and limits

Costs and limits are in `config/settings.toml`, `[usage]`. Each new briefing counts against a visitor's daily
allowance (`per_visitor_daily_questions`) and the site's daily and monthly caps (`daily_spend_cap_usd`,
`monthly_spend_cap_usd`). While a briefing is being written it counts at an estimate (`briefing_estimate_usd`),
and only a few are written at once (`briefings_at_once`, `briefings_at_once_per_visitor`), so a burst of questions
can't all pass the daily cap before any is counted. Over a limit, readers still get the sources, which cost
nothing. A visitor may have 8 briefings written a day. A question the model reading it finds plainly not about
anything councils discuss, decide or vote on (a request for a poem, say) is answered "No records found." without a
search or a briefing, so it costs only that reading. With "Sources only" chosen, no briefing is written, but the model still reads the question (a fraction of
a penny) while the caps allow; after that, built-in rules read it. An identical question is answered from the cache
for up to a week, or until the data changes.

Spending for the last 14 days:

```bash
docker compose run --rm -T app python -c "import sqlite3; [print(*r) for r in sqlite3.connect('/data/state.db').execute(
  'select substr(at, 1, 10) as day, round(sum(cost_usd), 2) from wts_spending group by day order by day desc limit 14')]"
```

Each model the site calls has its own table of prices (`[usage.models."…"]`): the one that writes briefings
(`[answer] model`) and the one that reads questions (`query_parse_model`). The site will not start if either has no
prices, and says which is missing, because a model costed at another's prices would undercount spending.

To try another model on the server without changing the repository, put its name and its prices in
`/data/settings.local.toml`. A table there adds to the repository's, so only the new model's is needed:

```toml
[answer]
model = "the-new-model"

[usage.models."the-new-model"]
price_input_per_mtok = 0.0        # from the provider's price list, US dollars per million tokens
price_output_per_mtok = 0.0
price_cache_read_per_mtok = 0.0
```

Then restart with `docker compose up -d app`. If the table is missing, the site does not start and `docker compose
logs app` says "no price for the-new-model".

### Reports and the corrections log

Reports come in through the site's form on five routes (decisions 22, 45 and 56): `error` ("An error"), `unfair`
("An unfair description"), `takedown` ("Remove a private person's details", from someone who isn't a councillor: deal
with these first), `data-protection` ("A complaint about how we handle your information") and `other` ("Something
else"). Reply within 5 working days and decide within 20, and log the decision and its reasons for the trustees.

A report of the kind `data-protection` is a complaint about how the site handles someone's information, and the law
gives it a timetable of its own (Data Protection Act 2018, section 164A): acknowledge it within 30 days of the day
it arrived, keep the person told of progress, and tell them the outcome. `councils reports list` says so under it.
The site's check answer counts the open ones (`waiting.complaints`), and the email that says a new report is waiting
names it as a complaint (Where MPs Stand's `deploy/waiting-alert.sh`, which reads every site on the server). Enter it
in the charity's complaints and requests log, and follow the charity's
`policies/data-protection/complaints-and-requests.md`. Closing the report deletes its contact address, so reply
first.

```bash
docker compose run --rm -T app councils reports list           # open reports, takedown requests first (--all for every one)
docker compose run --rm -T app councils reports close 12 --note "Checked against the minutes: the party was wrong."   # private note
docker compose run --rm -T app councils reports close 12 --public-note "A councillor's party on the date was wrong. It is put right."
docker compose run --rm -T app councils reports close 13 --outcome dismissed --note "The page matches the minutes."
docker compose run --rm -T app councils withdraw <id> --reason "It named the wrong council."
docker compose run --rm -T app councils waiting                # what is waiting, and for how long
```

Closing a report deletes the reporter's email address. Withdrawing a saved briefing (the `<id>` in its address,
`/b/<id>`) keeps it in the database, but its address then says it has been withdrawn, with the reason. Some
briefings saved before 16 November 2026 have an id that begins with "-", which the command line would read as an
option; write `--` before such an id, after the options:

```bash
docker compose run --rm -T app councils withdraw --reason "It named the wrong council." -- -vPeHLp1u54
```

The corrections log is public, on the corrections page (`/corrections#log`) and at `/api/corrections`: every
withdrawn briefing with its reason, and every report closed with `--public-note`, newest first. So write reasons and
public notes for the public: say what was wrong and what was done, and name neither the reporter nor anyone who
isn't a councillor. The log never shows a withdrawn briefing's question, anything a reporter wrote, or which page a
report was about, so say in the public note which council's page or which vote was put right where readers should
know. A report that needed no change needs no public note.

A withdrawal that was not a correction, such as a briefing written as a test before launch, can be left off the
log on the owner's say-so: add it to `config/corrections.toml`, by its id (or by the day it was withdrawn and its
reason, word for word), with why it is left off, and deploy. Nothing on the server needs changing. It stays
withdrawn: its address still says so, with the reason. The test briefing withdrawn on 18 November 2026 ("Written as
a test during a pre-launch check; not a reader's question.") is left off so (decision 51).

A report or statement that nobody decides lapses after three months: the report's contact address is deleted, and
the statement is declined with the reason "No decision was made in time; please send it again." `councils waiting`
and the family's nightly check say how long the oldest has waited, and `councils would-lapse` lists what the next
tidy would lapse, without changing anything.

### Statements under the right of reply

Statements (decision 22) arrive as waiting, from the form at `/corrections?kind=statement`. Before publishing one,
confirm who sent it: write to its address, which should be the councillor's or council's own (one the council
publishes) or the party group's. Check it against the rules on `/named` (150 words, about the item, nothing
defamatory or abusive, nothing about a private individual or another person's conduct, no appeals for votes, money
or support, and no campaigning in an election period). Publish it as written or decline it with reasons. Never edit
it, except to take out something the rules don't allow, with the author's agreement.

```bash
docker compose run --rm -T app councils statements list          # waiting and published, newest first (--all for every one)
docker compose run --rm -T app councils statements publish 3 --checked "Reply from the councillor's address on the council's website, 14 November."
docker compose run --rm -T app councils statements publish 4 --checked "..." --council barnsley   # one about a briefing: on Barnsley's page too
docker compose run --rm -T app councils statements decline 5 --reason "It is about another councillor's conduct."
docker compose run --rm -T app councils statements update 3 --text "The author's new wording, as sent."   # or --text-file, --name, --role, --link
docker compose run --rm -T app councils statements withdraw 3    # at the author's request
docker compose run --rm -T app councils statements remove 3 --reason "It breaks the rules: it appeals for votes."
docker compose run --rm -T app councils statements log 3         # everything decided about it, and when
```

`--checked` is a few words on how the sender was confirmed. It is kept in the statement's log, which only the owner
can read. Don't put the sender's email address in it: a note that holds an address is refused. A statement whose
page has gone, or is hidden, can't be published until the page is shown again. Change or withdraw a statement only
on a request confirmed from its author's address. A statement the site takes down for breaking the rules is
removed, and the reason is given to its author; it is not in the corrections log. A reports or statements command
that changes nothing (no such number, or already dealt with) says so and exits 1.

A statement's address is kept while it is waiting or shown, and deleted three months after it is withdrawn,
declined or removed, as the privacy notice says. Statements are never given to the AI model or put in the search
index, and search engines are told not to quote them.

### Hiding a page

Where a concern looks well founded and may take time to decide, the page can be hidden meanwhile, with a note
(impartiality policy, section 7.3):

```bash
docker compose run --rm -T app councils hide /votes/E08000016:5021:71234:0 --note "We are checking a report that the sides of this vote were read the wrong way round."
docker compose run --rm -T app councils hidden                 # what is hidden now, longest first
docker compose run --rm -T app councils unhide /votes/E08000016:5021:71234:0
```

The address is the page's, as a reader would copy it (a full address or a path). Readers see "This page is hidden
while a concern about it is decided." and the note, so write the note for them. Hiding and showing again take
effect at once. Three kinds of page can be hidden:

| What is hidden | What a reader sees | What it is left out of meanwhile |
|---|---|---|
| A named vote (`/votes/…`) | The note in place of its page | Its council's list of named votes and the sitemap. The vote is not given as a source of briefings, though the minutes it comes from still are |
| A council's or strategic authority's page (`/councils/…`) | The note in place of its page and each of its named votes' pages | The list of councils and the sitemap. Its minutes are left out of search, and so of every briefing written meanwhile |
| A saved briefing (`/b/…`) | The note in place of the briefing | The answer cache: someone who asks the same question gets a briefing written afresh |

Statements beside a hidden page are hidden with it. A saved briefing that has a hidden council's minutes or a
hidden vote among its sources shows that page's note in its place until the page is shown again. A hidden council
is still named, with a link that leads to the note, on the pages of strategic authorities it belongs to, and it
still counts in the totals. Hiding is not withdrawal: a withdrawn briefing stays withdrawn. `councils waiting`
counts what is hidden, so nothing is left hidden by oversight.

### A named vote read wrongly: caution or hide

Check the vote against the minutes it links to, then (docs/DECISIONS.md, 81):

- **Slightly wrong: caution it.** A count one off the minutes' own total, or one name split in two or two run
  together. Its page shows a warning in place of its names and counts, which readers can click through, with a link
  to the minutes; lists mark it "may be misread". The warning is the same for every vote: nothing says what is wrong
  with this one, so the note is for you alone.
- **Beyond saving: hide it.** Sides swapped, columns misread, or most of the names missing. `councils hide` still
  needs a note, and readers see it. While the site isn't widely announced a general one is fine: "Hidden while we
  check it against the council's minutes."

```bash
docker compose run --rm -T app councils caution /votes/E08000016:5021:71234:0 /votes/E08000016:5021:71234:1 --note "one name split; report 41"
docker compose run --rm -T app councils cautions                # every cautioned vote, the longest cautioned first
docker compose run --rm -T app councils uncaution /votes/E08000016:5021:71234:0
docker compose run --rm -T app councils hide /votes/E08000016:5021:71240:0 --note "Hidden while we check it against the council's minutes."
```

Give all the votes in one command: each start of the container takes seconds. A vote is given by its address (a path or
a full address) or its id. A caution shows at once and is kept by the vote's id, so it outlives `councils parse` and
the nightly update. A vote the site has no page for now is cautioned all the same, with a warning, and `councils
cautions` says so; the caution applies again if a later parse brings the vote back. Once a parser fix reads a
cautioned vote as the minutes do, check it and run `councils uncaution`. A cautioned vote is still a source of
briefings, as before.

### After a parser fix

A change to how named votes are read (`parse/votes.py`) reaches the site when every council's stored minutes are
read again (`councils parse`, 20 to 30 minutes on the server, with no downloads). Votes known to be wrong are hidden first, and
are shown again only once they are read correctly and have been checked against the minutes. Votes that the reader
now leaves out are counted on the status page ("Named votes left out") and listed, with why, in the store's
`refused` table. For the fixes of 8 December 2026 (docs/DECISIONS.md, 68), on the server, in order:

```bash
cd /opt/wherecouncilsstand/deploy
# 1. hide the 321 votes known to be wrong (the research plan's K1), on the code as it is now
bash hide-2026-12-08.sh
docker compose run --rm -T app councils hidden > /opt/wherecouncilsstand/deploy/hidden-before.txt
# 2. deploy the fixes (once merged into main), and keep a copy of the votes as they are
bash /opt/wherecouncilsstand/deploy/update.sh
flock /var/lock/wheretheystand-update.lock docker compose run --rm -T app sh -c \
  'rm -rf /data/votes-before && cp -a /data/parquet/votes /data/votes-before'
# 3. read every council again
flock /var/lock/wheretheystand-update.lock docker compose run --rm -T app councils parse | tee /tmp/parse.jsonl
# 4. compare, and see what became of each hidden vote
docker compose run --rm --no-deps -T -v /opt/wherecouncilsstand/scripts:/app/scripts:ro \
  -v /opt/wherecouncilsstand/deploy:/deploy:ro app \
  python scripts/compare_votes.py /data/votes-before /data/parquet/votes --hidden /deploy/hidden-before.txt --list \
  > /tmp/compare-votes.txt
head -60 /tmp/compare-votes.txt
```

Each line of `/tmp/parse.jsonl` gives a council's named votes and how many were left out (`refused_votes`); a
council whose minutes can't be read stops the run with the error. The comparison gives the votes that are the same, changed,
new and gone, council by council; the reasons votes are left out now; and each hidden vote, with the command to show
it again where it now reads differently. Open each such vote's page (the admin sees a hidden page), check it against
the minutes it links to, and only then run its `councils unhide` line. A hidden vote that is read as before stays
hidden; one that is now left out has no page, and can stay hidden. For the fixes of 8 December 2026 this check is
done: `bash unhide-2026-12-08.sh` shows again the 149 votes that read correctly, and `bash hide-2026-12-08b.sh`
hides 37 live votes found wrong on the way; docs/research/unhide-check-2026-12.md lists the 36 left hidden and why.
Then:

```bash
docker compose run --rm -T app councils hidden      # what is still hidden
curl -s https://wherecouncilsstand.com/api/status | python3 -m json.tool | grep refused_votes
```

For the second set of fixes of 8 December 2026 (docs/DECISIONS.md, 73: casting votes, which of a motion and an
amendment was carried, titles in names, page printing in PDF minutes, Bristol's table) nothing needs hiding first:
no named councillor moves to a side the minutes don't give them. Do steps 2 to 4 above without `--hidden`, and
deploy the same day, since the correction goes with it. The comparison now also says how many votes have their
result read differently ("N votes with their result read differently"), with each pair of results, and `--list`
lists those votes; expect about 330, nearly all of them divisions in Scottish councils that now say "motion carried"
or "amendment carried", or no result where the minutes don't say which. Open a few, and every vote whose sides
changed, against the minutes.

For the third set (docs/DECISIONS.md, 75: page numbers, elections, brackets, tables, results and matching), nothing
needs hiding first either: every side that changed was checked against the minutes, and each change puts a named
councillor where the minutes do. Votes between nominees (elections) are now left out, so some live votes go,
counted on the status page. On the server, in order:

```bash
cd /opt/wherecouncilsstand/deploy
docker compose run --rm -T app councils hidden > /opt/wherecouncilsstand/deploy/hidden-before.txt
bash /opt/wherecouncilsstand/deploy/update.sh            # once the fixes are merged into main
flock /var/lock/wheretheystand-update.lock docker compose run --rm -T app sh -c \
  'rm -rf /data/votes-before && cp -a /data/parquet/votes /data/votes-before'
flock /var/lock/wheretheystand-update.lock docker compose run --rm -T app councils parse | tee /tmp/parse.jsonl
docker compose run --rm --no-deps -T -v /opt/wherecouncilsstand/scripts:/app/scripts:ro \
  -v /opt/wherecouncilsstand/deploy:/deploy:ro app \
  python scripts/compare_votes.py /data/votes-before /data/parquet/votes --hidden /deploy/hidden-before.txt --list \
  > /tmp/compare-votes.txt
head -60 /tmp/compare-votes.txt
```

Expect, from the same reading done on a development machine: about 150 votes with their sides changed (names
recovered, the Nuneaton abstainers moved off "against"), about 200 with a result where they had none, about 40
with no result where they had another question's, and some votes gone, nearly all elections (Portsmouth's of 17 May
2022, North Kesteven, Stoke-on-Trent, Isle of Wight, East Sussex, Warwickshire, North Tyneside). Then check, in the
comparison's list of hidden votes, that each vote in `unhide-2026-12-09.sh` reads as its comment there says (its
counts and result), and run it: `bash unhide-2026-12-09.sh` shows again the 36 that now read correctly. Votes
renumber where an election before them in the same item is now left out: Portsmouth's `4636:19122:0` is now the
vote on the Vice-Chair of the Licensing Committee (34 for, 6 abstaining), which reads correctly, and its other
hidden numbers are gone. A line whose vote doesn't read as its comment says is not run; tell the developer.

For the fourth set (docs/DECISIONS.md, 76 and 77: the votes the third set left out, surnames that are titles, and
their follow-ups), nothing needs hiding first. Every change puts a named councillor where the minutes do. Run the
same commands as the third set's, `--hidden` included, so hidden votes that now read differently are listed. Expect,
from the same reading done on a development machine:
- about 25 new votes (York 2, North Hertfordshire 1, Broxtowe 4, Guildford 7, Stratford-on-Avon 11);
- about 100 Pembrokeshire votes changed only in how Councillor Steve Alderman is written ("Steve" becomes "Steve
  Alderman", the same member on the same side);
- about as many votes left out on the status page as before, a few fewer: Darlington's 14 elections of 2025 are
  counted now, and the votes read again and the few that were not votes come off (152 became 149 on the
  development machine).

Attendance is not changed by `councils parse`. `councils parties` fills parties from the lists again, and can
only find a few more (a councillor written "S Alderman" or "J Baillie" where the record gives no party); running
it is optional.

docs/research/unhide-check-2026-12.md gives each of the 62 votes the third set's comparison gave as gone, and what
became of it. Column tables at councils whose minutes the development machine didn't hold were not read again
there, so open every other vote the comparison gives as changed or new against its minutes. Most likely are tables
that put an initial on a line of its own (Gravesham, Malvern Hills, Coventry and others, listed in that note). A
vote that doesn't read as the minutes do: hide it and tell the developer.

Eight of the votes read correctly now are still hidden from 8 December: York's 2 and Guildford's 6. Check in the
comparison's list of hidden votes that each reads as its comment in `unhide-2026-12-09b.sh` says, then run
`bash unhide-2026-12-09b.sh`.

For the fifth set (docs/DECISIONS.md, 79: names wrapped over lines, a table's own totals, columns with no heading,
notes in square brackets and votes written as words), the votes it was written for are already hidden: the 67 of
11 December (`hide-2026-12-11.sh` and `hide-2026-12-11b.sh`, run then as one-liners). On the server, in order:

```bash
cd /opt/wherecouncilsstand/deploy
docker compose run --rm -T app councils hidden > /opt/wherecouncilsstand/deploy/hidden-before.txt
bash /opt/wherecouncilsstand/deploy/update.sh            # once the fixes are merged into main
flock /var/lock/wheretheystand-update.lock docker compose run --rm -T app sh -c \
  'rm -rf /data/votes-before && cp -a /data/parquet/votes /data/votes-before'
flock /var/lock/wheretheystand-update.lock docker compose run --rm -T app councils parse | tee /tmp/parse.jsonl
docker compose run --rm --no-deps -T -v /opt/wherecouncilsstand/scripts:/app/scripts:ro \
  -v /opt/wherecouncilsstand/deploy:/deploy:ro app \
  python scripts/compare_votes.py /data/votes-before /data/parquet/votes --hidden /deploy/hidden-before.txt --list \
  > /tmp/compare-votes.txt
head -60 /tmp/compare-votes.txt
```

Expect, from the same reading done on a development machine:
- the hidden votes of York, Broxtowe, King's Lynn and West Norfolk and Pembrokeshire changed, each to the counts in
  its comment in `unhide-2026-12-12.sh`;
- 7 hidden votes gone (York's 12808:62018 four, 11122:54701:3 and 12628:58216:2, and King's Lynn's 3854:22782:1);
- a few live votes gone: York's 11122:54701:0, 12628:58216:0 and 13092:58940:0, Broxtowe's 298:3084:1 and Dundee's
  2-20260302:minutes:1, each wrong on the site;
- more votes left out on the status page, under the new reasons about tables' totals, columns and headings.

Coventry's and Ipswich's sites refuse the development machine, so their votes were not read there. Open each of
their votes that the comparison gives as changed, new or gone against its minutes. A Coventry table that runs a side
on into a column with no heading is now left out, unless its totals confirm the names. Ipswich's 2035:13287:0 should
no longer have "Total" among those for (30 for, where 31 were shown). Hidden votes of theirs that read as the
minutes give them can be shown again with their own `councils unhide` lines. Then check in the comparison's list of
hidden votes that each vote in `unhide-2026-12-12.sh` reads as its comment says, and run `bash unhide-2026-12-12.sh`
(38 votes).

The fifth set also changes how `vote_tables` are made (a heading over two columns is set over both), and that
reaches the store only at the next nightly update, which reads each council's meetings again from the cache and
reads the votes of those whose stored tables change. So, after this comparison is checked and before that update,
keep a second copy, and compare again after it:

```bash
flock /var/lock/wheretheystand-update.lock docker compose run --rm -T app sh -c \
  'rm -rf /data/votes-before-tables && cp -a /data/parquet/votes /data/votes-before-tables'
# after the next nightly update:
docker compose run --rm --no-deps -T -v /opt/wherecouncilsstand/scripts:/app/scripts:ro \
  -v /opt/wherecouncilsstand/deploy:/deploy:ro app \
  python scripts/compare_votes.py /data/votes-before-tables /data/parquet/votes --list > /tmp/compare-tables.txt
```

Expect Broxtowe's 298:3084:1 back as 22, 17, 1 and Coventry's 13534:46061:0 back with "For" over both its columns,
besides the night's new meetings. Every other vote that changes there changed because of the headings over two
columns. That was checked only on the 62 pages of minutes the development machine holds, so open each such vote
against its minutes, and hide it if it doesn't read as they do.

The dated corrections for the fixes are in `config/corrections.toml` and are on the corrections log once deployed; a
later parser fix that changes what the site said about named councillors gets one of its own. To go back to the
votes as they were, with the update lock held, copy `/data/votes-before` over `/data/parquet/votes`.

### The Ombudsman's figures

Each English council's page gives the Local Government and Social Care Ombudsman's figures for it (decision 72),
from `data_static/ombudsman.csv`, which is kept with the code. Once a year, when the Ombudsman publishes its annual
review of local government complaints (usually in the summer), build it again on a development machine, look at the
difference and commit it; the site shows it from the next deploy:

```bash
uv run python scripts/ombudsman.py           # about a minute: two spreadsheets a year, a second apart
git diff --stat data_static/ombudsman.csv    # a new year's rows, and no others changed
uv run pytest tests/test_ombudsman.py
```

The script writes nothing if a council's name no longer matches the registry (a council renamed or created): it
names the council, which goes in its `ALIASES`.

### Removing a name the rules missed

Names of people who aren't councillors are removed by rules (`src/councils/parse/redact.py`), and the rules miss
some. When a takedown request names one still shown, or you find one, put it on the suppression list:

```bash
docker compose run --rm -T app councils suppress add "North Somerset" "Lucy Bexley" --note "takedown request 41"
docker compose run --rm -T app councils suppress add E07000216 "Steve Darby" --item E07000216:1234:5678   # in one item only
docker compose run --rm -T app councils suppress list
docker compose run --rm -T app councils index E06000024        # then take it out of the search index (that council only)
```

The council is its GSS code or a unique part of its name. Write the name or phrase as the minutes do (case, spacing
and the kind of apostrophe don't matter; only whole words match). `--item` limits the entry to one agenda item, or
to one meeting: `councils search` shows each passage's item id, and a named vote's id without its last part is its
item's. `--note` is for you and is never shown.

The entry applies at once, without a restart, wherever the minutes are shown or given to the model: the sources of
new briefings, the pages of named votes, and saved and cached briefings (each match becomes "[name removed]"). The
command also rewrites the copies of saved and cached briefings kept in the state database the same way, with the
reader's question and the search plan (for the councils each briefing was written from), and the question in the
record of briefings, and says how many it changed; the privacy notice says a name is removed from saved briefings.
Copies in backups go as the backups age out, within two months. The council's minutes as the site stores them
(`/data/parquet`, `/data/raw`) keep the words, as the council's own record does, but they are never shown or given to
the model from there. The search index still holds the words, so the name can still be searched for and can still
bring up the passage, until the council is indexed again with `councils index <council>`, which the command reminds
you of. Run it the same day.
If an update is running, it waits for it to finish ("Scheduling and alerts"), so leave it running.

The list is `/data/suppress.csv` on the server, beside `settings.local.toml`. It is never committed: the repository
is public, and the list is a list of people's names. It is not in the nightly backup of the state database either,
so copy it off the server when you add to it (`scp`), or keep the takedown requests' notes so it can be written
again. Edit it by hand only to remove an entry; the columns are `council,item,text,added,note`.

A name in an agenda item's title is removed like one in its minutes. Declarations of interest are cut down to who
declared, the item and the kind of interest wherever the minutes are searched, shown or given to the model; the
reasons stay only in the store (`declarations` table) and in the council's own minutes.

## Briefing statistics

For every question the site keeps one row in the record of briefings: how it ended (a briefing written, replayed
from the cache, no records, sources only, a limit reached, an error), how long each step took, what it cost, what
the checks found, how the sources were spread across groups, and which settings it ran with. No row says who asked,
and each row keeps only the hour it was asked in. The question is kept only where a briefing was written,
replayed, found no records or failed. A failed briefing's question is removed after 90 days, and every row after
13 months.

```bash
docker compose run --rm -T app councils stats --since 7d       # or 24h, 4w, a date; --json for the figures
docker compose run --rm -T app councils stats --themes         # also group readers' questions by meaning (slower)
docker compose run --rm -T app councils stats --check          # only what is over its threshold; exits 1 if anything is
```

Each figure is shown beside the same figure for the four weeks before. Questions are grouped into themes with the
site's own embedding model, so no question leaves the server. `[embedding] theme_similarity` sets how alike two
questions must be to share a theme (0.8, not yet tried on real questions: lower it if themes are too many and
small, raise it if unrelated questions are grouped).

The weekly report is written every Monday at 06:23 UTC (`councils-weekly-report.timer`) to `/data/reports/`, as a
page (`2026-W46.md`) and as JSON:

```bash
docker compose run --rm -T app cat /data/reports/2026-W46.md
docker compose run --rm -T app councils weekly-report --week 2026-W45      # write an earlier week's again
```

The report ends with the site's coverage, as the councils page rates it on the day the report is written: how many
bodies' records are read fully, partly and not yet (councils and strategic authorities together, and each alone),
and the bodies whose rating has changed since the report before, each with its old and new rating and its reasons
now. The command's last line gives the totals (the figures here are made up):

```
Coverage: 251 bodies read fully, 38 partly, 113 not yet; 2 ratings changed since 2026-W47.
```

Each report's JSON keeps every body's rating under `coverage`, which is what the next report compares with, and it is
deleted with the report after 13 months. The ratings are the day's, not the week's. So an earlier week written again
with `--week` keeps the coverage it had, and a report first written before 29 November 2026 says that none was
recorded. A change of rating never makes the report fail. To see why a body is rated "Partial" for its minutes, run
`councils gaps` ("Why meetings have no minutes", above).

Alert thresholds are in `[alerts]` in `config/settings.toml` and start empty, so nothing alerts on a guessed
number. The first weekly reports propose thresholds from their figures. Once there are a few weeks of figures, set
the ones wanted in `[alerts]` (in the repository, or in `/data/settings.local.toml` on the server):
`p95_full_briefing_ms`, `error_rate`, `check_failure_rate` and `daily_cost_usd` (`not_useful_rate` also exists,
but this site has no "useful or not" buttons). The weekly report then saves itself and fails when a figure is over
its threshold, which sends the alert email. An unknown name in `[alerts]` stops the report with a message.

`councils propose-questions --since 7d` writes a file to `/data/proposed-questions/` with questions from the period
that found no records or whose briefings the checks flagged most, in the shape of `eval/questions.toml`. It never
proposes the question of a briefing that was withdrawn, corrected, reported or hidden, or written from a hidden
council or vote. Read the file, take out anything personal, copy what is worth keeping into `eval/questions.toml` by
hand ([`EVALUATION.md`](EVALUATION.md)), and delete the file: it quotes readers' questions. The nightly tidy deletes
it anyway once its oldest question could be 13 months old.

The structured log of briefings, `/data/logs/briefings.jsonl`, has one line for each step a briefing reached and
one for how it ended: the record's id, the step, a time in milliseconds and, for a failure, the kind of error. It
never holds a question, an address or a visitor's code. It is kept for 14 days and about 48 MB at most (`[logs]`).
To follow a failed briefing, find its id in `councils stats --json` and look for it in the log.

## Deletion schedule

`councils tidy` runs every night after the backup (`councils-backup.service`, whether or not the backup worked).
It prints a line for each thing it does, in this order:

1. rows of the record of briefings older than 13 months, and the question of failed briefings older than 90
   days; weekly report files older than 13 months, and any file of proposed test questions that could hold a
   question that old;
2. visitors' codes on spending rows from before today, with the time of day of each row (the spending itself is
   kept, by its day);
3. every secret for visitors' codes but today's, and cached answers older than `[usage] answer_cache_hours` (a
   week);
4. the copy of the database made at the move onto wts-core, once it is 60 days old, and any copy left unfinished
   for more than a day;
5. statements' confirming addresses three months after a statement was withdrawn, declined or removed, and
   reports and statements nobody decided in three months;
6. what was written in a report closed more than six years ago, with the owner's private note and the page or
   briefing it was about; its day, its kind and any public note stay, since the corrections log is made of them
   (decision 60);
7. anything a restore from a backup brought back is erased again, and the day's erasures are noted in the record
   of erasures ("Putting a backup back", below): its line is "Nothing erased had come back: no restore to make
   good.", or what it erased again, and how many erasures were newly noted in `erased.jsonl`;
8. until 1 February 2027, the same deletions in the tables the site kept before wts-core; on that day it drops those
   tables ("The move onto wts-core, and going back", below);
9. last, it writes the database out afresh, so that nothing deleted is left in the file's unused space, where
   SQLite would otherwise keep it and every backup would copy it.

If the site was using the file at that moment, the last line says the database was not written out afresh, and it
is tried again the next night. On the second night running the command fails, and the alert email is sent. Any
other failure also fails the backup's unit and sends the alert.

`councils backup` does the deletions of steps 2 and 3 before it copies the database, so a night's backup holds
nothing of the day before that the live file doesn't. It does hold the current day's rows so far, but with no
visitors' codes and no visitor secret (wts-core 0.3.2), for as long as that backup is kept.

## The state database

`data/state.db` is the one thing that can't be rebuilt. It is kept by the shared package, wts-core, in tables whose
names start `wts_`: `wts_spending` (each model call's cost), `wts_answer_cache`, `wts_briefings` (saved
briefings), `wts_briefing_log` (the record of each briefing), `wts_reports`, `wts_statements` and
`wts_statement_log`, `wts_hidden`, and `wts_schema` (which changes to the tables have been made). Three tables are
the site's own: `topic_versions`, which saved briefing is each topic's current one (decision 35), `topic_checks`, what
the last weekly run did with each topic, and `cautions`, the named votes shown behind a health warning (decision 81).

It is backed up every night ([`DEPLOY.md`](DEPLOY.md), "Backups").

### Putting a backup back

```bash
docker compose stop app
docker compose run --rm -T app councils restore /backups/councils-state-2026-11-20.sqlite.gz
docker compose up -d app
```

A backup no longer in `backups/` can be downloaded from the B2 bucket first. The backup is checked before anything
is replaced (that it opens, is this site's, and has the tables), and the database it replaces is kept beside it,
as `/data/state.db.before-restore`. That copy holds what the site had deleted, so delete it once the restored site
is right (`docker compose run --rm -T app sh -c 'rm -f /data/state.db.before-restore*'`). While it is there,
another restore is refused, so the only copy of what the first restore replaced is never overwritten.

A restore must not bring back what was erased after the backup was made: the contact address of a report closed
since, a statement withdrawn, declined or removed since (and its confirming address), a briefing withdrawn since,
and a name put on the suppression list since, in the stored copies of saved and cached briefings. The site keeps a
record of erasures for this, `erased.jsonl`, beside the database in the data folder: numbers and times only, never
a name or an address (`src/councils/erased.py`, the module every site on the server keeps). The suppression list
is its own record: it is a file beside the database, which a restore leaves as it is. The restore command brings
the record up to date from the database it is about to replace, and the site erases again whatever the record
names, and rewrites the stored briefings without what is on the suppression list, when it starts
(`src/councils/restored.py`). So the three commands above are enough. To do it at once and see what was put back:

```bash
docker compose run --rm -T app councils reapply-erased
```

It says, for example, "Erased again after a restore: 1 report contact address(es) deleted, 1 statement(s) ended,
1 briefing(s) withdrawn. 2 stored briefings rewritten without what is on the suppression list." The nightly tidy
does the same and notes the day's erasures. Then:

- A report whose address was deleted again is open again, as it was in the backup: close it again
  (`councils reports list`).
- What is deleted by its age (a visitor's code, a failed question, an old address, the same in the site's old
  tables) is deleted by the next `councils tidy`; run it straight after a restore rather than wait for the night.
- Anything hidden while a concern was decided after the backup was made is shown again, and anything shown again
  since is hidden again: check `councils hidden`, `councils reports list` and the charity's complaints and requests
  log, and put it right by hand. Hiding is not recorded, because it erases nothing.
- A statement published, or a report's public note written, after the backup was made is not in it: publish or
  close again from the charity's log.
- The search index and the minutes are not in the backup and are not changed by a restore. A name on the
  suppression list stays out of the index only if the council was indexed again after it was added
  ("Removing a name the rules missed", above).
- The record and the suppression list are on the server only. After losing the server and its data folder there
  is neither: write the suppression list again from the takedown requests' notes, go through the charity's
  complaints and requests log for the two months before, and do again by hand what each entry says was deleted,
  withdrawn or removed.

`councils restore` refuses a backup made before the move onto wts-core, which has only the old tables. Put one back
by hand, and the import ("The move onto wts-core, and going back", below) runs again when the site starts. A
backup from before 12 November 2026 has no statements table; everything else in it comes across.

```bash
docker compose stop app
gunzip -c backups/councils-state-2026-11-10.sqlite.gz > /tmp/state.db
docker compose run --rm -T -v /tmp/state.db:/restore.db app sh -c 'cp /data/state.db /data/state.replaced.db && cp /restore.db /data/state.db'
docker compose up -d app
```

Put back by hand, the record of erasures is not brought up to date first (only `councils restore` and
`councils backup` do that): run `docker compose run --rm -T app councils tidy` on the live database before
replacing it, so the record holds what it had erased, and `councils reapply-erased` after. A backup that old was
made before most of what the record could name.

## The move onto wts-core, and going back

Until November 2026 the site kept its state database in tables of its own (`usage`, `questions`, `answer_cache`,
`briefings`, `reports`, `statements`, `kv`). The code that runs on wts-core copied them into the `wts_` tables
once, the first time it opened the database, after copying the database as it stood to
`/data/state.pre-wts-core.<date>.db` (deleted by the nightly tidy after 60 days). The old tables are left in place
so that the move can be undone. Each night `councils tidy` deletes from them whatever the new tables no longer
hold, and on 1 February 2027 it drops them. Nothing else reads them. After that date, this section matters only for
putting back a backup made before the move ("Putting a backup back", above).

### Going back, and coming forward again

Until 1 February 2027 the site can go back to the code from before the move. That code is no longer in this
repository: it is in the private archived repository `rj-mitchell/wherecouncilsstand_old`, at the last commit
before the move, titled "Why use this rather than a chatbot? (wts-core phase 1b) (#50)". Always run the undo
script first, while the new code is still checked out, because the old code doesn't have it:

```bash
cd /opt/wherecouncilsstand/deploy
docker compose stop app
docker compose run --rm --no-deps -T app python -c "import sqlite3, sys; con = sqlite3.connect('/data/state.db'); con.executescript(sys.stdin.read())" < undo-wts-core.sql
git -C /opt/wherecouncilsstand fetch https://github.com/rj-mitchell/wherecouncilsstand_old main:refs/remotes/archive/main
git -C /opt/wherecouncilsstand checkout "$(git -C /opt/wherecouncilsstand log archive/main -1 --format=%H \
  --fixed-strings --grep='Why use this rather than a chatbot? (wts-core phase 1b) (#50)')"
docker compose up -d --build
# the old code has no tidy and no weekly report: install its own backup unit, and stop the weekly report
cp councils-backup.service /etc/systemd/system/ && systemctl daemon-reload
systemctl disable --now councils-weekly-report.timer
```

`deploy/undo-wts-core.sql` writes the old tables again from the new ones, in one transaction, then empties the
new tables' copies of those rows and removes the import's mark. The old code then has everything, and can run for
as long as needed. What it can't hold is folded in or left behind, as the script's header says: a hidden page is
shown again, how a report ended is not kept, and what the new code has deleted stays deleted (spending of earlier
days comes back exact, but with no visitor's code). The script runs only once, and only on a database that has
been moved.

To come forward again, check out the current code and deploy it as usual. The new code makes the move afresh from
the old tables, with whatever the old code took in meanwhile, and counts nothing twice:

```bash
git -C /opt/wherecouncilsstand checkout main
bash /opt/wherecouncilsstand/deploy/update.sh
```

Run no `councils` command by hand until the new site is up: whatever command first opens the database runs the
import, and anything the old site wrote after that would be left behind in the old tables. If the new site does not
start, `docker compose logs app` says why. A row the new tables could not take (`malformed JSON`, or `NOT NULL
constraint failed`) stops the import with nothing half copied. Mend the row, then start the site again, for
example:

```bash
docker compose run --rm -T app python -c "import sqlite3; con = sqlite3.connect('/data/state.db'); con.execute(\"UPDATE statements SET log = '[]' WHERE id = 2\"); con.commit()"
docker compose up -d app
```

If the old code was started without the undo script, what it wrote went to the old tables only. The new code then
refuses to start and changes nothing; `docker compose logs app` shows "the site's old tables hold rows that are
newer than the import that copied them". With the new code checked out and the site stopped, run one of two
scripts the same way as the undo script above, then `docker compose up -d`:

- `deploy/redo-wts-core.sql` if the old code did run after the move. It forgets the move, so the next start brings
  everything in the old tables across, including what the old code wrote. It discards what the new code wrote
  between the move and the day the old code was started.
- `deploy/undo-wts-core.sql` if the old code never ran after the move (a false alarm, such as the server's clock
  being put back). It loses nothing then, but it would discard anything the old code wrote.

The new code cannot notice a row the old code wrote in the same second as the move, a row with no time (the old
`kv` and `questions` tables keep none), or a change to an existing row (a report closed, a statement decided).

From 1 February 2027 the old tables are gone, and both scripts refuse ("no such table") and change nothing. Going
back then means putting back a backup made before the move, while one is still kept (the off-site bucket keeps 60
nightly copies, about two months), with the old code from the archived repository.

## The search index and its embedding model

The index records which embedding model made its vectors (`data/index/wts_index.json`). If the model in
`[embedding]` is changed, the two models' vectors are never mixed: search by meaning is switched off (search by
words carries on), the nightly update says so in its summary (`meaning_search: off … Run councils embed --again`),
and nothing is embedded until this is run:

```bash
docker compose run --rm -T app councils embed --again              # discard every vector and mark everything to embed
docker compose run --rm -T app councils embed --max-minutes 240    # or leave it to the nightly update
```

## The family's nightly check

The charity's repository checks every Where They Stand site each night. For this site it asks `/api/health`,
`/api/status`, one real question, and `/api/check`, which answers only to the family's check token. To set it up,
put the same random value in `COUNCILS_CHECK_TOKEN` in `deploy/.env` and in `FAMILY_CHECK_TOKEN` in the charity
repository's Actions secrets, then run `bash deploy/update.sh`. Until then `/api/check` answers 404.

`/api/check` gives counts and ages only: reports and statements waiting and for how many working days, pages hidden,
the age of the newest backup and off-site copy, how the last day's briefings ended, and the newest weekly report's
totals. A question asked with the token is written afresh, never replayed, and kept apart from readers' in the
statistics.

## A newer wts-core

wts-core is installed as the wheel of a tagged release, named by its address in `pyproject.toml`, and CI calls
wts-core's shared workflows at the same tag (`.github/workflows/ci.yml`). To take a newer release, read its
`CHANGELOG.md` and `docs/UPGRADING.md`, then in one change: put the new version in `pyproject.toml` (twice in the
address), run `uv lock`, and put the same tag after every `rj-mitchell/wts-core/…@` in `ci.yml`.
`tests/test_dependencies.py` fails if the two differ, and the parity tests (`tests/test_parity.py`,
`tests/golden/`) fail if anything a reader sees has changed. Dependabot leaves both alone. A release that changes
what the model is sent, or how evidence is chosen, needs an evaluation run first ([`EVALUATION.md`](EVALUATION.md)).
