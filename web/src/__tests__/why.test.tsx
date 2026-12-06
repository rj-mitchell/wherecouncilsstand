import { describe, expect, it } from "vitest";
import home from "../../index.html?raw";
import about from "../../about.html?raw";
import methodology from "../../methodology.html?raw";
import partial from "../../partials/why.html?raw";

// the charity's glossary, "AI briefings": the line under the question box, and points 1 to 5 for this site
const LINE = "Briefings are written by AI from the official record only, and every citation is checked.";
const POINTS = [
  "The AI is given only the council minutes and votes found for your question and may use nothing else.",
  "Each point links to its source. Citations are checked against the source text, quotations are checked word for word, and sentences that no source supports are flagged.",
  "Councils’ minutes are read in every day.",
  "If the record holds nothing relevant, the site says “No records found”.",
  "Evidence is drawn from across councils run by different parties.",
];

/** The home page's checking panel, as the page's own HTML has it (decision 43). */
function panel(): HTMLElement {
  const page = new DOMParser().parseFromString(home, "text/html");
  return page.querySelector<HTMLElement>("section.wts-proof")!;
}
const flat = (e: Element) => e.textContent!.replace(/\s+/g, " ").trim();

describe("the line on AI briefings and its fold-out, in the home page's checking panel", () => {
  it("says the family's line once, under the panel's heading, in the page's own HTML", () => {
    const head = panel().querySelector(".proof__head")!;
    expect(flat(head.querySelector("h2")!)).toBe("Checked against the council minutes");
    expect(flat(head.querySelector(".proof__line")!)).toBe(LINE);
    expect(home.split(LINE).length - 1).toBe(1);
    expect(panel().querySelector("script")).toBeNull();
  });

  it("has a real disclosure after the proof's line, closed until the reader opens it", () => {
    const details = panel().querySelector("details.why")!;
    expect(details.hasAttribute("open")).toBe(false);
    expect(flat(details.querySelector("summary")!)).toBe("How the briefings are checked");
    expect(details.previousElementSibling!.classList.contains("wts-proof__line")).toBe(true);
  });

  it("opens to the family's five points as plain sentences; the proof's line links to the methodology (kit 2.8.0)", () => {
    const details = panel().querySelector("details.why")!;
    expect([...details.querySelectorAll("li")].map(flat)).toEqual(POINTS);
    expect(details.querySelector("strong")).toBeNull();
    const line = panel().querySelector(".wts-proof__line")!;
    expect(flat(line)).toBe("Every quotation is checked word for word against the record before you see it. How it’s checked");
    const link = line.querySelector("a")!;
    expect(flat(link)).toBe("How it’s checked");
    expect(link.getAttribute("href")).toBe("/methodology#ai-briefings");
    // no numbered steps since kit 2.8.0 (the owner, 5 December 2026)
    expect(panel().querySelector(".wts-proof__steps")).toBeNull();
  });
});

describe("the longer section on the About and methodology pages", () => {
  it("is headed as the glossary says, in plain paragraphs", () => {
    expect(partial).toContain('<h2 id="ai-briefings">AI briefings</h2>');
    expect(partial).toContain(">What the model is given</h3>");
    expect(partial).toContain("<h3>How it is checked</h3>");
    expect(partial).toContain("Briefings are written by AI.");
    expect(partial).not.toContain("<strong>");
  });

  it("is on the methodology page; About says it in its own words, under the same heading (decision 57)", () => {
    expect(methodology).toContain("<!--#include why-->");
    expect(about).toContain('<h2 id="ai-briefings">AI briefings</h2>');
    expect(about).toContain("written by AI from the minutes found for your question and nothing else");
    expect(about).toContain("sentences that no source supports are flagged");
    expect(about).toContain("the site says “No records found”");
  });
});
