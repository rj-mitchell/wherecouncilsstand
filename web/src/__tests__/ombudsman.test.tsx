/** The Local Government and Social Care Ombudsman's figures on a council's page (decision 72): each year as it
 * publishes them, its own words for what it counts, its source, the years and its copyright, and nothing that ranks
 * or compares the council. */
import { act } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const OMBUDSMAN = {
  publisher: "Local Government and Social Care Ombudsman",
  data: "https://www.lgo.org.uk/information-centre/reports/annual-review-reports/local-government-complaint-reviews",
  page: "https://www.lgo.org.uk/your-councils-performance/kent-county-council/statistics",
  copyright: "© Commission for Local Administration in England",
  years: [
    { year: "2025-26", decided: 1234, investigated: 128, upheld: 113, uphold_rate: "88%", compliance_outcomes: 107,
      compliance_rate: "100%", sheet: "https://www.lgo.org.uk/assets/attach/1/a.xlsx" },
    { year: "2018-19", decided: 6, investigated: 0, upheld: 0, uphold_rate: null, compliance_outcomes: 0,
      compliance_rate: null, sheet: "https://www.lgo.org.uk/assets/attach/2/b.xlsx" },
  ],
};
const COUNCIL = {
  gss: "E10000016", name: "Kent County Council", nation: "england", type: "county", type_name: "County council",
  region: "E12000008", region_name: "South East", site: null, status: "none", loaded: false, coverage: "not_yet",
  reasons: ["It doesn’t publish its minutes through a system we can read yet."], control_timeline: [], seats: null,
  by_year: [], votes: [], recent: [], landlords: null, mps: null, ombudsman: OMBUDSMAN as unknown,
};

function serve(council: object) {
  vi.stubGlobal("fetch", vi.fn((url: string) =>
    Promise.resolve(new Response(JSON.stringify(url.startsWith("/api/statements") ? { statements: [] } : council),
      { status: 200, headers: { "Content-Type": "application/json" } }))));
}

async function draw() {
  await act(async () => {
    await import("../council");
  });
  await act(async () => {
    await new Promise((r) => setTimeout(r, 0));
  });
}

beforeEach(() => {
  vi.resetModules();
  document.body.innerHTML = '<div id="app"></div>';
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("the Ombudsman's figures", () => {
  it("gives each year as published, with the source, the years and the copyright", async () => {
    serve(COUNCIL);
    await draw();
    const section = document.querySelector("section.ombudsman")!;
    expect(section.querySelector("h2")!.textContent).toBe("Complaints to the Ombudsman");
    const rows = [...section.querySelectorAll("tbody tr")].map((tr) =>
      [...tr.querySelectorAll("th, td")].map((c) => c.textContent));
    expect(rows).toEqual([
      ["2025–26", "1,234", "128", "113", "88%", "100% of 107"],
      ["2018–19", "6", "0", "0", "No investigations", "None recorded"],
    ]);
    // on a phone each figure is labelled with its column
    expect([...section.querySelectorAll("tbody tr:first-child td")].map((c) => c.getAttribute("data-label")))
      .toEqual(["Decided", "Investigated", "Upheld", "Uphold rate", "Compliance with recommendations"]);
    const text = section.textContent!;
    expect(text).toContain("“we completed an investigation and found evidence of fault, or the organisation provided a suitable remedy early on”");
    expect(text).toContain("annual review data, 2018–19 to 2025–26. © Commission for Local Administration in England. Its page for this council");
    expect([...section.querySelectorAll("a")].map((a) => a.getAttribute("href"))).toEqual([OMBUDSMAN.data, OMBUDSMAN.page]);
    expect(text).not.toMatch(/\b(average|rank|worst|best|poor|similar authorities)\b/i);
  });

  it("is left out for a council the Ombudsman has no figures for", async () => {
    serve({ ...COUNCIL, gss: "W06000015", name: "Cardiff Council", nation: "wales", ombudsman: null });
    await draw();
    expect(document.querySelector("h1")!.textContent).toBe("Cardiff Council");
    expect(document.querySelector("section.ombudsman")).toBeNull();
  });
});
