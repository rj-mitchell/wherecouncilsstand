/** The sources a briefing drew on: minutes, numbered as the briefing cites them, grouped as the evidence was balanced.
 * A group's heading names the councils' control; each source gives the people its passage is about with their own
 * party, so that no one's point reads as the controlling party's (decision 27). Each is the family's source card
 * (briefing.css's wts-source, kit 2.5.0; decision 46): its number as on its chip, where and when, the item, and the
 * minutes' own words. api/checked.py writes the same for readers without scripts. */
import type { SourceCard } from "../api";
import { DECISION_PASSAGE, KIND_LABEL, SCANNED_PASSAGE, longDate } from "../format";

export function Sources({ sources }: { sources: SourceCard[] }) {
  if (!sources.length) return null;
  const groups: { name: string; items: SourceCard[] }[] = [];
  for (const s of sources) {
    const g = groups.find((x) => x.name === s.group);
    if (g) g.items.push(s);
    else groups.push({ name: s.group, items: [s] });
  }
  // grouped, each source's heading sits under its group's
  const Heading = groups.length > 1 ? "h4" : "h3";
  return (
    <section aria-labelledby="sources-heading" className="briefing-sources">
      <h2 id="sources-heading">
        Sources: the councils’ own minutes ({sources.length})
      </h2>
      {groups.map((g) => (
        <div key={g.name}>
          {groups.length > 1 && <h3 className="group-heading">{g.name}</h3>}
          <ol className="wts-sources">
            {g.items.map((s) => (
              <li key={s.n} id={`source-${s.n}`} className={`wts-source ${s.kind}`}>
                <span className="wts-source__n">
                  <span className="wts-vh">Source</span>{` ${s.n}`}
                </span>
                <p className="wts-source__meta">
                  <a href={`/councils/${s.gss}`}>{s.council_name}</a>, {KIND_LABEL[s.kind] || s.committee} ({s.committee}),{" "}
                  {longDate(s.date)}
                </p>
                <Heading className="wts-source__who">
                  <a href={s.url} rel="noreferrer" data-wts-conversion="source_opened">
                    {s.item_number ? `${s.item_number} ` : ""}
                    {s.item_title}
                  </a>
                </Heading>
                {s.named && s.named.length > 0 && (
                  <p className="small named">People in this passage, with their party on the date: {s.named.join("; ")}.</p>
                )}
                {s.scanned && <p className="small scanned">{SCANNED_PASSAGE}</p>}
                {s.decision_record && <p className="small decision-record">{DECISION_PASSAGE}</p>}
                <details>
                  <summary>The passage</summary>
                  <blockquote className="wts-source__quote">{s.text}</blockquote>
                </details>
                {s.votes?.length > 0 && (
                  <p className="wts-source__links">
                    {s.votes.map((v, i) => (
                      <a key={v.vote_id} href={`/votes/${encodeURIComponent(v.vote_id)}`}>
                        Named vote{s.votes.length > 1 ? ` ${i + 1}` : ""}: who voted which way
                      </a>
                    ))}
                  </p>
                )}
              </li>
            ))}
          </ol>
        </div>
      ))}
    </section>
  );
}
