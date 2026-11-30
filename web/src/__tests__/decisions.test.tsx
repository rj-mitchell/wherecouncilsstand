/** Where a meeting has no minutes, its published decisions are read, and wherever a vote or a passage comes from them
 * the page says so and never calls them minutes (decision 42). The mark comes only with such a vote or passage. */
import { act, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SourceCard, VotePage } from "../api";
import { Slip } from "../components/Briefing";
import { Sources } from "../components/Sources";
import { DECISION_PASSAGE, DECISION_VOTE } from "../format";

const VOTE: VotePage = {
  vote_id: "E08000038:1:1:0", date: "2019-03-06", committee: "Full Council", kind: "council", item: "Motion 1",
  number: "1.", question: "motion", outcome: "carried", url: "https://example.org/items/1",
  counts: { for: 3, against: 2, abstain: 1 },
  by_party: { for: [{ party: "Labour", n: 3 }], against: [{ party: "Labour", n: 2 }], abstain: [{ party: "Labour", n: 1 }] },
  partial: false, heading: "Motion 1", gss: "E08000038", council: "Barnsley Metropolitan Borough Council",
  control: "Labour", excerpt: "For the motion (3): Councillors Archer, Baker and Carter.", from_table: false,
  members: [{ side: "for", name: "Ann Archer", written: "Archer", matched: true, party: "Labour" }],
};

const card = (n: number, more: Partial<SourceCard>): SourceCard => ({
  n, title: "", url: "https://example.org/minutes", record_id: `E08000038:1:${n}`, date: "2019-03-06",
  gss: "E08000038", council_name: "Barnsley Metropolitan Borough Council", committee: "Full Council",
  kind: "council", item_title: "Motion 1", item_number: "1.", control: "LAB", group: "Councils controlled by Labour",
  text: "The motion was carried.", votes: [], ...more,
});

async function votePage(vote: VotePage): Promise<HTMLElement> {
  vi.resetModules();
  vi.stubGlobal("fetch", vi.fn((url: string) =>
    Promise.resolve(new Response(JSON.stringify(url.startsWith("/api/statements") ? { statements: [] } : vote),
      { status: 200, headers: { "Content-Type": "application/json" } }))));
  document.body.innerHTML = '<div id="app"></div>';
  await act(async () => {
    await import("../vote");
  });
  await act(async () => {
    await new Promise((r) => setTimeout(r, 0));
  });
  return document.getElementById("app")!;
}

beforeEach(() => {
  document.body.innerHTML = "";
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("a meeting's published decisions, read where it has no minutes", () => {
  it("is said on the page of a named vote read from them, which never calls them minutes", async () => {
    const page = await votePage({ ...VOTE, decision_record: true });
    const said = page.querySelector("p.decision-record");
    expect(said?.textContent).toBe(DECISION_VOTE);
    expect(said?.previousElementSibling?.tagName).toBe("BLOCKQUOTE");
    expect([...page.querySelectorAll("h2")].map((h) => h.textContent)).toContain("From the decision record");
    expect(page.textContent).not.toContain("From the minutes");
    expect(page.textContent).toContain("The item on the council’s own site");
    expect(page.textContent).not.toContain("own minutes");
  });

  it("is not said of a vote read from minutes", async () => {
    const page = await votePage(VOTE);
    expect(page.querySelector(".decision-record")).toBeNull();
    expect([...page.querySelectorAll("h2")].map((h) => h.textContent)).toContain("From the minutes");
    expect(page.textContent).toContain("The item in the council’s own minutes");
  });

  it("is said beside such a passage in a briefing's sources, and in the record's slip", () => {
    const { container } = render(<Sources sources={[card(1, { decision_record: true }), card(2, {})]} />);
    const said = [...container.querySelectorAll("p.decision-record")];
    expect(said.map((p) => p.textContent)).toEqual([DECISION_PASSAGE]);
    expect(said[0].closest("li")?.id).toBe("source-1");
    const slip = (s: SourceCard) => render(<Slip source={s} nowSeg={null} passageId="p" />).container;
    expect(slip(card(1, { decision_record: true })).querySelector(".decision-record")?.textContent).toBe(DECISION_PASSAGE);
    expect(slip(card(2, {})).querySelector(".decision-record")).toBeNull();
  });
});
