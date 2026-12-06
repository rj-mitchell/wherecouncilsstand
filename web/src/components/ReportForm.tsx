/** The report form, and the form for a statement in your own words (docs/DECISIONS.md, 9 and 22). The routes are the
 * impartiality policy's (section 7.1), and the choices, the button and the thank-you are worded as the family glossary
 * gives them for every Where They Stand site. The option values are what the service stores: a request to remove a
 * private person's details is stored as "takedown", and links ask for it as ?kind=remove (?kind=takedown still works).
 * A complaint about how the site handles the sender's information is "data-protection": the electronic way to
 * complain that the law asks for (Data Protection Act 2018, section 164A; docs/DECISIONS.md, 59). */
import { useState, type FormEvent } from "react";
import { sendReport, sendStatement } from "../api";

const MAX_WORDS = 150;
const KINDS = ["error", "unfair", "statement", "takedown", "data-protection", "other"];
const TIMES = "We reply within 5 working days, and decide within 20 working days.";
const FIRST =
  "Anything that may be unlawful or harmful is dealt with sooner, and requests to remove a private person’s details come first.";

const HINT: Record<string, string> = {
  error:
    "A fact, a date, a vote, a party, a council’s control, a coverage label, a connection between councils or a briefing that is incorrect, or that misstates the minutes.",
  unfair:
    "The record is right, but the site’s own words, labels or groupings are unfair: a loaded word, a connection without published evidence, or a grouping that suggests something the minutes don’t show.",
  statement:
    "For a councillor, a council or someone acting for them: a short statement, shown beside the item, when the record is right but you see it differently.",
  takedown: "For someone named on the site who isn’t a councillor, and wants their details removed. These requests come first.",
  "data-protection":
    "Tell us what happened. We acknowledge every complaint within 30 days, keep you told of progress and tell you the outcome.",
  other: "Anything else about the site, such as something hard to use.",
};

const QUESTION: Record<string, string> = {
  error: "What is the error?",
  unfair: "What’s unfair, and why?",
  takedown: "What would you like removed, and why?",
  "data-protection": "What happened?",
  other: "What’s the problem?",
};

export const words = (text: string) => text.split(/\s+/).filter(Boolean).length;

/** Counted as the family kit's conversion "report_sent" once a report or statement has been sent: measure.js is on
 * the page only while measurement is on (docs/DECISIONS.md, 36), and counts it only if the reader has agreed. */
function sentForMeasuring() {
  (window as { wtsMeasure?: { conversion(name: string): boolean } }).wtsMeasure?.conversion("report_sent");
}

function StatementFields({ page, setPage }: { page: string; setPage: (p: string) => void }) {
  const [name, setName] = useState("");
  const [role, setRole] = useState("");
  const [text, setText] = useState("");
  const [link, setLink] = useState("");
  const [email, setEmail] = useState("");
  const [acting, setActing] = useState(false);
  const [sent, setSent] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const n = words(text);
  const over = n > MAX_WORDS;
  const ready = page.trim() && name.trim().length >= 2 && role.trim().length >= 2 && n > 0 && !over && email.trim() && acting;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await sendStatement({ page, name, role, text, link, email, acting });
      setSent(r.id);
      sentForMeasuring();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (sent !== null)
    return (
      <p className="wts-note wts-note--ok" role="status">
        Thank you. We have your statement. Its reference is {sent}. We’ll write to you at the address you gave to
        confirm it’s you, then publish it as you wrote it or tell you why not. {TIMES}
      </p>
    );
  return (
    <form className="form-grid" onSubmit={submit} aria-describedby="statement-rules">
      <p className="small" id="statement-rules">
        Up to {MAX_WORDS} words, in your own name, about one item on the site. No defamatory or abusive content, nothing
        about a private individual or another person’s conduct, and no appeals for votes, money or support.{" "}
        <a href="/named">The rules in full</a>.
      </p>
      <div className="field">
        <label className="wts-label" htmlFor="st-page">Address of the page it’s about</label>
        <input className="wts-field" id="st-page" value={page} onChange={(e) => setPage(e.target.value)} maxLength={500} required
          aria-describedby="st-page-hint" />
        <span className="wts-hint" id="st-page-hint">
          A named vote, a council’s page or a briefing on this site: copy it from your browser’s address bar.
        </span>
      </div>
      <div className="field">
        <label className="wts-label" htmlFor="st-name">Your name, as it should be shown</label>
        <input className="wts-field" id="st-name" value={name} onChange={(e) => setName(e.target.value)} minLength={2} maxLength={200} required
          autoComplete="name" />
      </div>
      <div className="field">
        <label className="wts-label" htmlFor="st-role">Your role</label>
        <input className="wts-field" id="st-role" value={role} onChange={(e) => setRole(e.target.value)} minLength={2} maxLength={200} required
          aria-describedby="st-role-hint" autoComplete="organization-title" />
        <span className="wts-hint" id="st-role-hint">
          Shown under your name: “Councillor, Barnsley Metropolitan Borough Council”, say, or “For the council’s
          Labour group”.
        </span>
      </div>
      <div className="field">
        <label className="wts-label" htmlFor="st-text">Your statement</label>
        <textarea className="wts-field" id="st-text" required rows={8} value={text} onChange={(e) => setText(e.target.value)}
          aria-describedby="st-text-count" aria-invalid={over || undefined} />
        <span className="wts-hint word-count" id="st-text-count" data-over={over || undefined}>
          {n} of {MAX_WORDS} words{over ? `: ${n - MAX_WORDS} too many` : ""}
        </span>
      </div>
      <div className="field">
        <label className="wts-label" htmlFor="st-link">A link to the record it points to (optional)</label>
        <input className="wts-field" id="st-link" type="url" value={link} onChange={(e) => setLink(e.target.value)} maxLength={500}
          aria-describedby="st-link-hint" />
        <span className="wts-hint" id="st-link-hint">The council’s minutes or a published statement, starting https://</span>
      </div>
      <div className="field">
        <label className="wts-label" htmlFor="st-email">Your email address, to confirm it’s you</label>
        <input className="wts-field" id="st-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} maxLength={300}
          required autoComplete="email" aria-describedby="st-email-hint" />
        <span className="wts-hint" id="st-email-hint">
          An address at your council is quickest. Never shown. Used only to confirm who you are and to let you update or
          withdraw the statement; deleted three months after it is withdrawn, declined or removed.
        </span>
      </div>
      <div>
        <label className="wts-choice">
          <input type="checkbox" checked={acting} onChange={(e) => setActing(e.target.checked)} required /> I’m the
          councillor or council this is about, or I act for them
        </label>
      </div>
      {error && <p className="wts-note wts-note--error" role="alert">The statement couldn’t be sent: {error}</p>}
      <p className="small">{TIMES}</p>
      <p>
        <button className="wts-button" type="submit" disabled={busy || !ready}>
          Send statement
        </button>
      </p>
    </form>
  );
}

export function ReportForm({ search }: { search: string }) {
  const params = new URLSearchParams(search);
  const asked = (params.get("kind") || "error").replace(/^remove$/, "takedown");
  const [kind, setKind] = useState(KINDS.includes(asked) ? asked : "error");
  const [page, setPage] = useState(params.get("page") || "");
  const [message, setMessage] = useState("");
  const [contact, setContact] = useState("");
  const [sent, setSent] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await sendReport({ kind, page, message, contact });
      setSent(r.id);
      sentForMeasuring();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (sent !== null)
    return (
      <p className="wts-note wts-note--ok" role="status">
        Thank you. We have your report. Every report is read by a person, and spotting mistakes is how the record stays
        right. Its reference is {sent}. {TIMES} {FIRST}
      </p>
    );
  const choose = (
    <div className="field">
      <label className="wts-label" htmlFor="kind">What is wrong?</label>
      {/* the options kept short enough to show whole in the closed box on a phone; the detail is in the hint */}
      <select className="wts-field" id="kind" value={kind} onChange={(e) => setKind(e.target.value)} aria-describedby="kind-hint">
        <option value="error">An error</option>
        <option value="unfair">An unfair description</option>
        <option value="statement">A statement in your own words</option>
        <option value="takedown">Remove a private person’s details</option>
        <option value="data-protection">A complaint about how we handle your information</option>
        <option value="other">Something else</option>
      </select>
      <span className="wts-hint" id="kind-hint">
        {HINT[kind]}
      </span>
    </div>
  );
  if (kind === "statement")
    return (
      <div className="form-grid">
        {choose}
        <StatementFields page={page} setPage={setPage} />
      </div>
    );
  return (
    <form className="form-grid" onSubmit={submit}>
      {choose}
      <div className="field">
        <label className="wts-label" htmlFor="page">Address of the page or briefing (if there is one)</label>
        <input className="wts-field" id="page" value={page} onChange={(e) => setPage(e.target.value)} maxLength={500} />
      </div>
      <div className="field">
        <label className="wts-label" htmlFor="message">{QUESTION[kind]}</label>
        <textarea className="wts-field" id="message" required minLength={5} maxLength={5000} rows={6} value={message}
          onChange={(e) => setMessage(e.target.value)} />
      </div>
      <div className="field">
        <label className="wts-label" htmlFor="contact">Your email address, if you’d like a reply (optional)</label>
        <input className="wts-field" id="contact" type="email" value={contact} onChange={(e) => setContact(e.target.value)} maxLength={300}
          aria-describedby="contact-hint" />
        <span className="wts-hint" id="contact-hint">Used only to reply, and deleted when the report is dealt with.</span>
      </div>
      {error && <p className="wts-note wts-note--error">The report couldn’t be sent: {error}</p>}
      <p>
        <button className="wts-button" type="submit" disabled={busy || message.trim().length < 5}>
          Send report
        </button>
      </p>
    </form>
  );
}
