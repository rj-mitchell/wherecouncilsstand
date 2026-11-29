/** Minutes published only as scanned images are read by OCR, and wherever a vote or a passage comes from them the
 * page says so (decision 40). The mark comes only with such a vote or passage, so every other page is as it was. */
import { act, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SourceCard, VotePage } from "../api";
import { Slip } from "../components/Briefing";
import { Sources } from "../components/Sources";
import { SCANNED_PASSAGE, SCANNED_VOTE } from "../format";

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

describe("minutes read from a scanned document", () => {
  it("is said on the page of a named vote read from them, after the passage", async () => {
    const page = await votePage({ ...VOTE, scanned: true });
    const said = page.querySelector("p.scanned");
    expect(said?.textContent).toBe(SCANNED_VOTE);
    expect(said?.previousElementSibling?.tagName).toBe("BLOCKQUOTE");
    expect(SCANNED_VOTE).toMatch(/^Read from a scanned document\./);
  });

  it("is not said of any other vote", async () => {
    const page = await votePage(VOTE);
    expect(page.querySelector("h1")?.textContent).toBe("Motion 1");
    expect(page.querySelector(".scanned")).toBeNull();
    expect(page.textContent).not.toContain("scanned document");
  });

  it("is said beside such a passage in a briefing's sources, and in the record's slip", () => {
    const { container } = render(<Sources sources={[card(1, { scanned: true }), card(2, {})]} />);
    const said = [...container.querySelectorAll("p.scanned")];
    expect(said.map((p) => p.textContent)).toEqual([SCANNED_PASSAGE]);
    expect(said[0].closest("li")?.id).toBe("source-1");
    const slip = (s: SourceCard) => render(<Slip source={s} nowSeg={null} passageId="p" />).container;
    expect(slip(card(1, { scanned: true })).querySelector(".scanned")?.textContent).toBe(SCANNED_PASSAGE);
    expect(slip(card(2, {})).querySelector(".scanned")).toBeNull();
  });
});
