/** One named vote: who voted which way, with their party on the date, and the passage it was read from. */
import { type ReactNode, useState } from "react";
import "./styles.css";
import { drawWhenLoaded } from "./draw";
import { getVote, type VotePage } from "./api";
import { Statements } from "./components/Statements";
import { CautionMark, VoteLinks, voteHref } from "./components/VoteLinks";
import { Mark, Tally } from "./components/VoteMarks";
import {
  CAUTION_SHOW,
  CAUTION_TITLE,
  CAUTION_WARNING,
  DECISION_VOTE,
  KIND_LABEL,
  SCANNED_VOTE,
  longDate,
  markNav,
  setTitle,
  sideLabel,
  voteOn,
} from "./format";

/** A vote shown behind a health warning (decision 81): the same warning for every such vote, a link to the minutes,
 * and a button that shows the names and counts (``children``), which stay out of view until it is pressed. Any other
 * vote's names and counts are shown as they are. */
function Caution({ v, children }: { v: VotePage; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  if (!v.caution) return <>{children}</>;
  return (
    <>
      <div className="wts-note wts-note--warn caution">
        <p className="wts-note__title">{CAUTION_TITLE}</p>
        <p>{CAUTION_WARNING}</p>
        <p>
          <a href={v.url} data-wts-conversion="source_opened">
            {v.decision_record ? "The item on the council’s own site" : "The item in the council’s own minutes"}
          </a>
        </p>
        <button
          type="button"
          className="wts-button wts-button--secondary"
          aria-expanded={open}
          aria-controls="vote-record"
          onClick={() => setOpen(!open)}
        >
          {open ? "Hide the vote" : CAUTION_SHOW}
        </button>
      </div>
      <div id="vote-record" className="caution-record" hidden={!open}>
        {children}
      </div>
    </>
  );
}

function Vote({ v, id }: { v: VotePage; id: string }) {
  return (
    <>
      <p className="meta">
        <a href={`/councils/${v.gss}`}>{v.council}</a>
      </p>
      <h1>{v.heading || v.item || "Named vote"}</h1>
      <p className="wts-lede">
        {KIND_LABEL[v.kind] || v.committee}, {longDate(v.date)}
        {`: a named vote${voteOn(v.question)}`}
        {v.outcome ? `, ${v.outcome}` : ""}.
      </p>
      <Caution v={v}>
        <p>
          <Tally counts={v.counts} question={v.question} partial={v.partial} />
        </p>
        <p className="small">
          {v.joint
            ? "No single party controls a corporate joint committee. Each member’s party is the one their home council recorded for them at the time, where the site has it."
            : v.is_authority
            ? `The authority’s mayor on the date: ${(v.control || "not recorded").replace(/^Mayor: /, "")} (a strategic authority isn’t run by a party). Each member’s party is the one their home council recorded for them at the time, where the site has it; otherwise the authority’s.`
            : `Party in overall control of the council on the date: ${v.control || "not recorded"}.`}{" "}
          {v.is_authority
            ? null
            : v.party_from_lists
              ? "Each councillor’s party is the one the council recorded for them at the time or, where its record gives none, the one Open Council Data lists for them that year."
              : "Each councillor’s party is the one the council recorded for them at the time."}
        </p>
        {v.partial && (
          <p className="wts-note">
            Only one side of this vote could be read from the minutes. The others may be recorded in a form that couldn’t be
            read, or not at all.
          </p>
        )}
        <div className="vote-sides">
          {(["for", "against", "abstain"] as const).map((side) => {
            const members = v.members.filter((m) => m.side === side);
            if (!members.length) return null;
            return (
              <section key={side} className="vote-side">
                <h2>
                  <Mark side={side} />
                  {sideLabel(side, v.question)} ({members.length})
                </h2>
                <ul>
                  {members.map((m, i) => (
                    <li key={i}>
                      {m.name}
                      {m.party ? <span className="muted"> ({m.party})</span> : <span className="muted"> (not matched to a member)</span>}
                    </li>
                  ))}
                </ul>
              </section>
            );
          })}
        </div>
      </Caution>
      {/* read from the meeting's published decisions, not minutes (decision 42): the page says so throughout */}
      <h2>From the {v.decision_record ? "decision record" : "minutes"}</h2>
      {v.from_table ? (
        <p className="small">
          The {v.decision_record ? "decision record sets" : "minutes set"} this vote out as a table, with a row or column for
          each councillor.
        </p>
      ) : (
        <blockquote className="excerpt">{v.excerpt}</blockquote>
      )}
      {v.scanned && <p className="small scanned">{SCANNED_VOTE}</p>}
      {v.decision_record && <p className="small decision-record">{DECISION_VOTE}</p>}
      <p className="small">
        <a href={v.url} data-wts-conversion="source_opened">
          {v.decision_record ? "The item on the council’s own site" : "The item in the council’s own minutes"}
        </a>
        . Names are matched to the councillors listed at the
        meeting. The names of people who aren’t councillors are removed.
      </p>
      {v.siblings && v.siblings.length > 0 && (
        <>
          <h2>Other named votes on this item</h2>
          <VoteLinks votes={v.siblings} />
        </>
      )}
      {v.same_meeting && v.same_meeting.length > 0 && (
        <>
          <h2>Other named votes at this meeting</h2>
          <VoteLinks votes={v.same_meeting} />
        </>
      )}
      {(v.earlier || v.later) && (
        <nav className="vote-steps" aria-label="Named votes before and after this one">
          <ul>
            {(
              [
                [`Earlier named vote at ${v.council}`, v.earlier],
                [`Later named vote at ${v.council}`, v.later],
              ] as const
            ).map(([what, x]) =>
              x ? (
                <li key={what}>
                  {what}: <a href={voteHref(x.vote_id)}>{x.heading || "Named vote"}</a>
                  <CautionMark v={x} />, {longDate(x.date)}
                </li>
              ) : null,
            )}
          </ul>
        </nav>
      )}
      <p className="small">
        <a href={`/corrections?page=${encodeURIComponent(location.href)}`}>Report a problem with this vote</a>, or see{" "}
        <a href="/named">If you’re named on this site</a>.
      </p>
      <Statements page={`/votes/${id}`} />
    </>
  );
}

markNav();
const id = decodeURIComponent(location.pathname.split("/")[2] || "");
drawWhenLoaded(
  () =>
    getVote(id).then((v) => {
      setTitle(v.title || `${v.item || "Named vote"}, ${v.council}`);
      return v;
    }),
  (v) => <Vote v={v} id={id} />,
  (message) => (
    <>
      <h1>Named vote</h1>
      <p className="wts-note wts-note--error">{message}</p>
    </>
  ),
  "Getting the vote",
);
