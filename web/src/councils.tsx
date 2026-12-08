/** Every principal council in the UK, and England's strategic authorities: which are covered, from when, and which
 * party is in control (for an authority, its mayor's party). */
import { useMemo, useRef, useState } from "react";
import "./styles.css";
import { getCouncils, type CouncilRow, type Coverage } from "./api";
import { drawWhenLoaded } from "./draw";
import { CoverageLabel } from "./components/Coverage";
import { markNav, monthYear, number, setTitle } from "./format";

function CoverageCell({ r }: { r: CouncilRow }) {
  return (
    <>
      <CoverageLabel c={r.coverage} />
      {r.reasons.map((why) => (
        <div key={why} className="muted">
          {why}
        </div>
      ))}
    </>
  );
}

const AUTHORITY = "strategic_authority";

/** Said after the postcode box sent a reader back here (api/app.py, find_by_postcode; api/plaintext.py, FIND_SAID). */
export const FIND_SAID: Record<string, string> = {
  invalid: "That isn’t a UK postcode. Check it and try again.",
  notfound: "No council was found for that postcode. Check it and try again, or find your council in the list below.",
  unavailable: "The postcode lookup can’t be reached just now. Try again in a minute, or find your council in the list below.",
};

/** The postcode box (the research plan of 8 December 2026, C3): a plain form, which the server sends to the charity's
 * postcode lookup before going to the council; and, where it found two councils, or none, what it found. */
export function FindByPostcode({ all, found, problem }: { all: CouncilRow[]; found: string[]; problem: string }) {
  const rows = found.map((g) => all.find((r) => r.gss === g)).filter((r): r is CouncilRow => !!r);
  const said = FIND_SAID[problem];
  return (
    <form className="find wts-panel" id="find" method="post" action="/api/find" role="search"
      aria-label="Find your council by postcode">
      <label className="wts-label" htmlFor="postcode">Find your council by postcode</label>
      <p className="small" id="postcode-hint">
        For example, SW1A 1AA. It is sent to the charity’s postcode lookup on wheretheystand.uk, which asks postcodes.io,
        and is not kept.
      </p>
      <div className="find__row">
        <input className="wts-field find__input" id="postcode" name="postcode" type="text" maxLength={16}
          autoComplete="postal-code" autoCapitalize="characters" spellCheck={false} aria-describedby="postcode-hint"
          aria-invalid={said ? true : undefined} />
        <button className="wts-button" type="submit">Find your council</button>
      </div>
      {said && <p className="wts-note wts-note--error" role="alert">{said}</p>}
      {rows.length > 0 && (
        <p className="wts-note">
          That postcode is in the area of {rows.length === 2 ? "two councils" : `${number(rows.length)} councils`}:{" "}
          {rows.map((r, i) => (
            <span key={r.gss}>
              {i > 0 && (i === rows.length - 1 ? " and " : ", ")}
              <a href={`/councils/${encodeURIComponent(r.gss)}`}>{r.name}</a> ({r.type_name.replace(/^(?!London)./, (x) => x.toLowerCase())})
            </span>
          ))}
          .
        </p>
      )}
    </form>
  );
}

function Authorities({ rows }: { rows: CouncilRow[] }) {
  const covered = rows.filter((r) => r.loaded).length;
  return (
    <>
      <h2 id="strategic-authorities">
        Strategic authorities ({number(covered)} of {number(rows.length)} covered)
      </h2>
      <p>
        England’s combined authorities, combined county authorities and the Greater London Authority: their boards, and
        their overview and scrutiny committees. Each is shown with its mayor’s party, which isn’t control of the authority
        or of its councils; one without a mayor has no single party.
      </p>
      <div className="table-wrap">
        <table className="stack-table" role="table">
          <caption className="wts-vh">Strategic authorities: each with its mayor, meetings, named votes and coverage</caption>
          <thead role="rowgroup">
            <tr role="row">
              <th scope="col" role="columnheader">Strategic authority</th>
              <th scope="col" role="columnheader">Mayor</th>
              <th scope="col" role="columnheader" className="num wide-only">Meetings</th>
              <th scope="col" role="columnheader" className="num">Named votes</th>
              <th scope="col" role="columnheader">Coverage</th>
            </tr>
          </thead>
          <tbody role="rowgroup">
            {rows.map((r) => (
              <tr key={r.gss} role="row">
                <th scope="row" role="rowheader">
                  <a href={`/councils/${encodeURIComponent(r.gss)}`}>{r.name}</a>
                  <div className="muted">
                    {r.kind_name}, {(r.regions || []).map((x) => x.name).join(" and ") || r.region_name}
                  </div>
                </th>
                <td role="cell" data-label="Mayor">
                  {r.control?.mayor ? `${r.control.mayor} (${r.control.name.replace(/^Mayor: /, "")})` : "No mayor"}
                </td>
                <td role="cell" className="num wide-only">{r.loaded ? number(r.meetings) : "–"}</td>
                <td role="cell" className="num" data-label="Named votes">{r.loaded ? number(r.named_votes) : "–"}</td>
                <td role="cell" data-label="Coverage">
                  <CoverageCell r={r} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

/** Wales's corporate joint committees (decision 38): listed after the strategic authorities, under their own name. */
function JointCommittees({ rows }: { rows: CouncilRow[] }) {
  const covered = rows.filter((r) => r.loaded).length;
  return (
    <>
      <h2 id="joint-committees">
        Corporate joint committees ({number(covered)} of {number(rows.length)} covered)
      </h2>
      <p>
        Wales’s four corporate joint committees: the committees themselves, and their overview and scrutiny committees.
        Their members are their councils’ leaders, and no single party controls one.
      </p>
      <div className="table-wrap">
        <table className="stack-table" role="table">
          <caption className="wts-vh">Corporate joint committees: each with its meetings, named votes and coverage</caption>
          <thead role="rowgroup">
            <tr role="row">
              <th scope="col" role="columnheader">Corporate joint committee</th>
              <th scope="col" role="columnheader" className="num wide-only">Meetings</th>
              <th scope="col" role="columnheader" className="num">Named votes</th>
              <th scope="col" role="columnheader">Coverage</th>
            </tr>
          </thead>
          <tbody role="rowgroup">
            {rows.map((r) => (
              <tr key={r.gss} role="row">
                <th scope="row" role="rowheader">
                  <a href={`/councils/${encodeURIComponent(r.gss)}`}>{r.name}</a>
                </th>
                <td role="cell" className="num wide-only">{r.loaded ? number(r.meetings) : "–"}</td>
                <td role="cell" className="num" data-label="Named votes">{r.loaded ? number(r.named_votes) : "–"}</td>
                <td role="cell" data-label="Coverage">
                  <CoverageCell r={r} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

const params = new URLSearchParams(location.search);
const found = (params.get("found") || "").split(",").filter(Boolean).slice(0, 3);
const problem = params.get("postcode") || "";

function App({ all }: { all: CouncilRow[] }) {
  const [q, setQ] = useState("");
  const [nation, setNation] = useState("");
  const [control, setControl] = useState("");
  const [coverage, setCoverage] = useState("");
  // said once, politely, after "Reset filters" (WCS-04); gone with the next choice
  const [said, setSaid] = useState("");
  const nameBox = useRef<HTMLInputElement>(null);
  const choose = (set: (v: string) => void) => (v: string) => {
    set(v);
    setSaid("");
  };
  const rows = useMemo(() => all.filter((r) => r.type !== AUTHORITY), [all]);
  const authorities = useMemo(() => all.filter((r) => r.type === AUTHORITY && !r.joint && !r.planned), [all]);
  const planned = useMemo(() => all.filter((r) => r.planned), [all]);
  const joint = useMemo(() => all.filter((r) => r.joint), [all]);
  const controls = useMemo(
    () => [...new Set(rows.filter((r) => r.control).map((r) => r.control!.name))].sort(),
    [rows],
  );
  const match = (r: CouncilRow) =>
    (!q || r.name.toLowerCase().includes(q.toLowerCase())) &&
    (!nation || r.nation === nation) &&
    (!coverage || r.coverage === coverage);
  const count = (k: Coverage) => rows.filter((r) => r.coverage === k).length;
  const covered = rows.filter((r) => r.loaded && match(r) && (!control || r.control?.name === control));
  const missing = rows.filter((r) => !r.loaded && match(r));
  // a name that matches nothing at all (a town or village, usually): said in words, not as an empty table
  const wanted = q.trim().toLowerCase();
  const nameless = wanted !== "" && !all.some((r) => r.name.toLowerCase().includes(wanted));
  const filtered = !!(q || nation || coverage || control);
  /** Every choice back as it was, the whole list shown and said, and the cursor in the name box (WCS-04). */
  function reset() {
    setQ("");
    setNation("");
    setCoverage("");
    setControl("");
    setSaid(`Filters reset. Showing all ${number(rows.length)} councils.`);
    nameBox.current?.focus();
  }
  return (
    <>
      <h1>Councils</h1>
      <p className="wts-lede">
        {number(rows.filter((r) => r.loaded).length)} of the {number(rows.length)} principal councils in the UK are
        covered: those whose minutes are published through a system we can read (Modern.gov, CMIS or CoINS), or on
        pages of their own website we can follow. Coverage starts in May 2018.
      </p>
      <p>
        Coverage: {(["full", "partial", "not_yet"] as const).map((k, i) => (
          <span key={k}>
            {i > 0 && ", "}
            <CoverageLabel c={k} /> {number(count(k))}
          </span>
        ))}
        . Coverage describes how much of each council’s record the site can read. It is worked out from what is loaded,
        and kept up to date by the nightly update.
        {authorities.length > 0 && (
          <>
            {" "}
            England’s <a href="#strategic-authorities">strategic authorities</a>
            {joint.length > 0 ? (
              <>
                {" "}
                and Wales’s <a href="#joint-committees">corporate joint committees</a>
              </>
            ) : null}{" "}
            are listed after the councils.
          </>
        )}
      </p>
      <FindByPostcode all={all} found={found} problem={problem} />
      <div className="filters" role="search">
        <div className="field">
          <label className="wts-label" htmlFor="q">Council name</label>
          <input className="wts-field" id="q" ref={nameBox} value={q} onChange={(e) => choose(setQ)(e.target.value)}
            placeholder="For example: Barnsley" />
        </div>
        <div className="field">
          <label className="wts-label" htmlFor="nation">Nation</label>
          <select className="wts-field" id="nation" value={nation} onChange={(e) => choose(setNation)(e.target.value)}>
            <option value="">All of the UK</option>
            <option value="england">England</option>
            <option value="wales">Wales</option>
            <option value="scotland">Scotland</option>
            <option value="northern_ireland">Northern Ireland</option>
          </select>
        </div>
        <div className="field">
          <label className="wts-label" htmlFor="coverage">Coverage</label>
          <select className="wts-field" id="coverage" value={coverage} onChange={(e) => choose(setCoverage)(e.target.value)}>
            <option value="">Any</option>
            <option value="full">Full</option>
            <option value="partial">Partial</option>
            <option value="not_yet">Not yet</option>
          </select>
        </div>
        <div className="field">
          <label className="wts-label" htmlFor="control">In control now</label>
          <select className="wts-field" id="control" value={control} onChange={(e) => choose(setControl)(e.target.value)}>
            <option value="">Any</option>
            {controls.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </div>
      </div>
      {/* what the choices found, said as it changes; and, while any is made, the way back to the whole list, beside
          "Try fewer of them" when nothing matches (WCS-04) */}
      <div className="filters-after">
        <div aria-live="polite">
          {nameless && (
            <p className="wts-note">
              No council is called “{q.trim()}”. Towns and villages are part of a council:{" "}
              <a href="#find">find yours by postcode</a>.
            </p>
          )}
          {!nameless && covered.length === 0 && (
            <p className="wts-note">No council we cover matches these choices. Try fewer of them.</p>
          )}
          {said && <p className="wts-visually-hidden">{said}</p>}
        </div>
        {filtered && (
          <button type="button" className="wts-button wts-button--secondary" onClick={reset}>
            Reset filters
          </button>
        )}
      </div>
      {nameless || covered.length === 0 ? null : (
      <>
      <h2>Covered ({number(covered.length)})</h2>
      {/* On a phone each row is a block: the council as its heading, then the rest as labelled pairs (data-label;
          docs/DESIGN.md, "Tables"). The roles keep it a table for screen readers once the display changes. */}
      <div className="table-wrap">
        <table className="stack-table" role="table">
          <caption className="wts-vh">Councils covered: each with the party in overall control, meetings, named votes, the year its record starts and coverage</caption>
          <thead role="rowgroup">
            <tr role="row">
              <th scope="col" role="columnheader">Council</th>
              <th scope="col" role="columnheader">In overall control</th>
              <th scope="col" role="columnheader" className="num wide-only">Meetings</th>
              <th scope="col" role="columnheader" className="num">Named votes</th>
              <th scope="col" role="columnheader" className="wide-only">From</th>
              <th scope="col" role="columnheader">Coverage</th>
            </tr>
          </thead>
          <tbody role="rowgroup">
            {covered.map((r) => (
              <tr key={r.gss} role="row">
                <th scope="row" role="rowheader">
                  <a href={`/councils/${r.gss}`}>{r.name}</a>
                  <div className="muted">{r.type_name}, {r.region_name}</div>
                </th>
                <td role="cell" data-label="In overall control">{r.control?.name || "Not recorded"}</td>
                <td role="cell" className="num wide-only">{number(r.meetings)}</td>
                <td role="cell" className="num" data-label="Named votes">{number(r.named_votes)}</td>
                <td role="cell" className="wide-only nowrap">{monthYear(r.from)}</td>
                <td role="cell" data-label="Coverage">
                  <CoverageCell r={r} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small">
        “In overall control” is read from the councillors listed at the council’s latest full council meeting: a party with
        more than half of them, otherwise no overall control. It is reported as the council recorded it.
      </p>
      </>
      )}
      {!control && missing.length > 0 && (
        <>
          <h2>Not covered yet ({number(missing.length)})</h2>
          <div className="table-wrap">
            <table>
              <caption className="wts-vh">Councils not covered yet, each with why not</caption>
              <thead>
                <tr>
                  <th scope="col">Council</th>
                  <th scope="col">Why not</th>
                </tr>
              </thead>
              <tbody>
                {missing.map((r) => (
                  <tr key={r.gss}>
                    <td>
                      <a href={`/councils/${encodeURIComponent(r.gss)}`}>{r.name}</a>
                    </td>
                    <td>
                      <CoverageCell r={r} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {authorities.length > 0 && <Authorities rows={authorities} />}
      {planned.length > 0 && (
        <>
          <h3>Agreed, not yet created</h3>
          <ul>
            {planned.map((r) => (
              <li key={r.gss}>
                <a href={`/councils/${encodeURIComponent(r.gss)}`}>{r.name}</a>: {r.reasons.join(" ")}
              </li>
            ))}
          </ul>
        </>
      )}
      {joint.length > 0 && <JointCommittees rows={joint} />}
    </>
  );
}

markNav();
// The server sends the list as plain text (api/plaintext.py), which stays until the list has come, and stays if it
// can't be had (draw.tsx).
drawWhenLoaded(
  () =>
    getCouncils().then((d) => {
      setTitle("Councils");
      return d.councils;
    }),
  (all) => <App all={all} />,
  (message) => (
    <>
      <h1>Councils</h1>
      <p className="wts-note wts-note--error">The list of councils couldn’t be loaded: {message}</p>
    </>
  ),
  "Getting the list of councils",
);
