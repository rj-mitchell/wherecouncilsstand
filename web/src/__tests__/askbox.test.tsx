/** The question box on the home page (decision 43), as Where MPs Stand has it: one box, "Ask" beside it (or "Find"
 * for the sources alone), and under them a choice of three: an executive summary, a detailed briefing, or the sources
 * only with no AI. Each choice sends the server exactly what the controls it replaced sent: the summary, the server's
 * "comprehensive" mode (the "Detailed briefing" check box), or the sources-only request (the "Sources only" button). */
import { act, fireEvent } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import home from "../../index.html?raw";

const Q = "What have councils decided about bin collections?";
const SERVER_TEXT = "<p>The record holds 12 meetings.</p><h2>Questions to try</h2>";
const meta = { totals: { meetings: 12, named_votes: 3, loaded: 3 }, start: "2018-05-01", examples: ["What about libraries?"],
  regions: {}, types: {} };

let asked: Record<string, unknown>[];
const box = () => document.getElementById("question") as HTMLTextAreaElement;
const button = () => document.querySelector<HTMLButtonElement>(".wts-ask button[type=submit]")!;
const radio = (name: RegExp) =>
  [...document.querySelectorAll<HTMLLabelElement>(".wts-ask__kind label")].find((l) => name.test(l.textContent!))!
    .querySelector("input")!;
const tick = () => act(async () => { for (let i = 0; i < 5; i++) await new Promise((r) => setTimeout(r, 0)); });
const type = (text: string) => act(async () => fireEvent.change(box(), { target: { value: text } }));

beforeEach(async () => {
  asked = [];
  vi.resetModules();
  vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("reduce"), addEventListener() {}, removeEventListener() {} }));
  vi.stubGlobal("requestAnimationFrame", (f: FrameRequestCallback) => setTimeout(() => f(0), 0));
  vi.stubGlobal("fetch", vi.fn((url: string, init?: RequestInit) => {
    if (url === "/api/meta") return Promise.resolve(new Response(JSON.stringify(meta), { status: 200 }));
    if (url !== "/api/ask") return Promise.reject(new TypeError("Failed to fetch"));
    asked.push(JSON.parse(String(init!.body)));
    const body = new ReadableStream<Uint8Array>({ start: (c) => {
      c.enqueue(new TextEncoder().encode(`data: ${JSON.stringify({ type: "final", answer: null, note: "No briefing." })}\n\n`));
      c.close();
    } });
    return Promise.resolve(new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } }));
  }));
  history.replaceState(null, "", "/");
  // the page's own places for the app, as index.html has them, the second holding the server's text
  const page = new DOMParser().parseFromString(home.replace(/<!--#include \w+-->/g, ""), "text/html");
  page.querySelector("script[src]")?.remove();
  document.body.innerHTML = page.body.innerHTML;
  document.getElementById("app-rest")!.innerHTML = SERVER_TEXT;
  await act(async () => {
    await import("../ask");
  });
  await tick();
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("the question box", () => {
  it("is one labelled box in a search form, with the three choices as radios in a fieldset with a legend", () => {
    const form = document.querySelector("form.wts-ask")!;
    expect(form.getAttribute("role")).toBe("search");
    expect(form.getAttribute("aria-label")).toBe("Ask a question");
    expect(document.querySelector('label[for="question"]')!.textContent).toBe("Your question");
    expect(box().placeholder).toBe("Ask a question about what councils have discussed or decided");
    expect(box().rows).toBe(2);
    const set = form.querySelector("fieldset.wts-ask__kind")!;
    expect(set.querySelector("legend")!.textContent).toBe("What to show");
    const labels = [...set.querySelectorAll("label")];
    expect(labels.map((l) => l.textContent)).toEqual(["Executive summary (AI)", "Detailed briefing (AI, longer)",
      "Sources only (no AI)"]);
    expect(labels.map((l) => l.querySelector(".wts-ask__note")!.textContent)).toEqual(["(AI)", "(AI, longer)", "(no AI)"]);
    const radios = labels.map((l) => l.querySelector<HTMLInputElement>("input[type=radio]")!);
    expect(new Set(radios.map((r) => r.name))).toEqual(new Set(["kind"]));
    expect(radios.map((r) => r.checked)).toEqual([true, false, false]);
    // no second button, and no check box: the choices are the radios
    expect(form.querySelectorAll("button")).toHaveLength(1);
    expect(form.querySelector("input[type=checkbox]")).toBeNull();
  });

  it("sits above the checking panel, with what the record holds and the questions to try after it", () => {
    const order = [...document.querySelectorAll("#app, #proof, #app-rest, #topics, #latest-votes")].map((e) => e.id);
    expect(order).toEqual(["app", "proof", "app-rest", "topics", "latest-votes"]);
    expect(document.querySelector("#app form.wts-ask")).not.toBeNull();
    const rest = document.getElementById("app-rest")!;
    expect(rest.innerHTML).not.toContain("12 meetings.</p><h2>"); // the server's text gave way to the app
    expect(rest.querySelector(".record")!.textContent).toMatch(/^The record holds 12 meetings and 3 named votes from 3 councils/);
    expect(rest.querySelector("h2")!.textContent).toBe("Questions to try");
    expect(document.querySelectorAll('[role="status"]')).toHaveLength(1);
    expect(document.getElementById("proof")!.hidden).toBe(false);
  });

  it("reads Ask for a briefing and Find for the sources only", async () => {
    expect(button().textContent).toBe("Ask");
    await act(async () => fireEvent.click(radio(/Detailed briefing/)));
    expect(button().textContent).toBe("Ask");
    await act(async () => fireEvent.click(radio(/Sources only/)));
    expect(button().textContent).toBe("Find");
    expect(button().disabled).toBe(false);
  });

  it("sends each choice as the controls it replaced did", async () => {
    await type(Q);
    await act(async () => fireEvent.submit(document.querySelector("form.wts-ask")!));
    await tick();
    await act(async () => fireEvent.click(radio(/Detailed briefing/)));
    await act(async () => fireEvent.submit(document.querySelector("form.wts-ask")!));
    await tick();
    await act(async () => fireEvent.click(radio(/Sources only/)));
    await act(async () => fireEvent.submit(document.querySelector("form.wts-ask")!));
    await tick();
    expect(asked).toEqual([
      { question: Q, mode: "summary", sources_only: false },
      { question: Q, mode: "comprehensive", sources_only: false },
      { question: Q, mode: "summary", sources_only: true },
    ]);
    // the panel is the home page's: not under a briefing
    expect(document.getElementById("proof")!.hidden).toBe(true);
  });

  it("asks on Enter with the choice made, and leaves Shift+Enter for a new line", async () => {
    await type(Q);
    await act(async () => fireEvent.click(radio(/Sources only/)));
    await act(async () => fireEvent.keyDown(box(), { key: "Enter", shiftKey: true }));
    await tick();
    expect(asked).toEqual([]);
    await act(async () => fireEvent.keyDown(box(), { key: "Enter" }));
    await tick();
    expect(asked).toEqual([{ question: Q, mode: "summary", sources_only: true }]);
  });

  it("puts a question to try in the box, and asks nothing until the reader does (decision 57)", async () => {
    await act(async () => fireEvent.click(radio(/Detailed briefing/)));
    await act(async () => fireEvent.click(document.querySelector<HTMLButtonElement>(".examples button")!));
    await tick();
    expect(asked).toEqual([]);
    expect(box().value).toBe("What about libraries?");
    expect(document.activeElement).toBe(box());
    await act(async () => fireEvent.submit(document.querySelector("form.wts-ask")!));
    await tick();
    expect(asked).toEqual([{ question: "What about libraries?", mode: "comprehensive", sources_only: false }]);
  });

  it("says in the tab's title how the briefing is getting on, and gives the title back after", async () => {
    await type(Q);
    const set = vi.spyOn(document, "title", "set");
    await act(async () => fireEvent.submit(document.querySelector("form.wts-ask")!));
    await tick();
    const titles = set.mock.calls.map(([t]) => t);
    set.mockRestore();
    expect(titles[0]).toBe("Searching the record… | Where Councils Stand");
    // no briefing was written (the stub's answer): the briefing's own title at once
    expect(document.title).toMatch(/^Briefing from council minutes, .* \| Where Councils Stand$/);
  });

  it("says “Type a question first.” when asked with nothing typed: under the box, in the status region, and as the box's description", async () => {
    const status = () => document.querySelector('[role="status"]')!.textContent;
    expect(document.getElementById("q-hint")).toBeNull();
    await act(async () => fireEvent.submit(document.querySelector("form.wts-ask")!));
    expect(asked).toEqual([]);
    expect(document.getElementById("q-hint")!.textContent).toBe("Type a question first.");
    expect(box().getAttribute("aria-describedby")).toBe("q-hint");
    expect(status()).toBe("Type a question first.");
    expect(document.activeElement).toBe(box());
    // gone as soon as the reader types
    await type("Bins");
    expect(document.getElementById("q-hint")).toBeNull();
    expect(box().hasAttribute("aria-describedby")).toBe(false);
    expect(status()).toBe("");
  });
});
