/** A named vote the parser may have read slightly wrongly is shown behind a health warning (decision 81): on its page
 * the warning stands in place of its names and counts until the reader presses "Show the vote", and every list that
 * links to it marks it "may be misread". Every other vote is as it was. */
import { act, fireEvent, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { VoteLink, VotePage } from "../api";
import { VoteLinks } from "../components/VoteLinks";
import { CAUTION_MARK, CAUTION_SHOW, CAUTION_TITLE, CAUTION_WARNING } from "../format";

const VOTE: VotePage = {
  vote_id: "E08000038:1:1:0", date: "2019-03-06", committee: "Full Council", kind: "council", item: "Motion 1",
  number: "1.", question: "motion", outcome: "carried", url: "https://example.org/items/1",
  counts: { for: 1, against: 1, abstain: 0 },
  by_party: { for: [{ party: "Labour", n: 1 }], against: [{ party: "Labour", n: 1 }], abstain: [] },
  partial: false, heading: "Motion 1", gss: "E08000038", council: "Barnsley Metropolitan Borough Council",
  control: "Labour", excerpt: "For the motion: Councillor Archer. Against: Councillor Baker.", from_table: false,
  members: [
    { side: "for", name: "Ann Archer", written: "Archer", matched: true, party: "Labour" },
    { side: "against", name: "Bill Baker", written: "Baker", matched: true, party: "Labour" },
  ],
};

const link = (vote_id: string, more: Partial<VoteLink> = {}): VoteLink => ({
  vote_id, date: "2019-03-06", heading: `Vote ${vote_id}`, label: null, outcome: "carried",
  counts: { for: 3, against: 1, abstain: 0 }, partial: false, question: "motion", kind: "council", item: "Motion 1",
  ...more,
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

describe("a named vote shown behind a health warning", () => {
  it("puts the warning in place of its names and counts until the reader asks for them", async () => {
    const page = await votePage({ ...VOTE, caution: true });
    const panel = page.querySelector(".wts-note--warn.caution")!;
    expect(panel.querySelector(".wts-note__title")?.textContent).toBe(CAUTION_TITLE);
    expect(panel.textContent).toContain(CAUTION_WARNING);
    expect(panel.querySelector("a")?.getAttribute("href")).toBe(VOTE.url);
    expect(panel.querySelector("a")?.textContent).toBe("The item in the council’s own minutes");

    const record = page.querySelector<HTMLElement>("#vote-record")!;
    const button = panel.querySelector("button")!;
    expect(record.hidden).toBe(true);
    expect(record.textContent).toContain("Ann Archer");
    expect(button.textContent).toBe(CAUTION_SHOW);
    expect(button.getAttribute("type")).toBe("button");
    expect(button.getAttribute("aria-controls")).toBe("vote-record");
    expect(button.getAttribute("aria-expanded")).toBe("false");
    // the warning comes before the names, and the passage from the minutes is shown as ever
    expect(panel.compareDocumentPosition(record) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(page.querySelector("blockquote.excerpt")?.textContent).toBe(VOTE.excerpt);

    await act(async () => {
      fireEvent.click(button);
    });
    expect(record.hidden).toBe(false);
    expect(button.getAttribute("aria-expanded")).toBe("true");
    expect(button.textContent).toBe("Hide the vote");
    expect(record.querySelectorAll(".vote-side").length).toBe(2);
    await act(async () => {
      fireEvent.click(button);
    });
    expect(record.hidden).toBe(true);
  });

  it("says nothing on any other vote's page, whose names are shown as they are", async () => {
    const page = await votePage(VOTE);
    expect(page.querySelector(".caution")).toBeNull();
    expect(page.querySelector("#vote-record")).toBeNull();
    expect(page.textContent).not.toContain(CAUTION_WARNING);
    expect(page.querySelectorAll(".vote-side").length).toBe(2);
  });

  it("is marked wherever a list links to it, and no other vote is", async () => {
    const { container } = render(
      <VoteLinks votes={[link("E08000038:1:1:0", { caution: true }), link("E08000038:1:1:1")]} />,
    );
    const items = [...container.querySelectorAll("li")];
    expect(items[0].querySelector(".caution-mark")?.textContent).toBe(CAUTION_MARK);
    expect(items[0].textContent).toMatch(/^Vote E08000038:1:1:0 may be misread: Full council/);
    expect(items[1].querySelector(".caution-mark")).toBeNull();

    const page = await votePage({ ...VOTE, siblings: [link("E08000038:1:1:1", { caution: true })],
      later: link("E08000038:2:1:0", { caution: true }) });
    expect(page.querySelector(".vote-links .caution-mark")?.textContent).toBe(CAUTION_MARK);
    expect(page.querySelector(".vote-steps .caution-mark")?.textContent).toBe(CAUTION_MARK);
    expect(page.querySelector(".caution")).toBeNull();
  });
});
