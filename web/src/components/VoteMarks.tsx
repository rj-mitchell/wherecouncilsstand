/** Neutral marks for the sides of a vote: filled for, outlined against, hatched abstained (docs/DESIGN.md). */
import type { VoteSummary } from "../api";
import { sideLabel } from "../format";

export function Mark({ side }: { side: "for" | "against" | "abstain" }) {
  return <span className={`mark ${side}`} aria-hidden="true" />;
}

/** A vote's counts. Where only one side could be read from the minutes (``partial``), a side with no names is
 * "couldn't read", never 0: its members may have voted that way in a form the site couldn't read (api/plaintext.py,
 * counts_text, says the same). */
export function Tally({
  counts,
  question,
  partial,
}: {
  counts: VoteSummary["counts"];
  question?: string | null;
  partial?: boolean;
}) {
  return (
    <span className="vote-tally">
      {(["for", "against", "abstain"] as const).map((side) => (
        <span key={side}>
          <Mark side={side} />
          {sideLabel(side, question)} {partial && !counts[side] ? "couldn’t read" : counts[side]}
        </span>
      ))}
    </span>
  );
}
