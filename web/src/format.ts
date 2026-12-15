/** Dates, numbers and labels as the site writes them. */

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
  "November", "December"];

export function longDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
}

export function monthYear(iso: string | null | undefined): string {
  if (!iso) return "";
  const [y, m] = iso.slice(0, 10).split("-").map(Number);
  return `${MONTHS[m - 1]} ${y}`;
}

export const number = (n: number | undefined | null) => (n ?? 0).toLocaleString("en-GB");

/** Said wherever minutes read by OCR are shown (decision 40): on a named vote's page, and beside a passage in a
 * briefing's sources. The server writes the same words (src/councils/api/plaintext.py and checked.py). */
export const SCANNED_VOTE =
  "Read from a scanned document. The site read the words of these minutes from images of their pages, so a word " +
  "may be misread. A named vote is kept from minutes read this way only where every name matches a member and any " +
  "count the minutes print matches the names read.";
export const SCANNED_PASSAGE =
  "Read from a scanned document: the site read the words from images of the pages, and a word may be misread.";
/** Said wherever a meeting's published decisions are shown in place of minutes it doesn't have (decision 42): on a
 * named vote's page, beside a passage in a briefing's sources, and beside the meeting on its council's page. The
 * server writes the same words (src/councils/api/plaintext.py and checked.py). */
export const DECISION_VOTE =
  "Read from the decision record published for this meeting, not from its minutes, which the site doesn’t have.";
export const DECISION_PASSAGE =
  "From the decision record published for this meeting, not from minutes: the site has no minutes of it to read.";
export const NO_MINUTES_BUT_DECISIONS = "no minutes; its published decisions are read";
/** A named vote shown behind a health warning (decision 81): the same words for every such vote, on its page in place
 * of its names and counts until the reader asks for them, and a mark beside it wherever a list links to it. The
 * server writes the same words (src/councils/cautions.py). */
export const CAUTION_TITLE = "This vote may be misread";
export const CAUTION_WARNING =
  "We may have read this vote wrongly from the council’s minutes. The names or counts below may not match the " +
  "minutes exactly. Check the minutes before relying on it.";
export const CAUTION_SHOW = "Show the vote";
export const CAUTION_MARK = "may be misread";
/** Why a meeting in a council's latest meetings has no minutes, as `councils gaps` finds it: "minutes not published
 * yet" only for a meeting in the last 120 days. The server says the same (src/councils/api/data.py, MINUTES_GAP). */
export const MINUTES_GAP: Record<string, string> = {
  not_yet: "minutes not published yet",
  cancelled: "cancelled, postponed or withdrawn",
  refused: "we couldn’t read its minutes",
  scanned: "we couldn’t read its minutes",
  unknown: "we couldn’t read its minutes",
  no_document: "no minutes found",
};

export const KIND_LABEL: Record<string, string> = {
  council: "Full council",
  cabinet: "Cabinet",
  policy: "Policy committee",
  // a strategic authority's meetings (decision 18)
  board: "Board",
  mayor: "Mayor’s decisions",
  scrutiny: "Overview and scrutiny",
};

/** A strategic authority's "control" is its mayor's party (decision 19): never a council's party in control. */
export function controlChip(code: string, party: Record<string, string>): string {
  if (code === "NOC") return "Councils under no overall control";
  if (code === "SA:NONE") return "Strategic authorities without a mayor";
  if (code === "CJC:NONE") return "Wales’s corporate joint committees";
  if (code.startsWith("MAYOR:")) {
    const p = code.slice(6);
    return `Strategic authorities with ${p === "IND" ? "an independent" : `a ${party[p] || p}`} mayor`;
  }
  return `Councils under ${party[code] || code.replace(/^LOCAL:/, "")} control`;
}

export const SIDE_LABEL = { for: "For", against: "Against", abstain: "Abstained" } as const;
/** A Scottish division is between a motion and an amendment: each side is for something. */
export const MOTION_OR_AMENDMENT = "motion or amendment";
export function sideLabel(side: keyof typeof SIDE_LABEL, question?: string | null): string {
  if (question === MOTION_OR_AMENDMENT) return { for: "For the motion", against: "For the amendment", abstain: "Abstained" }[side];
  return SIDE_LABEL[side];
}
/** "a named vote on the amendment"; "a named vote between a motion and an amendment" */
export function voteOn(question?: string | null): string {
  if (!question) return "";
  return question === MOTION_OR_AMENDMENT ? " between a motion and an amendment" : ` on the ${question}`;
}

/** The CSS colour variable for a party code, for charts only (docs/DESIGN.md). */
export function partyColour(code: string): string {
  return ["LAB", "CON", "LD", "REF", "GRN", "PC"].includes(code) ? `var(--party-${code})` : "var(--party-other)";
}

/** A briefing's title, made by the site from its date: never the reader's question, which can say anything and would
 * otherwise stand as the site's own headline in a browser tab, a bookmark or the history. */
export function briefingTitle(iso: string | null | undefined): string {
  return iso ? `Briefing from council minutes, ${longDate(iso)}` : "Briefing from council minutes";
}

export function setTitle(title: string) {
  document.title = title ? `${title} | Where Councils Stand` : "Where Councils Stand";
}

export function markNav() {
  const here = location.pathname.replace(/\/$/, "") || "/";
  for (const a of document.querySelectorAll<HTMLAnchorElement>(".site-nav a")) {
    const target = a.getAttribute("href") || "";
    if (target === here || (target !== "/" && here.startsWith(target))) a.setAttribute("aria-current", "page");
  }
}
