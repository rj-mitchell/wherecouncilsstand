/** The home page: ask a question, read a checked briefing (family/BRIEFINGS.md in the charity's repository). A saved
 * briefing (/b/<id>) is shown the same way, finished at once. While a new briefing is written, the wait shows its
 * stages from the stream's real events in order; when it is done, the record sits beside it on wide screens and opens
 * in a sheet from a chip on narrower ones.
 *
 * The page has two places for the app (index.html; decision 43): the heading and the question box in #app, and
 * everything after the checking panel (the line on what the record holds, the questions to try, the briefing) in
 * #app-rest. The panel between them is the page's own HTML, the same with and without scripts. A saved briefing's page
 * (/b/<id>) hides the panel and draws everything in #app, the briefing first and the question box after it. */
import { StrictMode, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type FocusEvent, type FormEvent,
  type MouseEvent } from "react";
import { createPortal } from "react-dom";
import { createRoot } from "react-dom/client";
import "./styles.css";
import { ask, getBriefing, getCouncils, getMeta, type Answer, type AskEvent, type Meta, type Plan, type SourceCard,
  type TopicRef } from "./api";
import { checkCounts, citedSources, countsSentence, flagged, quotations, quotedFrom, type Evidence } from "./checked";
import { BriefingText, CheckDetails, CheckStrip, type Checking } from "./components/Briefing";
import { PlanChips } from "./components/PlanChips";
import { RecordPanel, Sheet } from "./components/Record";
import { AskSister, writtenBriefing } from "./components/Sister";
import { Sources } from "./components/Sources";
import { Statements } from "./components/Statements";
import { CHECKING, CheckingLine, Found, Pile, PlanRead, Spines, Stages } from "./components/Wait";
import { drawConnector as drawLine, WIDE } from "./connector";
import { briefingTitle, longDate, markNav, monthYear, number, setTitle } from "./format";

type State = {
  question: string;
  phase: "idle" | "reading" | "finding" | "writing" | "checking" | "done" | "error";
  plan: Plan | null;
  sources: SourceCard[];
  evidence: Evidence | null;
  text: string;
  answer: Answer | null;
  note: string | null;
  error: string | null;
  briefingId: string | null;
  cached: boolean;
  savedAt: string | null;
  /** the sources cited so far as the text streams, from its citation events */
  lit: number[];
  /** a saved topic briefing's topic (decision 35), whose question is the topic's own */
  topic: TopicRef | null;
};

/** What the reader asks for, chosen under the question box (decision 43), and what each choice sends to the server:
 * a summary briefing, the longer detailed one (the server's "comprehensive" mode), or the sources with no briefing
 * written. Sources only is asked for as the summary's search, as the "Sources only" button did by default. */
type Kind = "summary" | "detailed" | "sources";
const SENDS: Record<Kind, { mode: "summary" | "comprehensive"; sources_only: boolean }> = {
  summary: { mode: "summary", sources_only: false },
  detailed: { mode: "comprehensive", sources_only: false },
  sources: { mode: "summary", sources_only: true },
};
const KINDS: [Kind, string, string][] = [
  ["summary", "Executive summary", "(AI)"],
  ["detailed", "Detailed briefing", "(AI, longer)"],
  ["sources", "Sources only", "(no AI)"],
];
/** Said under the box, and once in the status region, when Ask is pressed with no question in it. */
const TYPE_FIRST = "Type a question first.";
// the tab's title while a briefing is made (decision 57): " | Where Councils Stand" follows each
const TITLE_SEARCHING = "Searching the record…";
const TITLE_WRITING = "Writing…";
const TITLE_READY = "✓ Briefing ready";

const EMPTY: State = { question: "", phase: "idle", plan: null, sources: [], evidence: null, text: "", answer: null,
  note: null, error: null, briefingId: null, cached: false, savedAt: null, lit: [], topic: null };

function apply(s: State, ev: AskEvent): State {
  switch (ev.type) {
    case "plan":
      return { ...s, plan: ev.plan, phase: "finding" };
    case "sources":
      return { ...s, sources: ev.sources, evidence: (ev.evidence as Evidence) || null, phase: "writing" };
    case "text":
      return { ...s, text: s.text + ev.text };
    case "citation": {
      const n = s.sources[Number(ev.search_result_index)]?.n;
      return n === undefined || s.lit.includes(n) ? s : { ...s, lit: [...s.lit, n] };
    }
    case "progress":
      return ev.step === "checking" ? { ...s, phase: "checking" } : s;
    case "final":
      return { ...s, answer: ev.answer, note: ev.note || null, briefingId: ev.briefing_id || s.briefingId,
        cached: !!ev.cached, phase: "done" };
    case "error":
      return { ...s, error: ev.message, phase: "error" };
    default:
      return s;
  }
}

/** The wait, as it stands: whether it is shown, for which choice, its stage, the cards dealt into the pile, whether
 * the checks are running (from the server's progress event until the final one), the checks' results running up
 * (null until the final event), and the cards whose citations have been checked. */
type Wait = { live: boolean; sourcesOnly: boolean; stage: number; dealt: number; checking: boolean;
  run: (Checking & { citations: number; quotes: number }) | null; checked: number[] };
const NO_WAIT: Wait = { live: false, sourcesOnly: false, stage: -1, dealt: 0, checking: false, run: null, checked: [] };

const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const canHover = () => matchMedia("(hover: hover)").matches;

function useMedia(query: string): boolean {
  const [on, setOn] = useState(() => matchMedia(query).matches);
  useEffect(() => {
    const m = matchMedia(query);
    const change = () => setOn(m.matches);
    m.addEventListener("change", change);
    return () => m.removeEventListener("change", change);
  }, [query]);
  return on;
}

/** The chip a pointer or focus event happened on, if any. */
const chipOf = (e: { target: EventTarget }) => (e.target as HTMLElement).closest?.<HTMLElement>(".wts-chip") || null;

function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [names, setNames] = useState<Record<string, string>>({});
  const [question, setQuestion] = useState(() => new URLSearchParams(location.search).get("q") || "");
  const [kind, setKind] = useState<Kind>("summary");
  const [hint, setHint] = useState(false); // Ask pressed with no question typed
  const [s, setS] = useState<State>(EMPTY);
  const [wait, setWait] = useState<Wait>(NO_WAIT);
  const [said, setSaid] = useState("");
  const [active, setActive] = useState<{ n: number; seg: number | null; chip: HTMLElement | null } | null>(null);
  const [settling, setSettling] = useState(false);
  const [sheet, setSheet] = useState<{ n: number; seg: number | null } | null>(null);
  const wide = useMedia(WIDE);
  const abort = useRef<AbortController | null>(null);
  const resultRef = useRef<HTMLDivElement>(null);
  const gridRef = useRef<HTMLDivElement>(null);
  const textRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const pileRef = useRef<HTMLDivElement>(null);
  const timers = useRef<number[]>([]);
  const dealing = useRef<number | null>(null);
  const pinnedUntil = useRef(0);
  const sheetChip = useRef<HTMLElement | null>(null);
  const questionRef = useRef<HTMLTextAreaElement>(null);
  // the second place for the app, after the checking panel; emptied of the server's text before the app started
  const rest = useMemo(() => document.getElementById("app-rest"), []);
  // a saved briefing's own address (/b/<id>): the briefing comes first, and the question box after it, as on Where
  // MPs Stand (the UX audit of December 2026)
  const saved = useMemo(() => /^\/b\/[\w-]+/.test(location.pathname), []);

  const later = (f: () => void, ms: number) => timers.current.push(window.setTimeout(f, ms));

  /* The tab's title says how a briefing is getting on, so a reader in another tab sees when it is ready: "Searching
   * the record…", "Writing…", then "✓ Briefing ready", and the briefing's own title again once they are back on the
   * page (the owner, 5 December 2026; decision 57). */
  const normalTitle = useRef("");
  const titleBack = useRef<(() => void) | null>(null);
  const keepTitle = (title: string) => {
    titleBack.current?.();
    titleBack.current = null;
    setTitle(title);
  };
  const readyTitle = () => {
    keepTitle(TITLE_READY);
    let timer = 0;
    const back = () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", seen);
      if (document.title.startsWith(TITLE_READY)) setTitle(normalTitle.current);
    };
    const seen = () => {
      if (!document.hidden) timer = window.setTimeout(back, 3000);
    };
    document.addEventListener("visibilitychange", seen);
    seen();
    titleBack.current = () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", seen);
    };
  };
  useEffect(() => () => titleBack.current?.(), []);
  const stopTimers = () => {
    timers.current.forEach(clearTimeout);
    timers.current = [];
    if (dealing.current !== null) clearInterval(dealing.current);
    dealing.current = null;
  };
  useEffect(() => stopTimers, []);

  useEffect(() => {
    getMeta().then(setMeta).catch(() => setMeta(null));
    getCouncils()
      .then((d) => setNames(Object.fromEntries(d.councils.map((c) => [c.gss, c.name]))))
      .catch(() => undefined);
    const shared = location.pathname.match(/^\/b\/([\w-]+)/);
    if (shared) {
      getBriefing(shared[1])
        .then((b) => {
          let st: State = { ...EMPTY, question: b.question, phase: "reading", savedAt: b.at, topic: b.topic || null };
          for (const ev of b.events) st = apply(st, ev);
          setS({ ...st, briefingId: b.id });
          setQuestion(b.question);
          setTitle(briefingTitle(b.at));
        })
        .catch((e: Error) => setS({ ...EMPTY, phase: "error", error: e.message }));
    }
  }, []);

  // the home page's proof of the checking is for the home page: not under a briefing
  useEffect(() => {
    document.getElementById("proof")?.toggleAttribute("hidden", saved || s.phase !== "idle");
  }, [saved, s.phase]);

  // ---------- the wait ----------

  /** 2. The records found arrive as cards, one at a time (at once with reduced motion); the next event finishes
   * dealing at once. */
  function deal(total: number) {
    if (dealing.current !== null) clearInterval(dealing.current);
    dealing.current = null;
    if (reduced() || total === 0) {
      setWait((w) => ({ ...w, dealt: total }));
      return;
    }
    setWait((w) => ({ ...w, dealt: 1 }));
    let k = 1;
    dealing.current = window.setInterval(() => {
      k += 1;
      setWait((w) => ({ ...w, dealt: Math.min(total, k) }));
      if (k >= total && dealing.current !== null) {
        clearInterval(dealing.current);
        dealing.current = null;
      }
    }, 45);
  }
  function dealtAll(total: number) {
    if (dealing.current !== null) clearInterval(dealing.current);
    dealing.current = null;
    setWait((w) => ({ ...w, dealt: total }));
  }

  /** 4. The finished briefing is shown at once; the strip's counts run up through the real results, passage by
   * passage, each quotation taking its highlight in turn. 5. Then the pile settles into the record. */
  function check(answer: Answer) {
    const segs = answer.segments || [];
    const c = checkCounts(answer);
    const quotes = quotations(segs);
    const steps = segs.map((seg, i) => [seg, i] as const).filter(([seg]) => seg.status === "cited");
    if (reduced() || !steps.length) {
      // without movement: the results at once, in the same stage
      setWait((w) => ({ ...w, stage: 3, checking: false, run: { citations: c.citations_matched, quotes: c.quotes_found,
        upTo: segs.length, flash: null } }));
      later(() => finish(answer), reduced() ? 400 : 0);
      return;
    }
    setWait((w) => ({ ...w, stage: 3, checking: false, run: { citations: 0, quotes: 0, upTo: -1, flash: null } }));
    const stepMs = Math.min(110, 2400 / steps.length);
    let cit = 0, qt = 0;
    const done: number[] = [];
    steps.forEach(([seg, i], j) => {
      cit = Math.min(c.citations_matched, cit + (seg.sources || []).length);
      const found = quotes[i].filter((q) => q.endsHere && !q.missing && q.sources.length && !flagged(seg)).length;
      qt = Math.min(c.quotes_found, qt + found);
      if (found) for (const n of seg.sources || []) if (!done.includes(n)) done.push(n);
      const at = { citations: cit, quotes: qt, upTo: i, flash: i }, cards = [...done];
      later(() => setWait((w) => ({ ...w, run: at, checked: cards })), 250 + j * stepMs);
    });
    later(() => finish(answer), 250 + steps.length * stepMs + 500);
  }

  /** The end of the wait: the strip as it stays, the counts said once, and on wide screens the record beside it. */
  function finish(answer: Answer | null) {
    stopTimers();
    setWait(NO_WAIT);
    if (answer && !answer.no_records) {
      setSaid(countsSentence(answer));
      if (matchMedia(WIDE).matches && !reduced()) {
        setSettling(true);
        later(() => setSettling(false), 600);
      }
    }
  }

  function handle(ev: AskEvent, before: State, after: State, sourcesOnly: boolean) {
    if (ev.type === "plan") {
      setWait((w) => ({ ...w, stage: 1 }));
      setSaid("Searching the record.");
    } else if (ev.type === "sources") {
      setWait((w) => ({ ...w, stage: Math.max(w.stage, 1) }));
      deal(after.sources.length);
    } else if ((ev.type === "text" || ev.type === "citation") && before.text === "" && !before.lit.length) {
      dealtAll(after.sources.length);
      setWait((w) => ({ ...w, stage: 2 }));
      if (!sourcesOnly) keepTitle(TITLE_WRITING);
      setSaid(after.sources.length === 1 ? "Writing the briefing from this one record only."
        : `Writing the briefing from these ${after.sources.length} records only.`);
    } else if (ev.type === "progress" && ev.step === "checking") {
      // 4. the text is written and the checks have begun: the checking line until the final event, said once
      dealtAll(after.sources.length);
      setWait((w) => ({ ...w, stage: 3, checking: true }));
      setSaid(CHECKING);
    } else if (ev.type === "final") {
      const a = ev.answer;
      if (a && !a.no_records) {
        readyTitle();
        dealtAll(after.sources.length);
        // already said when the server said the checks had begun (a cached briefing's replay has no such event)
        if (before.phase !== "checking") setSaid("Checking every citation and quotation.");
        check(a);
        // on a phone the strip can be below the screen while the cards fill it: brought into view, but only from
        // above, so a reader already further down is not moved
        requestAnimationFrame(() => {
          const strip = document.getElementById("check");
          if (strip && strip.getBoundingClientRect().top > innerHeight)
            strip.scrollIntoView({ block: "nearest", behavior: reduced() ? "auto" : "smooth" });
        });
      } else if (!a && after.sources.length) {
        keepTitle(normalTitle.current);
        // sources only (or no briefing could be written): the records dealt in full, then the list of sources
        setWait((w) => ({ ...w, sourcesOnly: true, stage: 2 }));
        setSaid(`${after.sources.length} records found. ${sourcesOnly ? "Sources only: no" : "No"} briefing was written.`);
        const end = () => (dealing.current !== null ? later(end, 100) : later(() => finish(null), 900));
        end();
      } else {
        keepTitle(normalTitle.current);
        finish(null);
        setSaid(a?.no_records ? "No records found." : ev.note || "");
      }
    } else if (ev.type === "error") {
      keepTitle(normalTitle.current);
      finish(null);
      setSaid(ev.message);
    }
  }

  async function run(q: string, as: Kind) {
    if (q.trim().length < 3) return;
    const sends = SENDS[as], sourcesOnly = sends.sources_only;
    abort.current?.abort();
    const ctrl = new AbortController();
    abort.current = ctrl;
    stopTimers();
    setActive(null);
    setSheet(null);
    let st: State = { ...EMPTY, question: q, phase: "reading" };
    setS(st);
    setWait({ ...NO_WAIT, live: true, sourcesOnly, stage: 0 });
    setSaid("Reading the question.");
    normalTitle.current = briefingTitle(new Date().toISOString());
    keepTitle(TITLE_SEARCHING);
    if (location.pathname !== "/") history.replaceState(null, "", "/");
    requestAnimationFrame(() => resultRef.current?.focus());
    try {
      await ask({ question: q, ...sends }, (ev) => {
        const before = st;
        st = apply(st, ev);
        setS(st);
        if (!ctrl.signal.aborted) handle(ev, before, st, sourcesOnly);
      }, ctrl.signal);
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        keepTitle(normalTitle.current);
        finish(null);
        setS({ ...st, phase: "error", error: (e as Error).message });
        setSaid((e as Error).message);
      }
    }
  }

  /** Ask, by the button or the Enter key: with no question typed, the box says so and takes the focus. */
  function submit(e?: FormEvent<HTMLFormElement>) {
    e?.preventDefault();
    if (busy) return;
    if (question.trim().length < 3) {
      setHint(true);
      setSaid(TYPE_FIRST);
      questionRef.current?.focus();
      return;
    }
    setHint(false);
    run(question, kind);
  }

  // ---------- the finished briefing and the record beside it ----------

  const answer = s.answer && !s.answer.no_records ? s.answer : null;
  const byN = useMemo(() => Object.fromEntries(s.sources.map((x) => [x.n, x])), [s.sources]);
  const quoted = useMemo(() => (answer ? quotedFrom(answer) : {}), [answer]);
  const cited = useMemo(() => (answer ? citedSources(answer).filter((n) => byN[n]) : []), [answer, byN]);
  const panel = !!answer && !wait.live && wide && cited.length > 0;

  /** A line from the chosen chip's line of text to its passage, across the gutter. */
  const drawConnector = useCallback((chip: HTMLElement | null) => {
    drawLine(svgRef.current, gridRef.current, textRef.current, chip);
  }, []);

  // open from the start on the first source, as the text cites them
  useEffect(() => {
    if (!panel) {
      if (!answer) setActive(null);
      return;
    }
    if (active && byN[active.n]) return;
    const first = textRef.current?.querySelector<HTMLElement>(".wts-chip");
    setActive({ n: first ? Number(first.dataset.source) : cited[0], seg: first ? Number(first.dataset.seg) : null, chip: null });
  }, [panel, answer, cited, byN, active]);

  // the chosen chip marked, and joined to its passage
  useLayoutEffect(() => {
    for (const c of textRef.current?.querySelectorAll<HTMLElement>(".wts-chip") || []) {
      const on = !!active && panel && Number(c.dataset.source) === active.n && (!active.chip || c === active.chip);
      c.setAttribute("aria-current", String(on));
    }
    drawConnector(panel ? active?.chip || null : null);
  }, [active, panel, drawConnector, answer]);

  // as the reader scrolls a wide screen, the chip nearest the upper third of the window leads, unless they have just
  // chosen one
  useEffect(() => {
    if (!panel) return;
    let ticking = false;
    const onScroll = () => {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(() => {
        ticking = false;
        const chips = [...(textRef.current?.querySelectorAll<HTMLElement>(".wts-chip") || [])];
        const current = chips.find((c) => c.getAttribute("aria-current") === "true") || null;
        if (Date.now() < pinnedUntil.current) {
          drawConnector(current);
          return;
        }
        const line = innerHeight * 0.38;
        let best: HTMLElement | null = null, bd = Infinity;
        for (const c of chips) {
          const r = c.getBoundingClientRect();
          const d = Math.abs(r.top - line);
          if (r.bottom > 0 && r.top < innerHeight && d < bd) {
            bd = d;
            best = c;
          }
        }
        if (best && best !== current) setActive({ n: Number(best.dataset.source), seg: Number(best.dataset.seg), chip: best });
        else drawConnector(current);
      });
    };
    const onResize = () => drawConnector(textRef.current?.querySelector<HTMLElement>('.wts-chip[aria-current="true"]') || null);
    addEventListener("scroll", onScroll, { passive: true });
    addEventListener("resize", onResize);
    return () => {
      removeEventListener("scroll", onScroll);
      removeEventListener("resize", onResize);
    };
  }, [panel, drawConnector]);

  // a sheet is for narrower screens: widening the window closes it
  useEffect(() => {
    if (wide) setSheet(null);
  }, [wide]);

  function choose(chip: HTMLElement, pin: number) {
    pinnedUntil.current = Date.now() + pin;
    setActive({ n: Number(chip.dataset.source), seg: Number(chip.dataset.seg), chip });
  }
  function onChipClick(e: MouseEvent) {
    const chip = chipOf(e);
    if (!chip || !answer) return;
    if (matchMedia(WIDE).matches) {
      if (wait.live) finish(answer); // the checks' results shown at once
      choose(chip, 4000);
    } else {
      sheetChip.current = chip;
      setSheet({ n: Number(chip.dataset.source), seg: Number(chip.dataset.seg) });
    }
  }
  function onChipFocus(e: FocusEvent) {
    const chip = chipOf(e);
    if (chip && panel) choose(chip, 4000);
  }
  function onChipHover(e: MouseEvent) {
    const chip = chipOf(e);
    if (chip && panel && canHover() && chip.getAttribute("aria-current") !== "true") choose(chip, 2500);
  }
  function step(d: number) {
    if (!cited.length) return;
    const i = cited.indexOf(active?.n ?? cited[0]);
    const n = cited[(i + d + cited.length) % cited.length];
    const chip = textRef.current?.querySelector<HTMLElement>(`.wts-chip[data-source="${n}"]`) || null;
    pinnedUntil.current = Date.now() + 4000;
    setActive({ n, seg: chip ? Number(chip.dataset.seg) : null, chip });
    chip?.scrollIntoView({ block: "center", behavior: reduced() ? "auto" : "smooth" });
  }
  const closeSheet = useCallback(() => {
    setSheet(null);
    sheetChip.current?.focus();
  }, []);

  // ---------- the cards in the pile, brought into view as they are cited ----------

  useEffect(() => {
    const pile = pileRef.current;
    const n = s.lit[s.lit.length - 1];
    const card = n === undefined ? null : pile?.querySelector<HTMLElement>(`.wts-card[data-source="${n}"]`);
    if (!pile || !card) return;
    // inside the pile only: the page itself does not move
    pile.scrollTop = Math.max(0, card.offsetTop - pile.offsetTop - 40);
    pile.scrollLeft = Math.max(0, card.offsetLeft - pile.offsetLeft - 40);
  }, [s.lit, wait.dealt]);
  useEffect(() => {
    // the newest card in view while they arrive
    const pile = pileRef.current;
    if (!pile || s.lit.length) return;
    pile.scrollTop = pile.scrollHeight;
    pile.scrollLeft = pile.scrollWidth;
  }, [wait.dealt, s.lit.length]);

  const t = meta?.totals;
  const busy = wait.live || ["reading", "finding", "writing", "checking"].includes(s.phase);
  const shareUrl = s.briefingId ? `${location.origin}/b/${s.briefingId}` : null;
  const written = !!answer || (!!s.text && !wait.sourcesOnly);
  const pile = wait.live && s.sources.length > 0 && wait.stage >= 1 ? (
    <Pile ref={pileRef} sources={s.sources} dealt={wait.dealt} lit={s.lit} checked={wait.checked} />
  ) : null;
  const side = (wide && pile) || (panel && active) ? (
    <aside className="wts-briefing__side" aria-label="The record beside the briefing">
      {wide && pile ? (
        <div className="record-pile">
          <p className="wts-record__title">
            The records found <span aria-hidden="true">{wait.dealt}</span>
          </p>
          {pile}
        </div>
      ) : (
        panel && active && <RecordPanel n={active.n} nowSeg={active.seg} cited={cited} byN={byN} quoted={quoted} onStep={step}
          settling={settling} />
      )}
    </aside>
  ) : null;

  /* After the checking panel: what the record holds, then the questions to try or the briefing. */
  const after = (
    <>
      {t && (
        <p className="small record">
          The record holds {number(t.meetings)} meetings and {number(t.named_votes)} named votes from{" "}
          {number(t.loaded)} councils since {monthYear(meta?.start)}
          {meta?.last_update ? <>, and was last updated on {longDate(meta.last_update.finished)}</> : null}.{" "}
          <a href="/councils">Which councils are covered</a>
        </p>
      )}

      {/* the one place the page says what it is doing, each stage once (family/BRIEFINGS.md, "The wait") */}
      <p className="wts-visually-hidden" role="status" aria-live="polite">{said}</p>

      <div ref={resultRef} tabIndex={-1} className="result">
        {s.phase === "idle" && meta && !saved && (
          <>
            <h2 className="wts-noprint">Questions to try</h2>
            <ul className="examples wts-noprint">
              {meta.examples.map((q) => (
                <li key={q}>
                  <button type="button" onClick={() => {
                      // fills the box, as on Where MPs Stand, so nothing is spent until the reader asks (decision 57)
                      setQuestion(q);
                      setHint(false);
                      questionRef.current?.focus();
                    }}>
                    {q}
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
        {s.phase !== "idle" && (
          <article className="briefing briefing--checked wts-cloth--councils" aria-labelledby="briefing-question">
            <p className="briefing-head" id="briefing-question">
              <span>
                {s.topic ? (
                  <>
                    Topic briefing, <a href={s.topic.path}>{s.topic.title}</a>: <em>{s.question}</em>
                  </>
                ) : (
                  <>
                    {s.savedAt ? "Asked by a reader" : "Your question"}: <em>{s.question}</em>
                  </>
                )}
              </span>
              <span>{longDate(s.savedAt || new Date().toISOString())}</span>
            </p>
            {s.plan && !wait.live && <PlanChips plan={s.plan} meta={meta} councilNames={names} />}
            {wait.live && <Stages stage={wait.stage} sourcesOnly={wait.sourcesOnly} />}
            <div ref={gridRef} className="wts-briefing">
              <div className="wts-briefing__main">
                {wait.live && (
                  <div className="wait">
                    {!s.plan && <Spines />}
                    {s.plan && <PlanRead plan={s.plan} regions={meta?.regions} types={meta?.types} councilNames={names} />}
                    {wait.stage >= 1 && s.sources.length > 0 && (
                      <Found evidence={s.evidence} shown={wait.dealt} total={s.sources.length} />
                    )}
                    {!wide && pile}
                    {/* only while the text is written: from the checks on, the stage list and the checking line say it */}
                    {wait.stage === 2 && !wait.sourcesOnly && (
                      <p className="wait__only">
                        {s.sources.length === 1
                          ? "Writing from this one record only. The AI may use it and nothing else."
                          : `Writing from these ${s.sources.length} records only. The AI may use these and nothing else.`}
                      </p>
                    )}
                  </div>
                )}
                {written && <p className="ai-label">Briefing written by AI</p>}
                {answer && <CheckStrip answer={answer} running={wait.run} />}
                <div ref={textRef} className="briefing-text" onClick={onChipClick} onFocus={onChipFocus}
                  onMouseOver={onChipHover}>
                  {s.answer ? (
                    <BriefingText segments={s.answer.segments} sources={s.sources} checking={wait.run} />
                  ) : (
                    s.text && <BriefingText text={s.text} cursor={wait.live && !wait.checking} />
                  )}
                </div>
                {wait.live && wait.checking && <CheckingLine />}
                {s.note && <p className="wts-note">{s.note}</p>}
                {s.error && <p className="wts-note wts-note--error">{s.error}</p>}
                {answer && (
                  <>
                    {(answer.loaded_words || 0) > 0 && (
                      <p className="wts-note wts-note--warn">
                        {answer.loaded_words === 1 ? "One word" : `${answer.loaded_words} words`} in the briefing’s own voice
                        may be loaded. Briefings are meant to report what the minutes record, in neutral words.
                      </p>
                    )}
                    {!wait.live && <CheckDetails answer={answer} found={s.sources.length} briefing={s.briefingId} />}
                    {shareUrl && !wait.live && (
                      <>
                        <p className="small">
                          Link to this briefing: <a className="wts-print-bare" href={shareUrl}>{shareUrl}</a>
                        </p>
                        <p className="small">
                          <a href={`/corrections?page=${encodeURIComponent(shareUrl)}`}>Report a problem with this briefing</a>
                        </p>
                      </>
                    )}
                  </>
                )}
                {writtenBriefing(s) && !wait.live && <AskSister site="mps" question={s.question} />}
              </div>
              {side}
              <svg className="wts-connector" ref={svgRef} aria-hidden="true" focusable="false" />
            </div>
          </article>
        )}
        {/* statements in their authors' own words beside a saved briefing (decision 22), after it, never in it */}
        {s.savedAt && s.briefingId && <Statements page={`/b/${s.briefingId}`} />}
        {!wait.live && <Sources sources={s.sources} />}
      </div>
      {sheet && byN[sheet.n] && (
        <Sheet n={sheet.n} nowSeg={sheet.seg} source={byN[sheet.n]} quoted={quoted[sheet.n]} onClose={closeSheet} />
      )}
    </>
  );

  /* The heading, the introduction and the question box: first on the home page; after the briefing on a saved
   * briefing's page, where the page's heading is the briefing's title (decision 33) */
  const Heading = saved ? "h2" : "h1";
  const top = (
    <div className="home-top">
      {/* the home page's one large heading (kit 2.8.0's wts-display); a smaller one under a saved briefing */}
      <Heading className={saved ? undefined : "wts-display"}>Council decisions, from the minutes</Heading>
      <p className="wts-lede">
        Ask about anything councils across the UK have discussed, decided or voted on at full council and cabinet, and
        England’s strategic authorities and Wales’s corporate joint committees at their boards and scrutiny committees.
      </p>
      {/* the family's question box (kit 2.5.0, briefing.css's wts-ask; decision 46) */}
      <form className="wts-ask" onSubmit={submit} role="search" aria-label="Ask a question">
        <label htmlFor="question" className="wts-visually-hidden">
          Your question
        </label>
        <textarea className="wts-field wts-ask__box" id="question" ref={questionRef} value={question} rows={2} maxLength={500}
          placeholder="Ask a question about what councils have discussed or decided"
          aria-describedby={hint ? "q-hint" : undefined}
          onChange={(e) => {
            setQuestion(e.target.value);
            if (hint) {
              setHint(false);
              setSaid((was) => (was === TYPE_FIRST ? "" : was));
            }
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }} />
        <button className="wts-button wts-ask__go" type="submit" disabled={busy}>
          {kind === "sources" ? "Find" : "Ask"}
        </button>
        <div className="wts-ask__under">
          <fieldset className="wts-ask__kind">
            <legend className="wts-visually-hidden">What to show</legend>
            {KINDS.map(([k, label, note]) => (
              <label key={k} className="wts-choice">
                <input type="radio" name="kind" value={k} checked={kind === k} onChange={() => setKind(k)} />
                <span>
                  {label} <span className="wts-ask__note">{note}</span>
                </span>
              </label>
            ))}
          </fieldset>
          {/* said by the status region below as well, the page's one place for such messages */}
          {hint && (
            <p id="q-hint" className="wts-ask__hint">
              {TYPE_FIRST}
            </p>
          )}
        </div>
      </form>
    </div>
  );

  if (saved)
    return (
      <>
        <h1 className="saved-title">{briefingTitle(s.savedAt)}</h1>
        {after}
        {top}
      </>
    );
  return (
    <>
      {top}
      {rest ? createPortal(after, rest) : after}
    </>
  );
}

markNav();
// the server's text for readers without scripts gives way to the app, in both of its places
document.getElementById("app-rest")?.replaceChildren();
createRoot(document.getElementById("app")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
