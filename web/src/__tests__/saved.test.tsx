/** A saved briefing's own page (/b/<id>): the briefing comes first, under a heading that is its title (decision 33),
 * and the question box after it, as on Where MPs Stand (the UX audit of December 2026). The home page's checking
 * panel and questions to try are not shown. */
import { act } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import home from "../../index.html?raw";
import shown from "./fixtures/shown-briefing.json";

const meta = { totals: { meetings: 12, named_votes: 3, loaded: 3 }, start: "2018-05-01", examples: ["What about libraries?"],
  regions: {}, types: {} };
const saved = { id: "abc123", at: "2026-11-29T08:00:00Z", question: "What have councils decided about bins?", options: {},
  events: [{ type: "sources", sources: shown.sources }, { type: "final", answer: shown.answer }] };
const tick = () => act(async () => { for (let i = 0; i < 5; i++) await new Promise((r) => setTimeout(r, 0)); });

beforeEach(async () => {
  vi.resetModules();
  vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("reduce"), addEventListener() {}, removeEventListener() {} }));
  vi.stubGlobal("requestAnimationFrame", (f: FrameRequestCallback) => setTimeout(() => f(0), 0));
  vi.stubGlobal("fetch", vi.fn((url: string) => {
    if (url === "/api/meta") return Promise.resolve(new Response(JSON.stringify(meta), { status: 200 }));
    if (url === "/api/briefings/abc123") return Promise.resolve(new Response(JSON.stringify(saved), { status: 200 }));
    return Promise.reject(new TypeError("Failed to fetch"));
  }));
  history.replaceState(null, "", "/b/abc123");
  const page = new DOMParser().parseFromString(home.replace(/<!--#include \w+-->/g, ""), "text/html");
  page.querySelector("script[src]")?.remove();
  document.body.innerHTML = page.body.innerHTML;
  await act(async () => {
    await import("../ask");
  });
  await tick();
});

afterEach(() => {
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
  document.body.innerHTML = "";
});

describe("a saved briefing's page", () => {
  it("shows the briefing first, then the question box", () => {
    const app = document.getElementById("app")!;
    const h1 = document.querySelectorAll("h1");
    expect(h1).toHaveLength(1);
    expect(h1[0].textContent).toBe("Briefing from council minutes, 29 November 2026");
    const briefing = app.querySelector("article.briefing")!;
    const box = app.querySelector("form.wts-ask")!;
    expect(briefing).not.toBeNull();
    expect(box).not.toBeNull();
    expect(h1[0].compareDocumentPosition(briefing) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(briefing.compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(briefing.textContent).toContain("Asked by a reader: What have councils decided about bins?");
    // the home page's heading is the question box's, under the briefing
    expect(box.closest(".home-top")!.querySelector("h2")!.textContent).toBe("Council decisions, from the minutes");
  });

  it("leaves out the home page's checking panel and questions to try", () => {
    expect(document.getElementById("proof")!.hidden).toBe(true);
    expect(document.getElementById("app-rest")!.textContent).toBe("");
    expect(document.body.textContent).not.toContain("Questions to try");
  });
});
