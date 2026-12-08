# Where Councils Stand

[![CI](https://github.com/rj-mitchell/wherecouncilsstand/actions/workflows/ci.yml/badge.svg)](https://github.com/rj-mitchell/wherecouncilsstand/actions/workflows/ci.yml)

[Where Councils Stand](https://wherecouncilsstand.com) lets you look up what councils across the UK have discussed,
decided and voted on, and check every point against the council's own minutes. It reads the minutes of full council
and cabinet, and of England's strategic authorities, every night, back to May 2018. Ask a question and you get a
short, balanced briefing written by AI from those minutes, with every point cited and every quotation checked word for
word against the record; or look up a council and see its named votes, with each councillor's party on the day. It is
free, has no cookies and needs no account. It is a project of [Where They Stand](https://wheretheystand.uk), which is
applying to register as a charity in England and Wales, and it is in beta: still being improved, and it says so on
every page ([decision 56](docs/DECISIONS.md#56-beta-a-real-example-better-latest-votes-and-reuse-the-owner-5-december-2026)).

Where Councils Stand is independent. It is not affiliated with or endorsed by any council, the Local Government
Association, Civica or Northgate.

## How it works

**Councils.** The registry (`data_static/councils.csv`) lists every principal council in the UK, England's 20
strategic authorities and Wales's four corporate joint committees, built from MHCLG's local-authority register,
mySociety's MapIt and Local Democracy UK. A council is read if its minutes are published through Modern.gov, CMIS or
CoINS, or (for four strategic authorities and five councils) on its own website.

**Reading.** A reader for each kind of meetings site (`src/councils/sources/`) fetches each council's meetings
politely, one request at a time and at least a second apart, and caches every response. The minutes are parsed into
meetings, attendance with each member's party on the date, named votes and declarations of interest
(`src/councils/parse/`). Names of people who aren't councillors are removed before anything is indexed or shown. The
record is stored as Parquet and queried with DuckDB, and split into passages for a LanceDB index with keyword and
vector search. [`docs/DATA.md`](docs/DATA.md) has the detail for each kind of site.

**Answering.** A question is read into filters (by built-in rules or the model), and evidence is retrieved and drawn
in turn from councils run by different parties (`src/councils/rank/`). The model writes a briefing from that evidence
only (`src/councils/rag/`), streamed to the page as it is written.

**Checking.** Before a briefing is shown, every citation is checked against the passage it cites, every quotation is
checked word for word against the minutes, and sentences that no source supports are flagged. If the minutes hold
nothing relevant, the site says "No records found" rather than writing anything. Named votes are read automatically,
and hand checks found about 1 vote in 100 with a councillor on the wrong side ([`docs/PILOT.md`](docs/PILOT.md)); a
set of hand-checked votes to measure that on every change is planned
([`docs/CHECKED-VOTES-PLAN.md`](docs/CHECKED-VOTES-PLAN.md)). The site's
[methodology page](https://wherecouncilsstand.com/methodology) says how all of this works, and what it gets wrong.

**Serving.** `councils serve` runs the web service (FastAPI) and serves the front end (React and Vite, in `web/`).
Every council, strategic authority and named vote has its own page, readable without JavaScript. Reports of mistakes
are stored and read by a person, councillors and councils can add a statement in their own words, and what is put
right is listed in a public corrections log. Much of the shared machinery (the state database, limits, the answer
cache, the checks on briefings, the model client and the index store) comes from
[wts-core](https://github.com/rj-mitchell/wts-core), the package the Where They Stand sites share.

## Run it locally

You need Python 3.12 with [uv](https://docs.astral.sh/uv/), and Node 22 for the front end. Reading scanned minutes
also needs the [Tesseract](https://github.com/tesseract-ocr/tesseract) program; without it everything else works, and
scanned documents are skipped.

To run the website on a small made-up record of three councils and a strategic authority:

```bash
uv sync
cd web && npm ci && npm run build && cd ..
uv run python scripts/fixture_site.py /tmp/councils-fixture
COUNCILS_DATA_DIR=/tmp/councils-fixture uv run councils serve    # http://127.0.0.1:8000
```

To load real data (written to `data/`):

```bash
uv run councils list --status ok          # councils whose meetings site answers
uv run councils ingest barnsley           # one council's meetings since May 2018
uv run councils parse barnsley            # its named votes and declarations
uv run councils index                     # keyword index of everything loaded
uv run councils embed --max-minutes 30    # vector search (local model; resumable)
uv run councils search "bin collections" --control NOC
uv run councils ask "What have Labour-run councils decided about bin collections since 2023?"
```

`councils --help` lists every command. Written briefings need an Anthropic API key in `COUNCILS_ANTHROPIC_API_KEY`
(or `ANTHROPIC_API_KEY`, or the file `data/anthropic_api_key`); without one, `ask` and the site show the evidence
only. Settings are in `config/settings.toml`.

## Test it

```bash
uv run ruff check
uv run pytest
cd web && npm run typecheck && npm test && npm run build
```

With the made-up site running, the accessibility check runs axe over every page at phone and desktop widths, in light
and dark modes (it needs `playwright` and `axe-core` installed where Node can find them):

```bash
node scripts/a11y.mjs http://127.0.0.1:8000
```

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs all of these, checks the family kit's copy, and builds
the Docker image. [`CONTRIBUTING.md`](CONTRIBUTING.md) has the conventions, and how the recorded output in
`tests/golden/` is changed.

## Documentation

[`docs/README.md`](docs/README.md) lists every document and who it is for. The main ones:

- [`docs/DECISIONS.md`](docs/DECISIONS.md): the product decisions, which take precedence over everything else.
- [`docs/DATA.md`](docs/DATA.md): data sources, and how each kind of meetings site is read.
- [`docs/DESIGN.md`](docs/DESIGN.md): the design, and how it uses the family kit.
- [`docs/DEPLOY.md`](docs/DEPLOY.md) and [`docs/OPERATIONS.md`](docs/OPERATIONS.md): installing and running the site
  on the charity's server.

## The Where They Stand family

Where Councils Stand shares its design, header, footer and favicon with its sister sites through the family kit,
copied into `web/public/family` from the charity's repository and not edited here; `tests/test_family.py` checks the
copy against the hash in its `VERSION` file. To update it, from a checkout of the charity's repository beside this
one:

```bash
node family/kit/sync.mjs --site councils --out ../wherecouncilsstand/web/public/family --privacy ../wherecouncilsstand/web/privacy
node family/kit/sync.mjs --site councils --out ../wherecouncilsstand/web/public/family --privacy ../wherecouncilsstand/web/privacy --check
```

`--privacy web/privacy` writes the parts of the privacy notice that every Where They Stand site shares, worded once
in the kit: "Data controller", the paragraph about Cloudflare, "Outside the UK", "Your rights", "Complaints" and,
under `measurement/`, the same for the notice used while measurement is on, with its section on measuring visits.
`web/privacy.html` and `web/privacy-measurement.html` include them when the pages are built
(`<!--#include privacy/rights-->`; `web/includes.ts`). The folder is beside the pages, not under `web/public`, so
the build copies none of it and the site serves none of it at an address of its own: the measurement version is a
draft until the charity is registered. It is not edited here either; `tests/test_privacy_blocks.py` checks it
against the hash in its own `VERSION` file ([decision 61](docs/DECISIONS.md#61-the-privacy-notices-shared-blocks-come-from-the-family-kit-the-privacy-plan-of-december-2026)).

Council pages link to Where Landlords Stand (`data_static/landlords_links.csv`, built by
`scripts/landlords_links.py`) and to the MPs whose seats overlap them on Where MPs Stand
(`data_static/council_constituencies.csv` and `data_static/mps.json`, built by `scripts/mp_links.py`, with the list
of MPs refreshed by the nightly update; decision 31), and each written briefing offers the same question on Where MPs
Stand.

## Data sources and licences

- Council registry: MHCLG's local-authority register (Open Government Licence), mySociety's MapIt, and Local
  Democracy UK (CC BY 4.0).
- Meetings, minutes, attendance and votes: each council's own meetings site. Minutes remain each council's
  copyright and are shown only as cited extracts linking to the council's record
  ([decision 10](docs/DECISIONS.md#10-reuse)).
- Party labels: Open Council Data's lists of councillors (public domain), used to interpret councils' own codes
  and, where a council's record gives no party, as the party for the year
  ([decision 37](docs/DECISIONS.md#37-party-from-open-council-data-where-the-record-gives-none)).
- Westminster constituencies overlapping each council: the ONS's "Ward to Westminster Parliamentary Constituency to
  Local Authority District to Upper Tier Local Authority (July 2024) Lookup in the UK". Source: Office for National
  Statistics licensed under the Open Government Licence v.3.0. The ONS asks lookups to carry that statement only (no
  Ordnance Survey notice).
- Each constituency's MP: Where MPs Stand's public list of current members.
- Complaints to the Local Government and Social Care Ombudsman, for each council in England: its annual review
  data, © Commission for Local Administration in England, reproduced accurately and without amendment under its
  terms (https://www.lgo.org.uk/copyright; [decision 72](docs/DECISIONS.md)).

Text written by the site, including briefings, and the data it publishes are licensed under CC BY 4.0
([the small print](https://wherecouncilsstand.com/small-print#reuse); [Use it](https://wherecouncilsstand.com/use-it)
says how to cite it). The name and mark are not covered by these licences.

## Licence

The code is licensed under the GNU Affero General Public License v3.0 only ([LICENSE](LICENSE)).

Made by [Rob Mitchell](https://wheretheystand.uk/about#rob-mitchell), for Where They Stand.
