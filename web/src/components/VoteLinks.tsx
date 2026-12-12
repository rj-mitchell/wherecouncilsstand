/** Lists of links to named votes, as the server writes them in a page's readable text (api/plaintext.py): on a
 * council's page, its budget votes and every vote by year; on a vote's page, the votes near it. Every named vote can
 * be reached by a plain link, for readers and search engines alike. */
import type { VoteLink } from "../api";
import { CAUTION_MARK, KIND_LABEL, longDate, sideLabel } from "../format";

/** The result as the minutes give it, or nothing where it doesn't agree with the count (api/titles.py, outcome). */
export function shownOutcome(v: Pick<VoteLink, "outcome" | "counts" | "partial" | "question">): string {
  const c = v.counts;
  if (v.partial) return v.outcome;
  const casting = v.outcome.endsWith(" on the casting vote");
  // a casting vote only decides a tie
  if (casting && c.for !== c.against) return "";
  const word = v.outcome.replace(/ on the casting vote$/, "");
  if (v.question === "motion or amendment") {
    // which of the two was carried, where the minutes say; "carried" alone doesn't say which
    return (word === "motion carried" && c.for >= c.against) || (word === "amendment carried" && c.against >= c.for)
      ? v.outcome
      : "";
  }
  if ((word === "carried" && c.for < c.against) || (word === "lost" && c.for > c.against)) return "";
  return v.outcome;
}

/** "lost, for 10, against 19, abstained 2" */
export function shortTally(v: VoteLink): string {
  // where only one side could be read, that side alone, said so, as the server's text has it (counts_text)
  const sides = v.partial
    ? `Only one side could be read from the minutes: ${(["for", "against", "abstain"] as const)
        .filter((side) => v.counts[side])
        .map((side) => `${sideLabel(side, v.question)} ${v.counts[side]}`)
        .join(", ")}`
    : (["for", "against", "abstain"] as const).map((side) => `${sideLabel(side, v.question)} ${v.counts[side]}`).join(", ");
  const outcome = shownOutcome(v);
  return `${outcome ? `${outcome}, ` : ""}${sides}`.toLowerCase();
}

export function voteHref(id: string): string {
  return `/votes/${encodeURIComponent(id).replace(/%3A/gi, ":")}`;
}

/** A named vote's id on its council's page: "vote-E08000038-1-10-0" (api/plaintext.py, vote_anchor). */
export function voteAnchor(id: string): string {
  return `vote-${id.replace(/[^A-Za-z0-9-]/g, "-")}`;
}

/** Beside a named vote shown behind a health warning (decision 81), wherever a list links to it; nothing beside any
 * other (api/plaintext.py, caution_mark). */
export function CautionMark({ v }: { v: Pick<VoteLink, "caution"> }) {
  return v.caution ? (
    <>
      {" "}
      <span className="caution-mark">{CAUTION_MARK}</span>
    </>
  ) : null;
}

export function VoteLinks({ votes, anchored }: { votes: VoteLink[]; anchored?: Set<string> }) {
  return (
    <ul className="vote-links">
      {votes.map((v) => (
        <li key={v.vote_id} id={anchored?.has(v.vote_id) ? voteAnchor(v.vote_id) : undefined}>
          <a href={voteHref(v.vote_id)}>{v.heading || v.item || "Named vote"}</a>
          <CautionMark v={v} />: {KIND_LABEL[v.kind] || ""},{" "}
          {longDate(v.date)}; {shortTally(v)}.
        </li>
      ))}
    </ul>
  );
}

/** Named votes grouped by the year of their meeting, newest first (as they come). */
export function byYear<T extends { date: string }>(votes: T[]): [string, T[]][] {
  const years = new Map<string, T[]>();
  for (const v of votes) {
    const y = (v.date || "").slice(0, 4) || "Undated";
    years.set(y, [...(years.get(y) || []), v]);
  }
  return [...years.entries()];
}
