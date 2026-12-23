"""The web service: questions answered as streamed briefings, search, council and vote pages, saved briefings, problem
reports and statements under the right of reply. Serves the built web pages (web/dist) too. Run with ``councils serve``.

The routes, the request bodies and the pages are this site's own. The flow of a briefing (the per-minute limit, the
answer cache, the daily limit and the spending caps, the briefings in progress, saving, the record of each
briefing) is the Where They Stand sites' shared package's (wts-core, ``wts_core.briefing``: its briefing desk), and
so are the rules of reports and the right of reply (``wts_core.replies``; src/councils/replies.py). The site is
public, so new briefings are limited per visitor and overall. Over a limit, the sources are still shown, which
costs nothing.
"""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
import re
import threading
import urllib.parse
from collections.abc import Callable, Hashable, Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from html import escape
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote, urlsplit

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationInfo, field_validator
from wts_core.briefing import (
    Ask,
    BriefingDesk,
    DeskParts,
    Event,
    Hooks,
    TooManyRequests,
    current_stages,
    desk_parts,
    sse,
)
from wts_core.cli import backup_ages, check_route, last_day_figures, latest_week_figures
from wts_core.observe import LOGGER, SqliteBriefingLog, json_logging
from wts_core.ports import SYSTEM_CLOCK, SYSTEM_RANDOM, Clock, Random
from wts_core.replies import Refused, Replies
from wts_core.settings import Messages, require
from wts_core.state import StateDB
from wts_core.usage import cache_key, visitor_code

from councils import cards, cautions, restored, scrub, suppress
from councils import replies as right_of_reply
from councils import state as state_database
from councils import topics as topic_briefings
from councils.api import find, measure, plaintext, topic_pages
from councils.api.crowd import Crowd, Places
from councils.api.data import Data
from councils.config import INSTRUCTIONS_VERSION, REPO_ROOT, SITE, Settings, load_settings
from councils.rag.checks import rechecked, shown
from councils.rag.pipeline import AskRequest, Pipeline, configuration, out_of_scope
from councils.rag.prompts import NO_WORD_FOUND
from councils.rag.query_parse import QueryPlan, parse_model, parse_offline
from councils.registry import REGION_NAMES, TYPE_NAMES

log = logging.getLogger(__name__)

# so that a proxy passes each event on as it is written
STREAM_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}

# How long browsers and Cloudflare may keep the family kit's files (web/public/family). Its style sheets keep fixed
# names, so every page asks for them with the kit's hash in the address (/family/family.css?v=<hash>, from the kit's
# VERSION file; web/vite.config.ts): asked for with the current hash, a style sheet is kept for a year, because a
# changed kit gives it a new address; without a hash, or with an old one, it is checked on every visit. The fonts keep
# their names when the kit changes, so they are kept for a week (docs/DECISIONS.md, 54).
FOREVER = "public, max-age=31536000, immutable"
A_WEEK = "public, max-age=604800"
KIT_HASH = re.compile(r"^sha256 ([0-9a-f]{12})", re.M)


class KitFiles(StaticFiles):
    """The family kit's files, with how long each may be kept (see FOREVER)."""

    def __init__(self, *, directory: Path, **kw: Any):
        super().__init__(directory=directory, **kw)
        version = directory / "VERSION"
        found = KIT_HASH.search(version.read_text(encoding="utf-8")) if version.is_file() else None
        self.kit_hash = found[1] if found else None

    def cache_control(self, path: str, scope: dict[str, Any]) -> str | None:
        if path.endswith(".css"):
            query = dict(p.split("=", 1) for p in scope.get("query_string", b"").decode().split("&") if "=" in p)
            return FOREVER if self.kit_hash and query.get("v") == self.kit_hash else "no-cache"
        if path.startswith("fonts/") and path.endswith(".woff2"):
            return A_WEEK
        return None

    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        if response.status_code in (200, 304) and (keep := self.cache_control(path, scope)):
            response.headers["Cache-Control"] = keep
        return response
# The pages the app fills in, and the 404 page: served only at their own addresses (or for an address that isn't
# there), never as pages of their own at /vote, /index.html ... And the measurement version of the privacy notice,
# served at /privacy only while measurement is on (decision 36), never at an address of its own.
TEMPLATES = {"index", "councils", "council", "vote", "topics", "topic", "404", measure.NOTICE}
# Pages that moved (kit 2.8.0; the owner, 5 December 2026; decision 57): Press is "Use it", and the terms and the
# accessibility statement are the sections of one page, "The small print". Each old address, with ".html" or a slash
# on the end, is sent, for good, to the new one, its query kept; a fragment the reader's link had is kept by the
# browser where the new address names none.
# The data page (the owner, 6 December 2026; decision 62) is at /data; Where MPs Stand's is at /developers, so that
# address is sent here too.
MOVED = {"press": "/use-it", "terms": "/small-print", "accessibility": "/small-print#accessibility",
         "developers": "/data"}


def moved(path: str, query: str) -> str | None:
    """The new address of a page that moved, with the request's query, or None."""
    to = MOVED.get(path.strip("/").removesuffix(".html"))
    if to is None:
        return None
    page, hash_, fragment = to.partition("#")
    return page + (f"?{query}" if query else "") + hash_ + fragment


# the most addresses one sitemap may hold (the sitemaps protocol allows 50,000)
SITEMAP_MAX = 45_000
# the named votes on the home page, newest first across every council, and the most from any one council or
# strategic authority (decision 32; the owner, 4 December 2026), which the list's sentence gives in words
# (api/plaintext.py, latest_votes_text)
LATEST_VOTES, LATEST_PER_COUNCIL = 20, 2
# the home page's title: the site's name, a colon and what it does (the family's glossary, "Home page title"; the
# owner, 2 December 2026; decision 47)
HOME_TITLE = "Where Councils Stand: what councils have discussed and decided"
# What no page of the site uses, turned off in the browser; and how long a browser is told to use HTTPS only (a year,
# with no "preload": that is the owner's to ask for). The family's set, as the front door sends it (decision 59).
PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
HSTS = "max-age=31536000"
# How many visitors the per-minute limiter holds before it forgets the idle ones
FORGET_IDLE_VISITORS_OVER = 10_000

# Every word of the briefing flow that a reader can be shown (the shared package has none of its own)
MESSAGES = Messages(
    too_many_requests="Too many requests. Please wait a minute and try again.",
    visitor_daily_limit="You have asked a lot of questions today, so new briefings are paused until tomorrow.",
    daily_cap="The site has reached today’s limit on new briefings, which keeps its costs down.",
    monthly_cap="The site has reached this month’s limit on new briefings, which keeps its costs down.",
    busy_visitor="A briefing is already being written for you; please wait for it to finish.",
    busy_site="Many briefings are being written at the moment; please try again in a minute.",
    sources_follow="{reason} The sources found are shown below.",
    sources_only="Sources only: no briefing was written. Ask again without 'Sources only' for a written briefing.",
    briefing_failed="The briefing could not be written just now. Any sources found are shown above; please try "
                    "again later.",
    model_declined="The model declined to answer this question.",     # said by the pipeline (rag/pipeline.py)
)
EXAMPLES = [
    "What have councils decided about weekly bin collections since 2023?",
    "How have Reform UK councillors voted on council budgets?",
    "What have councils said about closing public toilets?",
    "What have councils in Wales decided about second homes and council tax?",
    "How did councillors vote on declaring a climate emergency?",
    # the research plan of 8 December 2026, C4 (decision 70): one example about control, in place of the one about
    # Barnsley's libraries. Bristol has no overall control (the live site,
    # 8 December 2026), and its budget meetings of 2025 and 2026 have named votes.
    "Which party runs Bristol City Council, and how did councillors vote on its budget?",
]
# the example C4 replaced, which the home page's golden copy still holds (tests/test_parity.py)
BEFORE_C4 = {"Which party runs Bristol City Council, and how did councillors vote on its budget?":
             "What has Barnsley’s full council decided about libraries?"}


class HistoryItem(BaseModel):
    """An earlier question in the conversation, as a follow-up sends it back (as Where MPs Stand). Each part is cut
    to a fixed length, so a request cannot inflate the prompt. Only the question is given to the model: the answer
    is whatever the reader's browser sends, and is never trusted as what the site wrote (rag/answer.py). It is
    still accepted, so that a page that sends it is not refused, and is part of the answer cache's key."""

    question: str = ""
    answer: str = ""

    @field_validator("question", "answer", mode="before")
    @classmethod
    def _trimmed(cls, v: Any, info: ValidationInfo) -> str:
        return str(v or "")[:HISTORY_LIMITS[info.field_name]]


HISTORY_LIMITS = {"question": 500, "answer": 1000}
BRIEFING_PAGE = re.compile(r"/b/([A-Za-z0-9_-]{6,40})/?(?:[?#].*)?$")   # a saved briefing's address, in a report
BRIEFING_ID = re.compile(r"[A-Za-z0-9_-]{6,40}")
PLAN_MAX_CHARS = 20_000  # an edited plan is a few hundred characters; this is far more than any reader needs


class AskBody(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    mode: Literal["summary", "comprehensive"] = "summary"
    plan: dict[str, Any] | None = None
    history: list[HistoryItem] = Field(default_factory=list, max_length=6)
    sources_only: bool = False

    @field_validator("plan")
    @classmethod
    def _plan_size(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        if v is not None and len(json.dumps(v, default=str)) > PLAN_MAX_CHARS:
            raise ValueError("the search plan is too large")
        return v

    def history_dicts(self) -> list[dict[str, str]]:
        return [h.model_dump() for h in self.history]


class ReportBody(BaseModel):
    # the policy's routes (impartiality policy 7.1): "error" is "An error", "unfair" is "An unfair description"; a
    # statement in someone's own words has its own form (StatementBody). "takedown" is the stored name of "Remove a
    # private person's details", from someone who isn't a councillor, which comes first (decision 45).
    # "data-protection" is a complaint about how the site handles the sender's information (replies.py, COMPLAINT;
    # decision 59).
    kind: Literal["error", "unfair", "takedown", "data-protection", "other"] = "error"
    page: str = Field(default="", max_length=500)
    message: str = Field(min_length=5, max_length=5000)
    contact: str = Field(default="", max_length=300)


class StatementBody(BaseModel):
    """A statement under the right of reply (src/councils/replies.py): checked again by the shared package, with
    this site's words for the reader."""
    page: str = Field(max_length=500)
    name: str = Field(min_length=2, max_length=200)
    role: str = Field(min_length=2, max_length=200)
    text: str = Field(max_length=right_of_reply.MAX_CHARS + 100)
    link: str = Field(default="", max_length=500)
    email: str = Field(max_length=300)
    acting: bool = False


class HeadAsGet:
    """HEAD is answered as GET, without the body. FastAPI's GET routes answer GET alone, and uptime checkers and link
    checkers that send HEAD read the 405 they got as the site being down."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "HEAD":
            await self.app(scope, receive, send)
            return

        async def without_body(message):
            if message["type"] == "http.response.body":
                message = {**message, "body": b""}
            await send(message)

        await self.app({**scope, "method": "GET"}, receive, without_body)


class CouncilsHooks(Hooks):
    """This site's own steps in the flow of a briefing (``wts_core.briefing.Hooks``)."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings

    def on_cached(self, ask: Ask, events: list[Event]) -> list[Event]:
        """A cached briefing's marks are judged again by the current checks before it is shown, then the display rule
        for quotations (``shown``), and its text goes through the current rules for what may be shown (scrub.py)."""
        return shown_events(shown(rechecked(events)), self.settings)

    def on_event(self, ask: Ask, event: Event) -> Event | None:
        """Token counts are for the spending record, which has them by now: this site sends none to the reader,
        and none is in the saved or cached copy. Nor is why the model could not read a question."""
        if event["type"] in ("plan", "final"):
            return {k: v for k, v in event.items() if k not in ("usage", "parse_error")}
        return event

    def for_this_reader(self, ask: Ask, final: Event) -> Event:
        """A new briefing's final event as it is sent, once it has been saved and cached as the verifier wrote it:
        through the display rule for quotations (``councils.rag.checks.shown``), as a saved or cached one is."""
        return shown([final])[0]


def shown_events(events: list[Event], settings: Settings | None) -> list[Event]:
    """A saved or cached briefing's events as they may be shown now (scrub.py): declarations without their reasons,
    names removed by the current rules and the suppression list."""
    if settings is None:
        return events
    return scrub.briefing_events(events, settings.parquet_dir, settings.data_dir)


def answer_key(body: AskBody, data_stamp: float, model: str | None, hidden: Iterable[str] = ()) -> str:
    """The answer cache's key for a question: everything that would make an old answer wrong. The question (its
    case and spacing aside), what the reader chose, the earlier questions a follow-up carries, the model, the
    version of the instructions, when the record last changed, and what is hidden while a concern is decided (so
    an answer written before an item was hidden is not replayed while it is; with nothing hidden the key is the
    one it always was). 32 characters, as this site has always kept."""
    now_hidden = sorted(hidden)
    return cache_key({"q": " ".join(body.question.lower().split()), **body.model_dump(exclude={"question"}),
                      "data": data_stamp, "model": model, "v": INSTRUCTIONS_VERSION,
                      **({"hidden": now_hidden} if now_hidden else {})}, length=32)


@dataclass(frozen=True)
class Councils:
    """Everything the routes work with, made once by ``build``: the state database, what the briefing desk is made
    of (the spending record, the caps, the answer cache, saved briefings), the desk, the record of each briefing,
    and reports and statements."""

    settings: Settings
    db: StateDB
    data: Data
    parts: DeskParts
    log: SqliteBriefingLog
    desk: BriefingDesk
    replies: Replies
    clock: Clock
    random: Random
    # the family's check token, as this site holds it (COUNCILS_CHECK_TOKEN in deploy/.env); None: not set up
    check_token: str | None = None


def new_briefing_id(chance: Random) -> str:
    return state_database.new_briefing_id(chance)


def build(settings: Settings, state: StateDB | None = None, *, clock: Clock = SYSTEM_CLOCK,
          random: Random = SYSTEM_RANDOM) -> Councils:
    """The site's working parts, from its settings. This is also the start-up check: every limit, price and
    message the flow of a briefing needs, and a price for each model the settings name, with whatever is missing
    named together in one error."""
    db = state or state_database.open_state(settings, clock)
    data = Data(settings)
    parts = desk_parts(
        settings, db, MESSAGES,
        new_id=lambda chance: new_briefing_id(chance),
        at_once_per_visitor="briefings_at_once_per_visitor", forget_over=FORGET_IDLE_VISITORS_OVER,
        # no separate note of failed questions: the record of each briefing has the question, and removes a
        # failed one's after 90 days, which is all the privacy notice says is kept
        keep_failures=False,
        # each model named must have prices of its own, so a new model is never costed at another's
        require_prices_for=(settings.answer.get("model"), parse_model(settings)),
        clock=clock, random=random)
    log = SqliteBriefingLog(db, clock=clock)
    config = configuration(settings, log)       # its id worked out, and the parts behind it kept
    desk = parts.desk(config, log=log, hooks=CouncilsHooks(settings),
                      # the record counts each briefing's sources by the group the evidence was balanced across
                      group_of=lambda card: card.get("group"))
    replies = right_of_reply.open_replies(db, lambda: data, parts.archive, clock)
    return Councils(settings=settings, db=db, data=data, parts=parts, log=log, desk=desk, replies=replies,
                    clock=clock, random=random, check_token=SITE.env("CHECK_TOKEN"))


def start_logging(settings: Settings, clock: Clock = SYSTEM_CLOCK) -> logging.Handler:
    """Turn the structured log on for this process (``councils serve`` does): one line of JSON for each stage a
    briefing reached and one for how it ended, in ``<data>/logs/briefings.jsonl``, within the limits in ``[logs]``.
    A line holds the record's id, a stage's name, a time and an error's class name, and nothing else: never a
    question, an address or a visitor's code. The handler is returned so that whoever started it can take it off."""
    logs = require(settings, "logs", ("max_bytes", "keep", "days"))
    handler = json_logging(settings.logs_dir / "briefings.jsonl", site=SITE, max_bytes=int(logs["max_bytes"]),
                           keep=int(logs["keep"]), days=int(logs["days"]), clock=clock)
    lines = logging.getLogger(LOGGER)
    lines.addHandler(handler)
    lines.setLevel(logging.INFO)
    lines.propagate = False
    return handler


def create_app(settings: Settings | None = None, pipeline: Pipeline | None = None,
               state: StateDB | None = None, *, clock: Clock = SYSTEM_CLOCK,
               random: Random = SYSTEM_RANDOM) -> FastAPI:
    settings = settings or load_settings()
    site_parts = build(settings, state, clock=clock, random=random)
    # A restore from a backup must not bring back what was erased after the backup was made (restored.py; decision
    # 56): whatever the record of erasures says and this database does not is erased again before a request is
    # served, and the stored briefings are rewritten without what is on the suppression list.
    try:
        put_back, rewritten = restored.reapply(settings, site_parts.db, clock.now(),
                                               forget_cached=site_parts.parts.cache.delete_briefing)
        if any(put_back.values()) or rewritten:
            log.warning(restored.said(put_back, rewritten))
    except Exception:  # noqa: BLE001 - the site still starts; the nightly tidy tries again and says so
        log.exception("what was erased before a restore could not be erased again at start")
    data, parts, desk, replies = site_parts.data, site_parts.parts, site_parts.desk, site_parts.replies
    archive, items = parts.archive, replies.items
    site = settings.section("site")
    dist = Path(settings.section("paths").get("web_dist", REPO_ROOT / "web" / "dist"))
    holder: dict[str, Pipeline] = {"p": pipeline} if pipeline is not None else {}
    lock = threading.Lock()
    # No interactive API pages: FastAPI's Swagger and ReDoc pages load their scripts from a CDN, which the site's
    # content security policy blocks, so they showed a blank page. The machine-readable description stays.
    app = FastAPI(title="Where Councils Stand", docs_url=None, redoc_url=None, openapi_url="/api/openapi.json")
    app.state.councils = site_parts
    # Measurement for Google Ad Grants (decision 36; api/measure.py): the Google tag's ID while the switch is on, else
    # "". Off, every page is sent as it was built. On, every page is sent with the kit's measure.js and "Measurement
    # choices", and /privacy is the measurement notice, which must be finished before the site will start.
    google_tag = measure.tag(settings)
    if google_tag:
        measure.check_notice(dist)
    # The family's security headers (the privacy plan of December 2026, Part C, item 5; decision 59). On the server
    # the front door sets them for every site, in place of these; run without it, the app sends the same set
    # itself. While measuring, the policy also allows exactly the hosts the kit lists for the Google tag.
    content_security_policy = (measure.policy(measure.kit_hosts(dist)) if google_tag else measure.FRONT_DOOR_CSP)

    def as_sent(html: str) -> str:
        """A page as it is sent: as built, or while measuring with the script and "Measurement choices"."""
        return measure.page(html, google_tag) if google_tag else html

    def get_pipeline() -> Pipeline:
        with lock:
            if "p" not in holder:
                holder["p"] = Pipeline(settings)
            return holder["p"]

    def hidden() -> right_of_reply.Hidden:
        """What is hidden now while a concern is decided (the impartiality policy, 7.3): asked on each request,
        so hiding and showing again take effect at once."""
        return right_of_reply.hidden_now(replies)

    def cautioned_now() -> frozenset[str]:
        """The named votes shown behind a health warning (decision 81; cautions.py): asked on each request, as what is
        hidden is, so a caution and taking one off show at once. Nothing kept of a council's pages is made from it."""
        return cautions.cautioned(site_parts.db)

    def not_hidden(address: str, now: right_of_reply.Hidden | None = None) -> None:
        """Stop with the note that stands in a hidden page's place (403: it is there, and not shown for now)."""
        instead = (now or hidden()).instead(address)
        if instead is not None:
            raise HTTPException(403, instead)

    def offline_plan(body: AskBody) -> QueryPlan:
        if body.plan:
            return QueryPlan.from_dict({"question": body.question, **body.plan})
        return parse_offline(body.question, date.today(), int(settings.archive.get("default_years", 4)),
                             settings.start_date)

    def visitor(request: Request) -> str:
        """The visitor's daily code; 429 when over the per-minute limit."""
        # behind the proxy, uvicorn takes the address from X-Forwarded-For, which Caddy overwrites (deploy/Caddyfile);
        # a header the visitor could set themselves is never trusted
        v = visitor_code(site_parts.db, request.client.host if request.client else None, clock=clock, random=random)
        try:
            desk.allow(v)
        except TooManyRequests as exc:
            raise HTTPException(429, exc.message) from None
        return v

    def is_the_nightly_check(request: Request) -> bool:
        """Whether the request carries the family's check token (wts-core docs/adr/0010). Such a question skips
        the answer cache, or it would prove nothing on six nights in seven, and its record is kept apart from
        readers' (kind "check"), so the statistics count only what readers asked."""
        wanted = (site_parts.check_token or "").strip()
        scheme, _, presented = request.headers.get("authorization", "").partition(" ")
        return bool(wanted) and scheme.lower() == "bearer" and hmac.compare_digest(presented.strip().encode(),
                                                                                  wanted.encode())

    crowd = Crowd()  # how many requests are worked on at once (api/crowd.py)
    app.add_middleware(Places, crowd=crowd)  # first, so inside what adds the security headers: a busy answer has them
    app.add_middleware(HeadAsGet)
    # an address with a slash on the end is sent, for good, to the one without (FastAPI's own redirect is a 307,
    # which search engines take as temporary); a form posted to one is still sent on as it was
    app.router.redirect_slashes = False

    @app.middleware("http")
    async def without_trailing_slash(request: Request, call_next):
        path = request.url.path
        if request.method in ("GET", "HEAD") and (to := moved(path, request.url.query)):
            return RedirectResponse(to, status_code=301)
        if len(path) > 1 and path.endswith("/"):
            to = path.rstrip("/") or "/"
            query = request.url.query
            return RedirectResponse(to + (f"?{query}" if query else ""),
                                    status_code=301 if request.method in ("GET", "HEAD") else 307)
        return await call_next(request)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        response.headers.setdefault("Content-Security-Policy", content_security_policy)
        if request.url.scheme == "https":      # never over plain HTTP (RFC 6797); a year, and no preload
            response.headers.setdefault("Strict-Transport-Security", HSTS)
        return response

    # About the site
    @app.get("/api/health")
    async def health():
        """Asked every 30 seconds by Docker. Async, so it needs none of the threads the pages are built on: a site
        that is only busy still answers, and one that is stuck says so (docs/DECISIONS.md, 89)."""
        if crowd.stuck():
            return JSONResponse({"ok": False}, status_code=503)
        return {"ok": True}

    @app.get("/api/meta")
    def meta():
        p = get_pipeline()
        return {"site": {"name": site.get("name", "Where Councils Stand"), "url": site.get("url"),
                         "donate_url": site.get("donate_url") or None},
                "totals": data.totals(), "last_update": data.last_update(), "briefings": p.has_model(),
                "default_years": int(settings.archive.get("default_years", 4)),
                "start": settings.start_date.isoformat(), "examples": EXAMPLES,
                "regions": REGION_NAMES, "types": TYPE_NAMES}

    @app.get("/api/status")
    def status():
        """For the status page (as Where MPs Stand): how up to date the record is and whether briefings are being
        written. The last update is summarised; its list of councils that failed is not shown."""
        p = get_pipeline()
        totals = data.totals()
        model_on = p.has_model()
        refusal = parts.caps.site_paused() if model_on else None
        paused = refusal.message if refusal else None
        last = data.last_update()
        return {
            "councils": totals.get("councils", 0), "loaded": totals.get("loaded", 0),
            "authorities": totals.get("authorities", 0), "authorities_loaded": totals.get("authorities_loaded", 0),
            **({"joint_committees": totals["joint_committees"],
                "joint_committees_loaded": totals.get("joint_committees_loaded", 0)}
               if totals.get("joint_committees") else {}),
            "meetings": totals.get("meetings", 0), "named_votes": totals.get("named_votes", 0),
            # named votes found and left out (the research plan of 8 December 2026, K2), given only where there are any
            **({"refused_votes": totals["refused_votes"]} if totals.get("refused_votes") else {}),
            "start": settings.start_date.isoformat(), "latest_meeting": totals.get("to"),
            "last_update": {"finished": last.get("finished"), "councils": last.get("councils"),
                            "changed": last.get("changed"), "new_meetings": last.get("new_meetings"),
                            "failed": len(last.get("failed") or []),
                            "ok": not last.get("needs_attention")} if last else None,
            "briefings": "unavailable" if not model_on else ("paused" if paused else "available"),
            "briefings_note": paused,
        }

    # Counts, ages and versions for whoever holds the family's check token, and for no one else (wts-core
    # docs/adr/0010): 404 with no token set on this site, 401 for a wrong one. Never a question, a name or a word
    # of a report: what is waiting and for how long, how old the newest backup and its off-site copy are, and how
    # the last day's briefings ended, and the newest weekly report's totals (numbers only), from which the charity's
    # nightly check writes the family's weekly summary without reaching the server.
    check = check_route(SITE, token=site_parts.check_token, replies=replies,
                        backups=lambda: backup_ages(Path(state_database.BACKUPS_FOLDER), state_database.BACKUPS,
                                                    clock=clock),
                        figures=lambda: last_day_figures(site_parts.log, clock=clock),
                        weekly=lambda: latest_week_figures(site_parts.db), clock=clock)

    @app.get("/api/check", include_in_schema=False)
    def api_check(authorization: str | None = Header(None)):
        status_code, body = check(authorization)
        if status_code == 200 and isinstance(body.get("waiting"), dict):
            # how many of the open reports are complaints about how information is handled, which the law says
            # are acknowledged within 30 days: a count, as the rest are (Where MPs Stand's deploy/waiting-alert.sh
            # reads it, and names a new one as a complaint in the owner's email)
            body["waiting"]["complaints"] = right_of_reply.open_complaints(replies)
        return JSONResponse(body, status_code=status_code)

    # Questions
    @app.post("/api/ask")
    def ask(body: AskBody, request: Request):
        v = visitor(request)
        p = get_pipeline()
        now = hidden()
        check = is_the_nightly_check(request)
        req = AskRequest(question=body.question, mode=body.mode, plan=body.plan, history=body.history_dicts(),
                         without_councils=tuple(sorted(now.councils)), without_votes=tuple(sorted(now.votes)))

        def sources_only(note: str, free: bool) -> Iterator[Event]:
            if free:      # over a limit, or the site's spending cap is reached: the question is read by the free rules
                plan = offline_plan(body)
            else:         # the model reads the question better, for a fraction of a penny
                plan, used = p.make_plan(req)
                # these events carry no token counts, so the desk cannot see this call: the site records the
                # spending itself, and tells the briefing's record what it cost
                cost = parts.spending.add("parse", parse_model(settings), used, visitor=v)
                current_stages().spent(used, cost)
            if plan.out_of_scope:       # as a briefing would be: no search, and the reader told why
                yield {"type": "plan", "plan": plan.to_dict(), "usage": None}
                yield from out_of_scope()
                return
            result, sources = p.find(plan, req)
            if p.nothing_relevant(plan, result):        # no word of it is in the minutes (WCS-02)
                plan.out_of_scope = True
                yield {"type": "plan", "plan": plan.to_dict(), "usage": None}
                yield from out_of_scope(NO_WORD_FOUND)
                return
            yield {"type": "plan", "plan": plan.to_dict(), "usage": None}
            yield {"type": "sources", "sources": [s.card() for s in sources], "candidates": result.candidates,
                   "semantic": result.semantic_available, "evidence": result.evidence}
            yield {"type": "final", "answer": None, "usage": None, "note": note}

        # A follow-up's answer depends on the earlier questions it was given, so they are part of the cache key. They
        # are not kept with the saved briefing: a shared page should not carry an earlier conversation.
        events = desk.handle(Ask(
            question=body.question, visitor=v, write=lambda: p.run(req), sources_only=sources_only,
            cache_key=None if check else answer_key(body, data.stamp(), settings.answer.get("model"), now.notes),
            kind="check" if check else "reader",
            only_sources=body.sources_only, model_available=p.has_model(), follow_up=bool(body.history),
            mode=body.mode,
            filters_set=tuple(sorted(k for k, val in ((body.plan or {}).get("filters") or {}).items() if val)),
            options=body.model_dump(exclude={"question", "history"})))
        return StreamingResponse(sse(events), media_type="text/event-stream", headers=STREAM_HEADERS)

    @app.post("/api/search")
    def search(body: AskBody, request: Request):
        """The plan and ranked sources for a question, read by the free built-in rules: no model call."""
        visitor(request)
        p = get_pipeline()
        plan = offline_plan(body)
        now = hidden()
        result, sources = p.find(plan, AskRequest(
            question=body.question, mode=body.mode,
            without_councils=tuple(sorted(now.councils)), without_votes=tuple(sorted(now.votes))))
        if p.nothing_relevant(plan, result):        # as "Sources only" (WCS-02)
            plan.out_of_scope = True
            return {"plan": plan.to_dict(), "sources": [], "candidates": 0, "semantic": False, "evidence": {}}
        return {"plan": plan.to_dict(), "sources": [s.card() for s in sources], "candidates": result.candidates,
                "semantic": result.semantic_available, "evidence": result.evidence}

    @app.get("/api/briefings/{bid}")
    def briefing(bid: str):
        b = archive.get(bid)
        if b is None:
            raise HTTPException(404, "There is no briefing at this address.")
        if b.withdrawn_at:
            why = (b.withdrawn_reason or "").strip()
            raise HTTPException(410, "This briefing has been withdrawn" + (f": {why}" if why else "."))
        # hidden while a concern is decided: the briefing itself, or a council or a named vote it was written from
        instead = hidden().instead_of_briefing(b.id, b.events)
        if instead is not None:
            raise HTTPException(403, instead)
        # a briefing saved before follow-up questions were left out of its options is served without them; a topic's
        # (decision 35) says which topic, so its page says so rather than "Asked by a reader"
        topic = topic_briefings.find(settings, str(b.options.get("topic") or "")) if b.options.get("topic") else None
        return {"id": b.id, "at": b.created_at, "question": b.question,
                "options": {k: val for k, val in b.options.items() if k != "history"},
                "events": shown_events(shown(rechecked(b.events)), settings),
                **({"topic": {"slug": topic.slug, "title": topic.title, "path": topic.path}} if topic else {})}

    # Councils and votes
    def shown_directory(now: right_of_reply.Hidden) -> dict[str, Any]:
        """The list of councils, without any whose page is hidden while a concern is decided."""
        directory = data.directory()
        if not now.councils:
            return directory
        return {**directory, "councils": [r for r in directory["councils"] if r["gss"] not in now.councils]}

    def shown_council(c: dict[str, Any], now: right_of_reply.Hidden, careful: frozenset[str]) -> dict[str, Any]:
        """A council's page, without any of its named votes that is hidden, and with each that is ``careful``
        (cautioned) marked."""
        if not now.votes and not careful:
            return c
        votes = [v for v in c.get("votes") or [] if v["vote_id"] not in now.votes]
        return {**c, "votes": cautions.marked(votes, careful)}

    @app.get("/api/councils")
    def council_list():
        return shown_directory(hidden())

    @app.get("/api/councils/{gss}")
    def council(gss: str):
        c = data.council(gss.upper())
        if c is None:
            raise HTTPException(404, "There is no council with this code.")
        now = hidden()
        not_hidden(plaintext.council_path(c["gss"]), now)
        return shown_council(c, now, cautioned_now())

    @app.get("/api/votes/{vote_id}")
    def vote(vote_id: str):
        now = hidden()
        v = data.vote(vote_id, hidden=now.vote_hidden)       # its links to other votes leave out hidden ones
        if v is None:
            raise HTTPException(404, "There is no named vote at this address.")
        not_hidden(plaintext.vote_path(vote_id), now)
        # a vote shown behind a health warning (decision 81) has "caution": true, here and wherever it is linked to
        return cautions.marked_vote(v, cautioned_now())

    @app.get("/api/corrections")
    def corrections_log():
        """The public corrections log: what was corrected or withdrawn, and when (the impartiality policy, 7.1)."""
        return {"corrections": right_of_reply.corrections(replies, archive)}

    # Problems and takedown requests
    @app.post("/api/report")
    def report(body: ReportBody, request: Request):
        visitor(request)      # the per-minute limit only: nobody's reports are counted, and no code is kept with one
        about = BRIEFING_PAGE.search(body.page)
        try:
            rid = replies.report(kind=body.kind, page=body.page, message=body.message, contact=body.contact,
                                 briefing_id=about.group(1) if about else None)
        except Refused as exc:
            raise HTTPException(422, str(exc)) from None
        if about:
            site_parts.log.mark(about.group(1), reported=True)      # what happened next, on that briefing's record
        return {"ok": True, "id": rid}

    # Statements under the right of reply (decision 22)
    def site_hosts(request: Request) -> tuple[str, ...]:
        own = urlsplit(site.get("url") or "").hostname
        return (*SITE.hosts, *([own, f"www.{own}"] if own else []), request.url.hostname or "")

    def with_about(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Each statement with the name of the item it is about, for a council's page, which gathers them all."""
        out = []
        for r in rows:
            kind, key = r["page"].split("/")[1:3]
            try:
                if kind == "votes":
                    v = data.vote(key)
                    about = f"{v.get('item') or 'Named vote'}, {plaintext.long_date(v.get('date'))}" if v else None
                elif kind == "councils":
                    about = (data.council(key) or {}).get("name")
                else:
                    saved = archive.get(key)      # the site's title, not the reader's question
                    about = plaintext.briefing_title(saved.created_at) if saved else None
            except Exception:  # noqa: BLE001 - a name is a courtesy; the link still works without it
                about = None
            out.append({**r, "about": about or r["page"]})
        return out

    @app.post("/api/statements")
    def add_statement(body: StatementBody, request: Request):
        """A statement as sent: held until the owner has confirmed who sent it, then published or declined."""
        visitor(request)      # the per-minute limit only, as for a report
        if not body.acting:
            raise HTTPException(422, "Please confirm that you are the person or organisation the item is about, or "
                                     "act for them.")
        try:
            # the address first, read with the host the request came to among the site's own; then the package's
            # checks, in its order: the words, the name, the role, the link, the email address, and that the item
            # is on the site and shown
            item = items.resolve(body.page, site_hosts(request))
            sid = replies.submit(name=body.name, role=body.role, item=item, text=body.text, link=body.link,
                                 email=body.email)
        except Refused as exc:
            raise HTTPException(422, str(exc)) from None
        return {"ok": True, "id": sid}

    @app.get("/api/statements")
    def published_statements(page: str = "", council: str = ""):
        """The published statements beside one item (``page``, its path) or on one council's page (``council``)."""
        if not page and not council:
            raise HTTPException(422, "Give a page or a council.")
        try:
            item = items.resolve(page) if page else None
        except Refused as exc:
            raise HTTPException(422, str(exc)) from None
        rows = right_of_reply.published(replies, item, council.upper() or None)
        # A statement beside a hidden item is hidden with it, and so is one beside a named vote of a council whose
        # page is hidden or a briefing shown as hidden because of what it cites: the package sees to those
        # (src/councils/replies.py, ``hidden_with``). Here, as before: every statement gathered on a hidden
        # council's page, wherever it sits, is left out of what this route gives.
        now = hidden()
        rows = [r for r in rows if r["council"] not in now.councils]
        return {"statements": with_about(rows) if council else rows, "note": right_of_reply.NOT_ENDORSED}

    # Pages
    def page(name: str) -> FileResponse:
        path = dist / f"{name}.html"
        if not path.exists():
            raise HTTPException(404, "Not found.")
        return FileResponse(path, media_type="text/html")

    def site_url(request: Request) -> str:
        """The site's own address, for canonical links and the sitemap: the configured one, so a page reached by
        another name (the server's address, www) still points search engines to the one address."""
        return (site.get("url") or str(request.base_url)).rstrip("/")

    def readable(name: str, build, *, noindex: bool = False, more: Callable[[str], str] | None = None) -> Response:
        """A page with its own title, description, canonical link and structured data, and its content as plain
        HTML for readers without scripts and search engines (api/plaintext.py), which the app replaces when it
        starts. ``build`` gives (status, title, description, url, data, text). ``more`` adds what the server writes
        outside the app's root, which the app leaves as it is (the home page's latest named votes). If the record
        can't be read, the page is sent without what couldn't be made: it still works with scripts on. A page that
        isn't there, or one that is ``noindex``, asks search engines not to list it."""
        path = dist / f"{name}.html"
        if not path.exists():
            raise HTTPException(404, "Not found.")
        html = path.read_text(encoding="utf-8")
        if more is not None:
            try:
                html = more(html)
            except Exception:  # noqa: BLE001 - as below
                log.exception("server-written part not added to %s", name)
        try:
            status, title, description, url, ld, text = build()
        except Exception:  # noqa: BLE001 - the readable copy is a courtesy; never fail the page for it
            log.exception("readable page text not built for %s", name)
            return HTMLResponse(as_sent(html))
        html = plaintext.page_with_meta(html, title=title, description=description, url=url, data=ld,
                                        noindex=noindex or status != 200)
        return HTMLResponse(as_sent(plaintext.with_text(html, text)), status_code=status)

    @app.get("/", include_in_schema=False)
    def home(request: Request):
        base = site_url(request)

        def build():
            # no structured data of its own: the site's WebSite node (#website) is the family kit's publisher.html, in
            # every page's head with the charity as its publisher, so the home page has one node for the site, not
            # two (the charity's plan of 7 December 2026, Batch 4)
            return (200, HOME_TITLE,
                    "Sourced briefings on what councils across the UK have discussed, decided and voted on. Every "
                    "point cites the council’s own minutes.", base + "/", None, plaintext.home_text())

        def latest(html: str) -> str:
            """The newest named votes across every council, at most two from each, written into the page outside the
            app (decision 32), so that readers with or without scripts, and search engines, find the record on the
            first page; and the topic briefings (decision 35), before them. And, for the same readers, what follows the checking
            panel until the app starts: what the record holds and the questions to try (decision 43)."""
            now = hidden()
            try:
                html = plaintext.with_home_rest(html, plaintext.home_rest_text(data.totals(), EXAMPLES))
            except Exception:  # noqa: BLE001 - the rest is made all the same
                log.exception("what the record holds was not written into the home page")
            try:
                html = topic_pages.with_home_topics(html, all_topics(now))
            except Exception:  # noqa: BLE001 - the votes below are made all the same
                log.exception("the topics were not written into the home page")
            votes = cautions.marked(data.latest_votes(LATEST_VOTES, now.vote_hidden, frozenset(now.notes),
                                                      per_council=LATEST_PER_COUNCIL), cautioned_now())
            try:
                html = plaintext.with_live_vote(html, votes)
            except Exception:  # noqa: BLE001 - the list below is made all the same
                log.exception("the live strip was not written into the home page")
            return plaintext.with_latest_votes(html, votes)

        return readable("index", build, more=latest)

    @app.get("/b/{bid}", include_in_schema=False)
    def shared(bid: str, request: Request):
        """A saved briefing: the app's page, with a title and description the site makes (the date it was written),
        never the reader's question; the question is shown in the page, as asked by a reader."""
        base = site_url(request)

        def build():
            url = f"{base}/b/{bid}"
            b = archive.get(bid)
            if b is None:
                return (404, "Briefing not found | Where Councils Stand", "There is no briefing at this address.",
                        url, None, None)
            if b.withdrawn_at:
                return (410, "Briefing withdrawn | Where Councils Stand", "This briefing has been withdrawn.", url,
                        None, None)
            return (200, f"{plaintext.briefing_title(b.created_at)} | Where Councils Stand",
                    plaintext.BRIEFING_DESCRIPTION, url, None, None)

        def card(html: str) -> str:
            """A written briefing's own share card in its link preview (``councils.cards``), with the counts in
            words for its text alternative; any other keeps the family's card."""
            b = archive.get(bid)
            if b is None or b.withdrawn_at or hidden().instead_of_briefing(b.id, b.events) is not None:
                return html
            counts = cards.shown_counts(b.events)
            if counts is None:
                return html
            alt = (f"{plaintext.briefing_title(b.created_at)}: a briefing written by AI, checked against "
                   f"{cards.RECORD}. {cards.counts_in_words(counts)}. Where Councils Stand.")
            return plaintext.with_card(html, f"{base}/b/{bid}/card.png", alt)

        # never listed by search engines, as on Where Countries Stand: a reader's question, answered once, from the
        # record as it stood; the record itself is listed on the council and vote pages
        return readable("index", build, noindex=True, more=card)

    @app.get("/b/{bid}/card.png", include_in_schema=False)
    def briefing_card(bid: str):
        """A saved briefing's share card (``councils.cards``): drawn once and kept. Nothing for a briefing that is not
        there, has been withdrawn, is hidden for now, or has no written answer."""
        b = archive.get(bid) if BRIEFING_ID.fullmatch(bid) else None
        if b is None or b.withdrawn_at or hidden().instead_of_briefing(b.id, b.events) is not None:
            raise HTTPException(404, "Not found.")
        counts = cards.shown_counts(b.events)
        if counts is None:
            raise HTTPException(404, "Not found.")
        icon = dist / "family" / "icon-512.png"
        path = cards.card_png(settings.data_dir / "cards", b.id, plaintext.briefing_title(b.created_at), counts,
                              plaintext.long_date(b.created_at[:10]),
                              icon if icon.is_file() else REPO_ROOT / "web" / "public" / "family" / "icon-512.png")
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})

    # Topic briefings (decision 35): standing questions, each written afresh every week (src/councils/topics.py),
    # with a page at a fixed address that the server writes in full, so search engines and readers without scripts
    # read the briefing as everyone else does. Indexed, unlike a reader's saved briefing (decision 33).
    # A topic's current briefing as the pages show it, kept: the home page, /topics and the sitemaps show every
    # topic on each request, and making each one again (loading it, the current checks, the rules for what may be
    # shown) took about 0.4 seconds a page. A saved briefing never changes, and one withdrawn is no longer a topic's
    # version (topic_briefings.versions), so what is kept is made again only when the record or the suppression
    # list changes, which the rules read. What is hidden is asked on each request, as before.
    topic_views: dict[str, tuple[Hashable, list[Event], dict[str, Any] | None]] = {}
    topic_views_lock = threading.Lock()

    def topic_views_key() -> Hashable:
        """What a kept topic briefing was made from beside the briefing itself: the record and the suppression list."""
        return data.version(), suppress.stamp(settings.data_dir)

    def topic_view(bid: str, key: Hashable) -> tuple[list[Event], dict[str, Any] | None] | None:
        """A topic's briefing's events, for what is hidden, and the briefing as a reader is shown it (None if it has
        no answer to show); None if there is no such briefing. ``key``: topic_views_key(), asked once a request."""
        kept = topic_views.get(bid)
        if kept is not None and kept[0] == key:
            return kept[1], kept[2]
        b = archive.get(bid)
        if b is None:
            return None
        evs = {ev.get("type"): ev for ev in shown_events(shown(rechecked(b.events)), settings)}
        answer = (evs.get("final") or {}).get("answer")
        view = None
        if isinstance(answer, dict) and not answer.get("no_records") and answer.get("segments"):
            found = evs.get("sources") or {}
            view = {"id": b.id, "at": b.created_at, "answer": answer, "sources": found.get("sources") or [],
                    "evidence": found.get("evidence"), "plan": (evs.get("plan") or {}).get("plan") or {}}
        with topic_views_lock:
            if len(topic_views) > 100:      # last week's briefings, once the topics have moved on
                topic_views.clear()
            topic_views[bid] = (key, b.events, view)
        return b.events, view

    def topic_shown(t: topic_briefings.Topic, now: right_of_reply.Hidden, key: Hashable = None) -> topic_pages.Shown:
        """A topic as its pages show it: its current briefing as any saved briefing is shown (the current checks,
        the display rule, what may be shown), or the note in its place while a concern is decided."""
        vs = topic_briefings.versions(site_parts.db, t.slug)
        if not vs:
            return topic_pages.Shown(t)
        made = topic_view(vs[0]["briefing_id"], topic_views_key() if key is None else key)
        if made is None:
            return topic_pages.Shown(t, earlier=vs[1:])
        events, view = made
        instead = now.instead_of_briefing(vs[0]["briefing_id"], events)
        if instead is not None:
            return topic_pages.Shown(t, instead=instead, earlier=vs[1:])
        return topic_pages.Shown(t, view=view, earlier=vs[1:])

    def all_topics(now: right_of_reply.Hidden) -> list[topic_pages.Shown]:
        key = topic_views_key()
        return [topic_shown(t, now, key) for t in topic_briefings.site_topics(settings)]

    def a_topic(slug: str) -> topic_briefings.Topic:
        t = topic_briefings.find(settings, slug)
        if t is None:
            raise HTTPException(404, "There is no topic at this address.")
        return t

    @app.get("/topics", include_in_schema=False)
    def topics_page(request: Request):
        base = site_url(request)

        def build():
            return (200, "Topics | Where Councils Stand",
                    "Briefings on what councils across the UK keep returning to, from council tax to bins, each "
                    "written by AI from their own minutes, checked against them, and written afresh every week.",
                    base + "/topics", plaintext.breadcrumbs(base, [("Topics", "/topics")]),
                    topic_pages.index_text(all_topics(hidden())))

        return readable("topics", build)

    @app.get("/topics/{slug}", include_in_schema=False)
    def topic_page(slug: str, request: Request):
        """A topic's page, with its current briefing written into it in full. Search engines may list it once it
        has a briefing to show (never while it has none, or while it is hidden)."""
        base = site_url(request)
        t = topic_briefings.find(settings, slug)
        url = f"{base}/topics/{quote(slug)}"
        if t is None:
            def missing():
                return (404, "Topic not found | Where Councils Stand", "There is no topic at this address.", url, None,
                        '<h1>Topic not found</h1><p>There is no topic at this address. See the '
                        '<a href="/topics">list of topics</a>.</p>')
            return readable("topic", missing)
        s = topic_shown(t, hidden())

        def build():
            return (200, f"{topic_pages.title(t)} | Where Councils Stand", topic_pages.description(s), url,
                    plaintext.breadcrumbs(base, [("Topics", "/topics"), (t.title, t.path)]),
                    topic_pages.topic_text(s, base))

        def card(html: str) -> str:
            """The topic's own share card, with the topic's own question (the family's BRIEFINGS.md), once it has
            a briefing; until then the family's card."""
            if not s.written:
                return html
            return plaintext.with_card(html, f"{base}{t.path}/card.png", topic_pages.card_alt(s))

        return readable("topic", build, noindex=not s.written, more=card)

    @app.get("/topics/{slug}/card.png", include_in_schema=False)
    def topic_card(slug: str):
        """A topic's share card for its current briefing: the topic's own question, the strip's counts and the day
        it was prepared, drawn once and kept (``councils.cards``)."""
        s = topic_shown(a_topic(slug), hidden())
        if not s.written or s.view is None:
            raise HTTPException(404, "This topic has no briefing to show yet.")
        icon = dist / "family" / "icon-512.png"
        path = cards.topic_card_png(settings.data_dir / "cards", s.topic.slug, s.view["id"], s.topic.question,
                                    cards.check_counts(s.view["answer"]), plaintext.long_date(s.prepared),
                                    icon if icon.is_file() else REPO_ROOT / "web" / "public" / "family" / "icon-512.png")
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})

    @app.post("/api/find", include_in_schema=False)
    async def find_by_postcode(request: Request):
        """The postcode box on the councils page (the research plan of 8 December 2026, C3; api/find.py): asks the
        charity's postcode lookup, then goes to the council, or to the councils page listing the two of a two-tier
        area. The postcode is never stored, logged or put in an address."""
        form = urllib.parse.parse_qs((await request.body())[:2000].decode("utf-8", "replace"))
        code = find.postcode((form.get("postcode") or [""])[0])
        if code is None:
            return RedirectResponse("/councils?postcode=invalid#find", status_code=303)
        try:
            found = await asyncio.to_thread(find.ask, code)
        except OSError:
            return RedirectResponse("/councils?postcode=unavailable#find", status_code=303)
        listed = {r["gss"] for r in shown_directory(hidden())["councils"]}
        found = [g for g in found if g in listed]
        if not found:
            return RedirectResponse("/councils?postcode=notfound#find", status_code=303)
        if len(found) == 1:
            return RedirectResponse(plaintext.council_path(found[0]), status_code=303)
        return RedirectResponse(f"/councils?found={','.join(found)}#find", status_code=303)

    @app.get("/councils", include_in_schema=False)
    def councils_page(request: Request):
        base = site_url(request)
        found = [g for g in (request.query_params.get("found") or "").split(",") if g][:3]
        problem = request.query_params.get("postcode") or ""

        def build():
            directory = shown_directory(hidden())
            t = directory["totals"]
            return (200, "Councils | Where Councils Stand",
                    f"The {t['councils']:,} principal councils in the UK and England’s {t.get('authorities', 0):,} "
                    f"strategic authorities: which {t['loaded']:,} councils and {t.get('authorities_loaded', 0):,} "
                    "authorities are covered, from when, and which party is in overall control (or, for an "
                    "authority, its mayor’s party).", base + "/councils", None,
                    plaintext.councils_text(directory, found=found, problem=problem))

        return readable("councils", build)

    @app.get("/councils/{gss}", include_in_schema=False)
    def council_page(gss: str, request: Request):
        base = site_url(request)

        def build():
            c = data.council(gss.upper())
            if c is None:
                return (404, "Council not found | Where Councils Stand", "There is no council at this address.",
                        base + plaintext.council_path(gss), None,
                        "<h1>Council not found</h1><p>There is no council at this address. See the "
                        '<a href="/councils">list of councils</a>.</p>')
            url = base + plaintext.council_path(c["gss"])
            now = hidden()
            instead = now.instead(plaintext.council_path(c["gss"]))
            if instead is not None:     # hidden while a concern is decided: the note, and nothing of the record
                return (403, "Council | Where Councils Stand", right_of_reply.HIDDEN_LEAD, url, None,
                        plaintext.hidden_text("Council", instead))
            c = shown_council(c, now, cautioned_now())
            # statements are shown after the record, never in its description or structured data (decision 22)
            return (200, f"{plaintext.council_title(c)} | Where Councils Stand", plaintext.council_description(c), url,
                    plaintext.council_data(c, url, base), plaintext.council_text(c) + plaintext.statements_text(
                        with_about(right_of_reply.published(replies, council=c["gss"])),
                        here=plaintext.council_path(c["gss"])))

        return readable("council", build)

    @app.get("/votes/{vote_id}", include_in_schema=False)
    def vote_page(vote_id: str, request: Request):
        base = site_url(request)

        def build():
            now = hidden()
            v = data.vote(vote_id, hidden=now.vote_hidden)
            if v is None:
                return (404, "Named vote not found | Where Councils Stand", "There is no named vote at this address.",
                        base + plaintext.vote_path(vote_id), None,
                        "<h1>Named vote not found</h1><p>There is no named vote at this address. Each council’s "
                        'named votes are listed on its page: see the <a href="/councils">list of councils</a>.</p>')
            url = base + plaintext.vote_path(vote_id)
            instead = now.instead(plaintext.vote_path(vote_id))
            if instead is not None:     # hidden while a concern is decided: the note, and nothing of the record
                return (403, "Named vote | Where Councils Stand", right_of_reply.HIDDEN_LEAD, url, None,
                        plaintext.hidden_text("Named vote", instead))
            v = cautions.marked_vote(v, cautioned_now())     # behind a health warning (decision 81), if cautioned
            mine = right_of_reply.published(replies, items.resolve(plaintext.vote_path(vote_id)))
            return (200, f"{plaintext.vote_title(v)} | Where Councils Stand", plaintext.vote_description(v), url,
                    plaintext.vote_data(v, url, base),
                    plaintext.vote_text(v) + plaintext.statements_text(mine, here=plaintext.vote_path(vote_id)))

        return readable("vote", build)

    @app.get("/corrections", include_in_schema=False)
    def corrections_page():
        """The corrections page, with the corrections log written into it: what was corrected or withdrawn, and
        when. It needs no scripts. If the log can't be read, the page is sent with the line it keeps for that."""
        path = dist / "corrections.html"
        if not path.exists():
            raise HTTPException(404, "Not found.")
        html = path.read_text(encoding="utf-8")
        try:
            html = plaintext.with_corrections(html, right_of_reply.corrections(replies, archive))
        except Exception:  # noqa: BLE001 - the form on the page must still work
            log.exception("the corrections log was not written into its page")
        return HTMLResponse(as_sent(html))

    # the sitemaps as last made, and what they were made from
    sitemaps_kept: dict[str, Any] = {}
    sitemaps_lock = threading.Lock()

    def sitemaps(request: Request) -> dict[str, list[tuple[str, str]]]:
        """Every page worth finding, as the sitemaps list them: by sitemap's name, each page's address and the date
        it last changed where that is known ("" where it isn't). The pages of text; every council and strategic
        authority (the date of its latest meeting read); the topics (the day each was prepared); and the named votes, a sitemap for each year (the date of
        the vote), split so that none holds more than ``SITEMAP_MAX`` addresses. Nothing hidden while a concern is
        decided is offered to a search engine.

        Made once and kept until the record changes, something is hidden or shown again, a topic's briefing
        changes, or the site's address does: the index and each sitemap it lists are asked for one after another, and each used to read every
        named vote again. What is hidden is asked on each request, so a page hidden leaves the sitemaps at once."""
        base, now = site_url(request), hidden()
        topics_now = all_topics(now)
        key = (data.version(), base, frozenset(now.notes),
               tuple((s.topic.slug, s.view["id"] if s.written and s.view else None) for s in topics_now))
        with sitemaps_lock:      # one request makes them while any others wait, rather than all at once
            if sitemaps_kept.get("key") != key:
                sitemaps_kept.update(key=key, sitemaps=make_sitemaps(base, now, topics_now))
            return sitemaps_kept["sitemaps"]

    def make_sitemaps(base: str, now: right_of_reply.Hidden,
                      topics_now: list[topic_pages.Shown]) -> dict[str, list[tuple[str, str]]]:
        fixed = ["/", "/councils"] + [f"/{p.stem}" for p in sorted(dist.glob("*.html"))
                                      if p.stem not in (*TEMPLATES, "councils")]
        out: dict[str, list[tuple[str, str]]] = {"pages": [(base + p, "") for p in fixed]}
        out["councils"] = [(base + plaintext.council_path(r["gss"]), r.get("to") or "" if r.get("loaded") else "")
                           for r in shown_directory(now)["councils"]]
        # the topics (decision 35): the list, dated by its newest briefing, and each topic with a briefing to show,
        # dated by the day it was prepared
        written = [s for s in topics_now if s.written]
        out["topics"] = [(base + "/topics", max((s.prepared for s in written), default=""))] + [
            (base + s.topic.path, s.prepared) for s in written]
        years: dict[str, list[tuple[str, str]]] = {}
        for vote_id, when in data.vote_dates():
            if not now.vote_hidden(vote_id):
                years.setdefault(when[:4] or "undated", []).append((base + plaintext.vote_path(vote_id), when))
        for year in sorted(years, reverse=True):
            rows = years[year]
            if len(rows) <= SITEMAP_MAX:
                out[f"votes-{year}"] = rows
            else:
                for n in range(0, len(rows), SITEMAP_MAX):
                    out[f"votes-{year}-{n // SITEMAP_MAX + 1}"] = rows[n:n + SITEMAP_MAX]
        return out

    def xml(body: str) -> Response:
        return Response('<?xml version="1.0" encoding="UTF-8"?>' + body, media_type="application/xml")

    @app.get("/sitemap.xml", include_in_schema=False)
    def sitemap(request: Request):
        """The sitemap index (robots.txt names it): a sitemap for the pages of text, one for councils and
        authorities, and one for each year's named votes, each with the date its newest page last changed."""
        base = site_url(request)
        entries = []
        for name, rows in sitemaps(request).items():
            newest = max((when for _, when in rows), default="")
            entries.append(f"<sitemap><loc>{escape(f'{base}/sitemaps/{name}.xml')}</loc>"
                           + (f"<lastmod>{newest}</lastmod>" if newest else "") + "</sitemap>")
        return xml(f'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{"".join(entries)}'
                   "</sitemapindex>")

    @app.get("/sitemaps/{name}.xml", include_in_schema=False)
    def one_sitemap(name: str, request: Request):
        rows = sitemaps(request).get(name)
        if rows is None:
            raise HTTPException(404, "There is no sitemap at this address.")
        body = "".join(f"<url><loc>{escape(u)}</loc>" + (f"<lastmod>{when}</lastmod>" if when else "") + "</url>"
                       for u, when in rows)
        return xml(f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>')

    if (dist / "assets").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
    # the Where They Stand family kit (web/public/family: icons, the shared stylesheet and fonts, the link card)
    if (dist / "family").exists():
        app.mount("/family", KitFiles(directory=dist / "family"), name="family")

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        """Browsers ask for /favicon.ico whatever the page says: the kit's icon, the site's spine in its cloth."""
        path = dist / "family" / "favicon.ico"
        if not path.is_file():
            raise HTTPException(404, "Not found.")
        return FileResponse(path, media_type="image/vnd.microsoft.icon")

    @app.get("/.well-known/security.txt", include_in_schema=False)
    def security_txt():
        """How to report a security problem (RFC 9116): web/public/.well-known/security.txt, as the build copies it
        (SECURITY.md; decision 59). The route for single names, below, does not reach into a folder."""
        path = dist / ".well-known" / "security.txt"
        if not path.is_file():
            raise HTTPException(404, "Not found.")
        return FileResponse(path, media_type="text/plain; charset=utf-8")

    @app.get("/{name}", include_in_schema=False)
    def static_page(name: str, request: Request):
        """about, methodology, privacy, corrections ..., and files such as robots.txt. The pages the app fills in
        (index, councils, council, vote) and the 404 page are templates, not pages of their own: their files are
        not found here. "/about.html" is sent, for good, to "/about"."""
        safe = Path(name).name
        stem = safe.removesuffix(".html")
        if stem in TEMPLATES:
            return not_found()
        if safe.endswith(".html") and (dist / safe).is_file():
            query = request.url.query
            return RedirectResponse(f"/{stem}" + (f"?{query}" if query else ""), status_code=301)
        if (dist / safe).is_file():
            return FileResponse(dist / safe)
        if google_tag and (dist / f"{safe}.html").is_file():
            # while measuring, the privacy notice is the measurement version (decision 36)
            built = dist / f"{measure.NOTICE if stem == 'privacy' else safe}.html"
            return HTMLResponse(as_sent(built.read_text(encoding="utf-8")))
        if (dist / f"{safe}.html").is_file():
            return FileResponse(dist / f"{safe}.html", media_type="text/html")
        return not_found()

    def not_found() -> Response:
        missing = dist / "404.html"
        if missing.exists():
            return HTMLResponse(as_sent(missing.read_text(encoding="utf-8")), status_code=404)
        raise HTTPException(404, "Not found.")

    return app
