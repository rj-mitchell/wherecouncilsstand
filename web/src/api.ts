/** The web service's API (src/councils/api/app.py): types and calls. */

export type Plan = {
  question: string;
  search_text: string;
  filters: {
    date_from?: string | null;
    date_to?: string | null;
    councils?: string[];
    nations?: string[];
    regions?: string[];
    council_types?: string[];
    kinds?: string[];
    control?: string[];
    parties?: string[];
    named_votes_only?: boolean;
  };
  interpretation?: string;
  parser?: string;
  group_by?: string;
  unresolved_councils?: string[];
};

export type SourceCard = {
  n: number;
  title: string;
  url: string;
  record_id: string;
  date: string;
  gss: string;
  council_name: string;
  committee: string;
  kind: string; // council | cabinet | policy
  item_title: string;
  item_number: string;
  control: string | null;
  group: string;
  /** Who the passage names (and the council's directly elected mayor, where it speaks of a mayor), each with their
   * own party on the date, marked where it is not the party in control: the group names only the council's
   * control (decision 27). Missing from briefings saved before it. */
  named?: string[];
  text: string;
  votes: { vote_id: string; text: string }[];
  /** The passage is from minutes read by OCR from a scanned document (decision 40). Given only when true. */
  scanned?: boolean;
  /** The passage is not minutes but the meeting's published decision, read because it has no minutes (decision
   * 42). Given only when true. */
  decision_record?: boolean;
};

/** A quotation the checks did not find word for word in the minutes cited for it: offsets into the segment's text
 * (the quotation marks included), and the quotation. */
export type Misquote = { start: number; end: number; text: string };

/** A passage of a briefing. ``beside``: a quotation the verifier found word for word in the source cited straight
 * after it, shown as that source's quotation (wts-core's display rule, ``quotes_beside``). */
export type Segment = {
  text: string;
  sources: number[];
  status: string;
  loaded?: unknown[];
  misquotes?: Misquote[];
  beside?: boolean;
};

export type Answer = {
  segments: Segment[];
  no_records?: boolean;
  citations_total: number;
  citations_invalid: number;
  unsupported_segments?: number;
  loaded_words?: number;
  quotes_total?: number;
  quotes_unverified?: number;
};

export type AskEvent =
  | { type: "plan"; plan: Plan }
  | { type: "sources"; sources: SourceCard[]; candidates: number; semantic: boolean; evidence: unknown }
  | { type: "text"; text: string }
  | { type: "citation"; search_result_index?: number; cited_text?: string }
  /** the model's text is complete and the checks have begun (family/BRIEFINGS.md, "The wait", kit 2.3.0) */
  | { type: "progress"; step: "checking" }
  | { type: "final"; answer: Answer | null; note?: string; briefing_id?: string; cached?: boolean }
  | { type: "error"; message: string };

/** How fully the site reads a council's record: a fact about the site, never a judgement of the council. */
export type Coverage = "full" | "partial" | "not_yet";

export type Meta = {
  site: { name: string; url: string; donate_url: string | null };
  totals: {
    councils: number;
    loaded: number;
    authorities?: number;
    authorities_loaded?: number;
    joint_committees?: number;
    joint_committees_loaded?: number;
    meetings: number;
    named_votes: number;
    from: string;
    to: string;
    coverage?: Record<string, number>;
  };
  last_update: { finished: string } | null;
  briefings: boolean;
  default_years: number;
  start: string;
  examples: string[];
  regions: Record<string, string>;
  types: Record<string, string>;
};

/** A council's party in overall control; for a strategic authority, its mayor's party ("Mayor: Labour") or no single
 * party, with the mayor's name (decision 19). */
export type Control = { code: string; name: string; as_of?: string; mayor?: string | null; since?: string | null } | null;

export type CouncilRow = {
  gss: string;
  name: string;
  nation: string;
  type: string;
  type_name: string;
  region: string;
  region_name: string;
  site: string | null;
  status: string;
  loaded: boolean;
  meetings?: number;
  council_meetings?: number;
  cabinet_meetings?: number;
  policy_meetings?: number;
  from?: string;
  to?: string;
  with_minutes?: number;
  /** the share of meetings with no minutes whose published decisions are read (decision 42); given where any are */
  with_decisions?: number;
  named_votes?: number;
  control?: Control;
  /** How much of the council's record the site reads: full, partial (a gap) or not yet. */
  coverage: Coverage;
  reasons: string[];
  /** The share of attendance whose party is as Open Council Data lists it, where the record gives none (decision 37). */
  party_from_lists?: number;
  // strategic authorities only (decision 17)
  /** One of Wales's corporate joint committees (decision 38): listed with the authorities, called what it is. */
  joint?: boolean;
  noun?: string;
  /** A strategic authority agreed but not yet created (decision 39). */
  planned?: boolean;
  kind_name?: string;
  category_name?: string;
  created?: string;
  regions?: { code: string; name: string }[];
  board_meetings?: number;
  scrutiny_meetings?: number;
  mayor_meetings?: number;
  withheld?: { meetings: number };
};

export type Membership = { gss: string; name: string; role: string; role_name: string; from: string | null; to: string | null };

export type AuthorityMember = {
  name: string | null; // null: an appointed member who isn't a councillor, not named (decision 20)
  role: string;
  role_name: string;
  party: string | null;
  party_code: string;
  party_source: "home council" | "authority" | "as elected" | "Open Council Data" | null;
  home: { gss: string; name: string } | null;
  representing: string | null;
  attendance: string;
};

export type VoteSummary = {
  vote_id: string;
  date: string;
  committee: string;
  kind: string;
  item: string;
  number: string;
  question: string;
  outcome: string;
  url: string;
  counts: { for: number; against: number; abstain: number };
  by_party: Record<"for" | "against" | "abstain", { party: string; n: number }[]>;
  partial: boolean;
  /** What the vote was on, among its item's named votes ("Amendment 7", "Vote 2 of 4 on this item"); null for a
   * vote alone on its item when the item's title says enough (src/councils/api/titles.py) */
  label?: string | null;
  /** its place among its item's named votes, and how many there are */
  n?: number;
  of?: number;
  /** the label and the item, as the vote's page heads it and links to it name it */
  heading?: string;
  /** the vote's page title, before the site's name: the server sends the same */
  title?: string;
  /** on an item about the budget, council tax or a precept */
  budget?: boolean;
  /** read by OCR from minutes published only as a scanned document (decision 40). Given only when true. */
  scanned?: boolean;
  /** read from the meeting's published decisions, not minutes (decision 42). Given only when true. */
  decision_record?: boolean;
  /** shown behind a health warning: it may have been read slightly wrongly from the minutes (decision 81). Given only
   * when true. */
  caution?: boolean;
};

/** A named vote as another page links to it. */
export type VoteLink = Pick<
  VoteSummary,
  "vote_id" | "date" | "heading" | "label" | "outcome" | "counts" | "partial" | "question" | "kind" | "item" | "caution"
>;

export type CouncilPage = CouncilRow & {
  control_timeline: { from: string; code: string; name: string }[];
  seats: { date: string; total: number; parties: { code: string; name: string; members: number }[] } | null;
  by_year: {
    year: number;
    council: number;
    cabinet: number;
    policy: number;
    board: number;
    mayor: number;
    scrutiny: number;
    with_minutes: number;
  }[];
  /** the strategic authorities a council is part of */
  authorities?: Membership[];
  /** A council being replaced, and a new one taking over from others (decision 39). */
  ends?: { on: string; successors: { gss: string; name: string }[] };
  takes_over?: { on: string; from: { gss: string; name: string }[] };
  /** a strategic authority's councils, mayors and members */
  constituents?: (Membership & { loaded: boolean })[];
  mayors?: { name: string; party: string; party_name: string; from: string; to: string | null }[];
  members?: { date: string; committee: string; members: AuthorityMember[] } | null;
  votes: VoteSummary[];
  /** decisions: the meeting has no minutes and its published decisions are read (decision 42); only when true */
  recent: {
    date: string;
    committee: string;
    kind: string;
    url: string;
    items_with_minutes: number;
    decisions?: boolean;
    /** why it has no minutes, where it has none and no decisions are read in their place (gaps.py's causes) */
    gap?: string;
  }[];
  /** the council's pages on Where Landlords Stand (data_static/landlords_links.csv), where it has any */
  landlords: {
    council: { name: string; url: string } | null;
    area: { name: string; landlords: number; url: string } | null;
  } | null;
  /** the Local Government and Social Care Ombudsman's figures for it, newest year first, where it is a council in
   * England (decision 72; data_static/ombudsman.csv) */
  ombudsman?: {
    publisher: string;
    data: string;
    page: string | null;
    copyright: string;
    years: {
      year: string;
      decided: number;
      investigated: number;
      upheld: number;
      uphold_rate: string | null;
      compliance_outcomes: number;
      compliance_rate: string | null;
      sheet: string;
    }[];
  } | null;
  /** the MPs whose seats overlap it, on Where MPs Stand (decision 31; data_static/council_constituencies.csv) */
  mps?: {
    site: string;
    url: string;
    fetched: string | null;
    seats: { code: string; name: string; mp: { name: string; party: string | null; url: string } | null }[];
  } | null;
};

export type VotePage = VoteSummary & {
  gss: string;
  council: string;
  is_authority?: boolean;
  /** Some parties are as Open Council Data lists them, where the council's record gives none (decision 37). */
  party_from_lists?: boolean;
  /** One of Wales's corporate joint committees (decision 38). */
  joint?: boolean;
  control: string | null;
  excerpt: string;
  from_table: boolean;
  members: { side: "for" | "against" | "abstain"; name: string; written: string; matched: boolean; party: string | null }[];
  description?: string;
  /** the other named votes on the same item, in the minutes' order */
  siblings?: VoteLink[];
  /** the named votes on the meeting's other items */
  same_meeting?: VoteLink[];
  /** the council's named votes just before and after this one */
  earlier?: VoteLink | null;
  later?: VoteLink | null;
};

async function json<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let detail = `${r.status}`;
    try {
      detail = (await r.json()).detail ?? detail;
    } catch {
      /* not JSON */
    }
    throw new Error(String(detail));
  }
  return r.json() as Promise<T>;
}

export const getMeta = () => fetch("/api/meta").then((r) => json<Meta>(r));
export const getCouncils = () =>
  fetch("/api/councils").then((r) => json<{ totals: Meta["totals"]; councils: CouncilRow[] }>(r));
export const getCouncil = (gss: string) => fetch(`/api/councils/${encodeURIComponent(gss)}`).then((r) => json<CouncilPage>(r));
export const getVote = (id: string) => fetch(`/api/votes/${encodeURIComponent(id)}`).then((r) => json<VotePage>(r));
export type TopicRef = { slug: string; title: string; path: string };

export const getBriefing = (id: string) =>
  fetch(`/api/briefings/${encodeURIComponent(id)}`).then((r) =>
    json<{ id: string; at: string; question: string; options: Record<string, unknown>; events: AskEvent[];
      /** a topic briefing's topic (decision 35): its question is the topic's, not a reader's */
      topic?: TopicRef }>(r),
  );

export async function sendReport(body: { kind: string; page: string; message: string; contact: string }) {
  return fetch("/api/report", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).then((r) => json<{ ok: boolean; id: number }>(r));
}

/** A statement under the right of reply (decision 22), in its author's own words: never part of the record. */
export type Statement = {
  id: number;
  page: string;
  council: string | null;
  name: string;
  role: string;
  text: string;
  link: string;
  shown_on: string;
  /** on a council's page: the name of the item it is about */
  about?: string;
};

export const getStatements = (q: { page: string } | { council: string }) =>
  fetch(`/api/statements?${new URLSearchParams(q)}`).then((r) => json<{ statements: Statement[]; note: string }>(r));

export async function sendStatement(body: {
  page: string;
  name: string;
  role: string;
  text: string;
  link: string;
  email: string;
  acting: boolean;
}) {
  return fetch("/api/statements", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).then((r) => json<{ ok: boolean; id: number }>(r));
}

/** Ask a question: the briefing arrives as server-sent events, passed to ``onEvent`` as they come. */
export async function ask(
  body: { question: string; mode?: string; sources_only?: boolean; plan?: Record<string, unknown> | null },
  onEvent: (ev: AskEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const r = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(body),
    signal,
  });
  if (!r.ok || !r.body) {
    await json(r);
    return;
  }
  const reader = r.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let cut: number;
    while ((cut = buffer.indexOf("\n\n")) >= 0) {
      const chunk = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      const data = chunk
        .split("\n")
        .filter((l) => l.startsWith("data: "))
        .map((l) => l.slice(6))
        .join("\n");
      if (data) onEvent(JSON.parse(data) as AskEvent);
    }
  }
}
