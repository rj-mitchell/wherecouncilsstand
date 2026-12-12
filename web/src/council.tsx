/** One council, or one strategic authority: coverage, the party in control over time (an authority's mayors),
 * members, named votes and recent meetings, and the links between authorities and their councils. */
import type { ReactNode } from "react";
import "./styles.css";
import { drawWhenLoaded } from "./draw";
import { getCouncil, type CouncilPage } from "./api";
import { SISTERS, SisterLinks, Spine } from "./components/Sister";
import { Statements } from "./components/Statements";
import { byYear, CautionMark, VoteLinks, voteAnchor, voteHref } from "./components/VoteLinks";
import { Tally } from "./components/VoteMarks";
import {
  KIND_LABEL,
  MINUTES_GAP,
  NO_MINUTES_BUT_DECISIONS,
  longDate,
  markNav,
  monthYear,
  number,
  partyColour,
  setTitle,
  voteOn,
} from "./format";

/** named votes set out in full; the rest are listed by year (api/plaintext.py, LATEST) */
const LATEST = 25;
const AUTHORITY = "strategic_authority";

/** A council that is being replaced, and a new one that takes over from others (decision 39). */
function Succession({ c }: { c: CouncilPage }) {
  const today = new Date().toISOString().slice(0, 10);
  const list = (rows: { gss: string; name: string }[], join: string) =>
    rows.map((s, i) => (
      <span key={s.gss}>
        {i > 0 && join}
        <a href={`/councils/${encodeURIComponent(s.gss)}`}>{s.name}</a>
      </span>
    ));
  return (
    <>
      {c.ends && c.ends.successors.length > 0 && (
        <p>
          This council {c.ends.on <= today ? "was replaced" : "is to be replaced"} on {longDate(c.ends.on)} by{" "}
          {list(c.ends.successors, " and ")}. Its record stays here.
        </p>
      )}
      {c.takes_over && c.takes_over.from.length > 0 && (
        <p>
          It {c.takes_over.on <= today ? "took over" : "takes over"} on {longDate(c.takes_over.on)} from{" "}
          {list(c.takes_over.from, ", ")}.
        </p>
      )}
    </>
  );
}

/** "Part of: West Yorkshire Combined Authority" on a council's page. */
function PartOf({ c }: { c: CouncilPage }) {
  const links = c.authorities || [];
  if (!links.length) return null;
  return (
    <p className="part-of">
      Part of:{" "}
      {links.map((a, i) => (
        <span key={a.gss}>
          {i > 0 && ", "}
          <a href={`/councils/${encodeURIComponent(a.gss)}`}>{a.name}</a>
          {a.role === "constituent" ? "" : ` (${a.role_name.toLowerCase()})`}
        </span>
      ))}
    </p>
  );
}

/** The latest named votes in full (api/plaintext.py, latest_votes). */
function LatestVotes({ c }: { c: CouncilPage }) {
  return (
    <ol className="vote-list">
      {c.votes.slice(0, LATEST).map((v) => (
        <li key={v.vote_id} id={voteAnchor(v.vote_id)} className={`vote-item wts-keep ${v.kind}`}>
          <span className="vote-item__n">{v.number}</span>
          <div>
            <h3>
              <a href={voteHref(v.vote_id)}>{v.heading || v.item || "Named vote"}</a>
              <CautionMark v={v} />
            </h3>
            <p className="meta">
              {KIND_LABEL[v.kind] || v.committee}, {longDate(v.date)}
              {v.question ? `, a named vote${voteOn(v.question)}` : ""}
              {v.outcome ? `, ${v.outcome}` : ""}
            </p>
            <Tally counts={v.counts} question={v.question} partial={v.partial} />
            {v.partial && <p className="small">Only one side could be read from the minutes.</p>}
          </div>
        </li>
      ))}
    </ol>
  );
}

/** A council's first section (the research plan of 8 December 2026, C2): its latest meeting, with its date, and its
 * latest named votes, so that "what did my council decide this month" lands here (api/plaintext.py, recent_first). */
function RecentFirst({ c, whose }: { c: CouncilPage; whose: string }) {
  const last = c.recent[0];
  return (
    <section className="recent-first" aria-labelledby="recent">
      <h2 id="recent">Recent decisions and named votes</h2>
      {last && (
        <p>
          Latest meeting: <a href={last.url} data-wts-conversion="source_opened">{last.committee}</a>, {longDate(last.date)}
          {last.items_with_minutes ? "" : (
            <span className="muted">
              {" "}
              ({last.decisions ? NO_MINUTES_BUT_DECISIONS : MINUTES_GAP[last.gap || "unknown"] || MINUTES_GAP.unknown})
            </span>
          )}
          . <a href="#meetings">The latest meetings</a>.
        </p>
      )}
      {c.votes.length === 0 ? (
        <p className="small">No named votes were found in {whose}.</p>
      ) : (
        <>
          <p className="small">
            {c.votes.length > LATEST ? `The latest ${LATEST} named votes, newest first. ` : "Newest first. "}
            <a href="#votes-by-year">Every named vote, by year</a>.
          </p>
          <LatestVotes c={c} />
        </>
      )}
    </section>
  );
}

/** The latest named votes in full, then every named vote by year, each a plain link (as the server's readable text
 * has them, api/plaintext.py), so that search engines and readers can reach every vote without a button. On a
 * council's page the latest are in its first section (``RecentFirst``). */
function Votes({ c, whose, latestElsewhere = false }: { c: CouncilPage; whose: string; latestElsewhere?: boolean }) {
  const budget = c.votes.filter((v) => v.budget);
  // each vote's id once on the page: in the latest votes, or else in the list by year (api/plaintext.py, vote_anchor)
  const anchored = new Set(c.votes.slice(LATEST).map((v) => v.vote_id));
  return (
    <>
      {budget.length > 0 && (
        <section>
          <h2 id="budget-votes">Budget and council tax votes, year by year</h2>
          <p className="small">Named votes on agenda items about the budget, council tax or a precept.</p>
          {byYear(budget).map(([year, votes]) => (
            <div key={year}>
              <h3>{year}</h3>
              <VoteLinks votes={votes} />
            </div>
          ))}
        </section>
      )}
      {!(latestElsewhere && c.votes.length === 0) && <h2 id="named-votes">Named votes ({number(c.votes.length)})</h2>}
      {c.votes.length === 0 ? (
        !latestElsewhere && <p className="small">No named votes were found in {whose}.</p>
      ) : (
        <>
          {!latestElsewhere && c.votes.length > LATEST && <p className="small">The latest {LATEST}, then every named vote by year.</p>}
          {!latestElsewhere && <LatestVotes c={c} />}
          <h2 id="votes-by-year">Every named vote, by year</h2>
          {byYear(c.votes).map(([year, votes], i) => (
            <details key={year} className="vote-year" open={i === 0}>
              <summary>
                {year}: {number(votes.length)} named {votes.length === 1 ? "vote" : "votes"}
              </summary>
              <VoteLinks votes={votes} anchored={anchored} />
            </details>
          ))}
        </>
      )}
    </>
  );
}

function ByYear({ c, kinds }: { c: CouncilPage; kinds: (keyof CouncilPage["by_year"][number])[] }) {
  return (
    <section>
      <h2 id="meetings-by-year">Meetings by year</h2>
      <div className="table-wrap narrow">
        <table>
          <thead>
            <tr>
              <th>Year</th>
              {kinds.map((k) => (
                <th key={k} className="num">
                  {KIND_LABEL[k]}
                </th>
              ))}
              <th className="num">With minutes</th>
            </tr>
          </thead>
          <tbody>
            {c.by_year.map((y) => (
              <tr key={y.year}>
                <td>{y.year}</td>
                {kinds.map((k) => (
                  <td key={k} className="num">
                    {y[k]}
                  </td>
                ))}
                <td className="num">{y.with_minutes}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

/** On the page of a council or authority whose coverage is partial: the share of its meetings read and why the rest
 * weren't, as the councils page gives them (the server writes the same: api/plaintext.py, partial_note). */
function PartialNote({ c }: { c: CouncilPage }) {
  if (c.coverage !== "partial") return null;
  // the share is said only where some meetings weren't read (api/plaintext.py, partial_text)
  const share = Math.round((c.with_minutes || 0) * 100);
  return (
    <p className="wts-note">
      {share < 100
        ? `Partial coverage: minutes were read for ${share}% of ${number(c.meetings || 0)} ${c.meetings === 1 ? "meeting" : "meetings"}. `
        : "Partial coverage. "}
      {c.reasons.join(" ")}
    </p>
  );
}

function Recent({ c }: { c: CouncilPage }) {
  return (
    <section>
      <h2 id="meetings">Latest meetings</h2>
      <ul className="timeline">
        {c.recent.map((m) => (
          <li key={m.url}>
            <span>{longDate(m.date)}</span>
            <span>
              <a href={m.url} data-wts-conversion="source_opened">{m.committee}</a>
              {m.items_with_minutes ? "" : (
                <span className="muted">
                  {" "}
                  ({m.decisions ? NO_MINUTES_BUT_DECISIONS : MINUTES_GAP[m.gap || "unknown"] || MINUTES_GAP.unknown})
                </span>
              )}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** The MPs whose seats overlap the council or authority, on Where MPs Stand (decision 31), as the server writes them
 * (api/plaintext.py, mps_text): under that site's name and its spine from the family kit. */
function Seats({ c }: { c: CouncilPage }) {
  const seats = c.mps?.seats || [];
  if (!seats.length) return null;
  const whose = c.type === AUTHORITY ? "authority" : "council";
  const site = SISTERS.mps.name;
  return (
    <section className="seats" aria-labelledby="mps-heading">
      <h2 id="mps-heading">MPs whose seats overlap this {whose}</h2>
      <div className="sister">
        <Spine site="mps" />
        <div>
          <p className="sister-name">On {site}</p>
          <p className="small">
            The {seats.length === 1 ? "Westminster constituency" : `${number(seats.length)} Westminster constituencies`}{" "}
            with at least part of a ward in this {whose}’s area, from the ONS lookup of wards to constituencies (July 2024
            boundaries), each with the MP {site} lists for it.
          </p>
          <ul className="seat-list">
            {seats.map((s) => (
              <li key={s.code}>
                {s.mp ? (
                  <>
                    <a href={s.mp.url}>{s.mp.name}</a>, {s.mp.party ? `${s.mp.party}, ` : ""}MP for {s.name}
                  </>
                ) : (
                  `${s.name}: no MP listed on ${site}`
                )}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}

/** The Local Government and Social Care Ombudsman's figures for the council, year by year, as it publishes them,
 * with its own words for what it counts, its source and its copyright; nothing ranked or compared (decision 72). As
 * the server writes them (api/plaintext.py, ombudsman_text, whose two paragraphs of text this repeats). */
function Ombudsman({ c }: { c: CouncilPage }) {
  const o = c.ombudsman;
  if (!o || !o.years.length) return null;
  const label = (year: string) => year.replace("-", "–");
  const first = label(o.years[o.years.length - 1].year);
  const last = label(o.years[0].year);
  return (
    <section className="ombudsman" aria-labelledby="ombudsman">
      <h2 id="ombudsman">Complaints to the Ombudsman</h2>
      <p>
        The Local Government and Social Care Ombudsman’s figures for complaints about this council, as it publishes
        them, for each year from April to March. Not every complaint it decides is investigated: some are not for it or
        not ready for it, and others it assesses and closes.
      </p>
      {/* On a phone each year is a block, its figures as labelled pairs (data-label; docs/DESIGN.md, "Tables") */}
      <div className="table-wrap">
        <table className="stack-table" role="table">
          <caption className="wts-vh">
            The Local Government and Social Care Ombudsman’s figures for this council, each year from April to March:
            complaints and enquiries decided, investigated and upheld, the uphold rate, and compliance with its
            recommendations
          </caption>
          <thead role="rowgroup">
            <tr role="row">
              <th scope="col" role="columnheader">Year</th>
              <th scope="col" role="columnheader" className="num">Decided</th>
              <th scope="col" role="columnheader" className="num">Investigated</th>
              <th scope="col" role="columnheader" className="num">Upheld</th>
              <th scope="col" role="columnheader" className="num">Uphold rate</th>
              <th scope="col" role="columnheader" className="num">Compliance with recommendations</th>
            </tr>
          </thead>
          <tbody role="rowgroup">
            {o.years.map((y) => (
              <tr key={y.year} role="row">
                <th scope="row" role="rowheader">{label(y.year)}</th>
                <td role="cell" className="num" data-label="Decided">{number(y.decided)}</td>
                <td role="cell" className="num" data-label="Investigated">{number(y.investigated)}</td>
                <td role="cell" className="num" data-label="Upheld">{number(y.upheld)}</td>
                <td role="cell" className="num" data-label="Uphold rate">{y.uphold_rate || "No investigations"}</td>
                <td role="cell" className="num" data-label="Compliance with recommendations">
                  {y.compliance_outcomes && y.compliance_rate
                    ? `${y.compliance_rate} of ${number(y.compliance_outcomes)}`
                    : "None recorded"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small">
        Decided: complaints and enquiries decided. Upheld: “we completed an investigation and found evidence of fault, or
        the organisation provided a suitable remedy early on”. Uphold rate: the share of the complaints it investigated
        that it upheld. Compliance with recommendations: “Cases we were satisfied the authority successfully implemented
        our recommendations to remedy the complaint”, as a share of the cases with a compliance outcome recorded in the
        year.
      </p>
      <p className="small">
        Source: the {o.publisher}’s <a href={o.data}>annual review data</a>, {first} to {last}. {o.copyright}.
        {o.page && (
          <>
            {" "}Its <a href={o.page}>page for this council</a> links to its decisions and its annual letters to the
            council.
          </>
        )}
      </p>
    </section>
  );
}

/** Two sections side by side when there are both, so the row fills the column. */
function Pair({ children }: { children: ReactNode[] }) {
  const shown = children.filter(Boolean);
  return <div className={shown.length > 1 ? "split even" : undefined}>{shown}</div>;
}

const SOURCE: Record<string, string> = {
  "home council": "home council’s record",
  authority: "the authority’s record",
  "as elected": "as elected",
  "Open Council Data": "as Open Council Data lists it",
};

/** A strategic authority's page (decisions 17 to 20). */
function Authority({ c }: { c: CouncilPage }) {
  const regions = (c.regions || []).map((r) => r.name).join(" and ") || c.region_name;
  const constituents = (c.constituents || []).filter((m) => m.role === "constituent");
  const others = (c.constituents || []).filter((m) => m.role !== "constituent");
  const mayors = c.mayors || [];
  const short = c.name.replace(/ (Mayoral )?Combined( County)? Authority$/, "");
  const category = c.category_name ? `; ${c.category_name.charAt(0).toLowerCase()}${c.category_name.slice(1)}` : "";
  const councilList = (rows: typeof constituents) =>
    rows.map((m, i) => (
      <span key={m.gss}>
        {i > 0 && ", "}
        <a href={`/councils/${encodeURIComponent(m.gss)}`}>{m.name}</a>
        {m.from ? ` (from ${longDate(m.from)})` : ""}
        {m.to ? ` (until ${longDate(m.to)})` : ""}
      </span>
    ));
  const noun = c.noun || "strategic authority";
  const mayorSection = c.planned ? null : c.joint ? (
    <>
      <h2 id="control">Control</h2>
      <p className="small">No single party controls it: its members are its councils’ leaders.</p>
    </>
  ) : (
    <>
      <h2 id="control">{mayors.length ? "Mayors" : "Mayor"}</h2>
      {mayors.length ? (
        <>
          <ul className="timeline">
            {mayors.map((m) => (
              <li key={m.from}>
                <span>
                  From {longDate(m.from)}
                  {m.to ? ` to ${longDate(m.to)}` : ""}
                </span>
                <span>
                  {m.name} ({m.party_name})
                </span>
              </li>
            ))}
          </ul>
          <p className="small">
            Each with the party they were elected for. A strategic authority isn’t run by a party: its mayor’s party is
            shown in place of a party in control, and briefings group it with authorities whose mayor has the same party,
            never with councils.
          </p>
        </>
      ) : (
        <p className="small">
          It has no mayor, so no single party controls it: its members are appointed by its councils, each with the same
          say.
        </p>
      )}
    </>
  );
  return (
    <>
      <p className="meta">
        <a href="/councils">All councils</a>
      </p>
      <h1>{c.name}</h1>
      <p className="meta">
        {noun.charAt(0).toUpperCase()}
        {noun.slice(1)}, {regions}
      </p>
      <p>
        {c.kind_name}
        {category}
        {c.created ? `. Created ${c.created}` : ""}.
      </p>
      {constituents.length > 0 && <p>Constituent councils: {councilList(constituents)}.</p>}
      {others.length > 0 && <p>Non-constituent councils: {councilList(others)}.</p>}
      {!c.loaded ? (
        <>
          <p className="wts-note">
            This {noun} isn’t covered yet. {c.reasons.join(" ")}{" "}
            {c.joint ? "Corporate joint committees" : "Strategic authorities"} are covered when their minutes are
            published through a system the site can read and their site can be read.
          </p>
          {mayorSection}
          <Seats c={c} />
          <Statements council={c.gss} here={`/councils/${c.gss}`} />
        </>
      ) : (
        <>
          <div className="split">
            <div>
              <p className="wts-lede">
                {c.joint
                  ? "The committee’s own meetings, and its overview and scrutiny committee’s, from "
                  : "Board, and overview and scrutiny committee meetings from "}
                {monthYear(c.from)} to {monthYear(c.to)}, read from {c.joint ? "its" : "the authority’s"}{" "}
                {c.site ? <a href={c.site}>own record</a> : "own record"}.
              </p>
              <PartialNote c={c} />
              <p>
                <a className="wts-button" href={`/?q=${encodeURIComponent(`What has the ${c.name} decided about `)}`}>
                  Ask about {short}
                </a>
              </p>
            </div>
            <dl className="facts wts-panel">
              {!c.joint && (
                <>
                  <dt>Mayor</dt>
                  <dd>
                    {c.control?.mayor
                      ? `${c.control.mayor} (${c.control.name.replace(/^Mayor: /, "")}), since ${longDate(c.control.since)}`
                      : "No mayor, so no single party"}
                  </dd>
                </>
              )}
              <dt>Meetings</dt>
              <dd>
                {number(c.meetings)}: {number(c.board_meetings)} {c.joint ? "of the committee" : "board"},{" "}
                {number(c.scrutiny_meetings)} overview and
                scrutiny{c.mayor_meetings ? `, ${number(c.mayor_meetings)} of the mayor’s decisions` : ""}
              </dd>
              <dt>Named votes</dt>
              <dd>{number(c.named_votes)} recorded in the minutes</dd>
            </dl>
          </div>
          {mayorSection}

          {c.members && c.members.members.length > 0 && (
            <>
              <h2 id="members">Members</h2>
              <p className="small">
                Listed at the {c.members.committee} meeting of {longDate(c.members.date)}, with each member’s role and
                their party on the date: from their home council’s record where the site has it, otherwise the
                authority’s. Appointed members who aren’t councillors aren’t named.
              </p>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Member</th>
                      <th>Role</th>
                      <th>Party on the date</th>
                    </tr>
                  </thead>
                  <tbody>
                    {c.members.members.map((m, i) => (
                      <tr key={`${m.name}-${i}`}>
                        <td>
                          {m.name || <span className="muted">Name not shown (not a councillor)</span>}
                          {m.home && (
                            <div className="muted">
                              <a href={`/councils/${encodeURIComponent(m.home.gss)}`}>{m.home.name}</a>
                            </div>
                          )}
                        </td>
                        <td>
                          {m.role_name}
                          {m.attendance && !/^present/i.test(m.attendance) && (
                            <div className="muted">{m.attendance}</div>
                          )}
                        </td>
                        <td>
                          {m.party ? (
                            <>
                              <span className="swatch" style={{ ["--c" as string]: partyColour(m.party_code) }} />
                              {m.party}
                              <div className="muted">{SOURCE[m.party_source || ""] || "as recorded"}</div>
                            </>
                          ) : (
                            <span className="muted">None recorded</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          <Seats c={c} />
          <Votes c={c} whose="this authority’s minutes" />
          <Statements council={c.gss} here={`/councils/${c.gss}`} />
          <Pair>
            {[
              <ByYear key="y" c={c} kinds={c.mayor_meetings ? ["board", "scrutiny", "mayor"] : ["board", "scrutiny"]} />,
              c.recent.length > 0 && <Recent key="r" c={c} />,
            ]}
          </Pair>
        </>
      )}
    </>
  );
}

function Council({ c }: { c: CouncilPage }) {
  if (c.type === AUTHORITY) return <Authority c={c} />;
  const ll = c.landlords;
  const landlords = ll && (ll.council || ll.area) && (
    <SisterLinks site="landlords">
      <ul>
        {ll.council && (
          <li>
            <a href={ll.council.url}>{ll.council.name} as a landlord</a>
          </li>
        )}
        {ll.area && (
          <li>
            <a href={ll.area.url}>
              {ll.area.landlords === 1
                ? `The social landlord with homes in ${ll.area.name}`
                : `The ${number(ll.area.landlords)} social landlords with homes in ${ll.area.name}`}
            </a>
          </li>
        )}
      </ul>
    </SisterLinks>
  );
  const short = c.name.replace(/ (Metropolitan Borough|Borough|District|County|City|County Borough) Council$| Council$/, "");
  return (
    <>
      <p className="meta">
        <a href="/councils">All councils</a>
      </p>
      <h1>{c.name}</h1>
      <p className="meta">
        {c.type_name}, {c.region_name}
      </p>
      <PartOf c={c} />
      <Succession c={c} />
      {!c.loaded ? (
        <>
          <p className="wts-note">
            This council isn’t covered yet. {c.reasons.join(" ")} Councils are covered when their minutes are published
            through a system the site can read (Modern.gov, CMIS or CoINS), or on pages of their own website it can
            follow, and their site can be read.
          </p>
          {landlords}
          <Ombudsman c={c} />
          <Seats c={c} />
          <Statements council={c.gss} here={`/councils/${c.gss}`} />
        </>
      ) : (
        <>
          <div className="split">
            <div>
              <p className="wts-lede">
                Full council and cabinet meetings from {monthYear(c.from)} to {monthYear(c.to)}, read from the
                council’s {c.site ? <a href={c.site}>own record</a> : "own record"}.
              </p>
              <PartialNote c={c} />
              <p>
                <a className="wts-button" href={`/?q=${encodeURIComponent(`What has ${short} council decided about `)}`}>
                  Ask about {short}
                </a>
              </p>
              {landlords}
            </div>
            <dl className="facts wts-panel">
              <dt>In overall control</dt>
              <dd>
                {c.control?.name || "Not recorded"}
                {c.control?.as_of ? `, as listed on ${longDate(c.control.as_of)}` : ""}
              </dd>
              <dt>Meetings</dt>
              <dd>
                {number(c.meetings)}: {number(c.council_meetings)} full council, {number(c.cabinet_meetings)} cabinet
                {c.policy_meetings ? `, ${number(c.policy_meetings)} policy committee` : ""}
              </dd>
              <dt>Named votes</dt>
              <dd>{number(c.named_votes)} recorded in the minutes</dd>
            </dl>
          </div>

          <RecentFirst c={c} whose="this council’s minutes" />

          <Pair>
            {[
              c.seats && (
                <section key="seats">
                  <h2 id="members">Members by party</h2>
                  <p className="small">
                    The {number(c.seats.total)} councillors listed at the full council meeting of {longDate(c.seats.date)}, with
                    their party as the council recorded it
                    {c.party_from_lists ? " or, where its record gives none, as Open Council Data lists it for the year" : ""}.
                  </p>
                  <div className="seats-bar" role="img"
                    aria-label={c.seats.parties.map((p) => `${p.name} ${p.members}`).join(", ")}>
                    {c.seats.parties.map((p) => (
                      <span key={p.code} title={`${p.name}: ${p.members}`}
                        style={{ flexGrow: p.members, ["--c" as string]: partyColour(p.code) }} />
                    ))}
                  </div>
                  <ul className="party-list">
                    {c.seats.parties.map((p) => (
                      <li key={p.code}>
                        <span>
                          <span className="swatch" style={{ ["--c" as string]: partyColour(p.code) }} />
                          {p.name}
                        </span>
                        <span>{number(p.members)}</span>
                      </li>
                    ))}
                  </ul>
                </section>
              ),
              c.control_timeline.length > 0 && (
                <section key="control">
                  <h2 id="control">Party in overall control</h2>
                  <ul className="timeline">
                    {c.control_timeline.map((t) => (
                      <li key={t.from}>
                        <span>From {monthYear(t.from)}</span>
                        <span>{t.name}</span>
                      </li>
                    ))}
                  </ul>
                  <p className="small">
                    Read from each full council meeting’s list of members: a party with more than half of them is in overall
                    control. Changes show from the first meeting at which they were recorded.
                  </p>
                </section>
              ),
            ]}
          </Pair>

          <Ombudsman c={c} />
          <Seats c={c} />
          <Votes c={c} whose="this council’s minutes" latestElsewhere />
          <Statements council={c.gss} here={`/councils/${c.gss}`} />
          <Pair>
            {[
              <ByYear key="y" c={c} kinds={c.policy_meetings ? ["council", "cabinet", "policy"] : ["council", "cabinet"]} />,
              c.recent.length > 0 && <Recent key="r" c={c} />,
            ]}
          </Pair>
        </>
      )}
    </>
  );
}

markNav();
const gss = decodeURIComponent(location.pathname.split("/")[2] || "");
drawWhenLoaded(
  () =>
    getCouncil(gss).then((c) => {
      // in everyday words for a council whose record is read (the research plan of 8 December 2026, C1), as the server
      // titles the page (api/plaintext.py, council_title)
      setTitle(c.type === AUTHORITY || !c.loaded ? c.name : `${c.name}: councillors’ votes and decisions`);
      return c;
    }),
  (c) => <Council c={c} />,
  (message) => (
    <>
      <h1>Council</h1>
      <p className="wts-note wts-note--error">{message}</p>
    </>
  ),
  "Getting the council’s record",
);
