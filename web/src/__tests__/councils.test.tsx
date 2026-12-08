/** "Reset filters" on the list of councils (the audit of December 2026, WCS-04): shown while any choice is made,
 * beside "Try fewer of them" when nothing matches; it puts every choice back, shows the whole list, says so politely
 * and puts the cursor in the name box. */
import { act, fireEvent, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const row = (gss: string, name: string, nation: string, control: string) => ({
  gss, name, nation, type: "district", type_name: "District council", region: "R", region_name: "A region",
  site: null, status: "ok", loaded: true, meetings: 10, named_votes: 2, from: "2018-05-01", coverage: "full",
  reasons: [], control: { party: control, name: control },
});
const COUNCILS = [row("E1", "Barnsley", "england", "Labour"), row("W1", "Cardiff", "wales", "Labour"),
  row("E2", "Guildford", "england", "Liberal Democrats")];

beforeEach(async () => {
  vi.resetModules();
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify({ totals: {}, councils: COUNCILS })))));
  document.body.innerHTML = '<div id="app"></div>';
  await act(async () => {
    await import("../councils");
  });
  await act(async () => {
    await new Promise((r) => setTimeout(r, 0));
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

const reset = () => screen.queryByRole("button", { name: "Reset filters" });

describe("Reset filters", () => {
  it("is shown only while a choice is made", () => {
    expect(screen.getByRole("heading", { name: "Covered (3)" })).toBeTruthy();
    expect(reset()).toBeNull();
    fireEvent.change(screen.getByLabelText("Nation"), { target: { value: "wales" } });
    expect(screen.getByRole("heading", { name: "Covered (1)" })).toBeTruthy();
    expect(reset()).not.toBeNull();
  });

  it("sits beside “Try fewer of them”, and puts every choice back", () => {
    fireEvent.change(screen.getByLabelText("Council name"), { target: { value: "Bar" } });
    fireEvent.change(screen.getByLabelText("Nation"), { target: { value: "wales" } });
    fireEvent.change(screen.getByLabelText("Coverage"), { target: { value: "full" } });
    fireEvent.change(screen.getByLabelText("In control now"), { target: { value: "Labour" } });
    const note = screen.getByText(/Try fewer of them/);
    expect(note.closest(".filters-after")!.contains(reset())).toBe(true);
    act(() => reset()!.click());
    for (const label of ["Council name", "Nation", "Coverage", "In control now"])
      expect((screen.getByLabelText(label) as HTMLInputElement).value).toBe("");
    expect(screen.getByRole("heading", { name: "Covered (3)" })).toBeTruthy();
    expect(screen.queryByText(/Try fewer of them/)).toBeNull();
    expect(reset()).toBeNull();
    expect(document.activeElement).toBe(screen.getByLabelText("Council name"));
    const said = screen.getByText("Filters reset. Showing all 3 councils.");
    expect(said.closest("[aria-live='polite']")).not.toBeNull();
    // said once: gone with the next choice
    fireEvent.change(screen.getByLabelText("Nation"), { target: { value: "england" } });
    expect(screen.queryByText(/Filters reset/)).toBeNull();
  });
});

/** The postcode box (the research plan of 8 December 2026, C3; decision 70): a plain form that the site's server
 * sends on to the charity's lookup, and what it says when the reader comes back. */
describe("the postcode box", () => {
  it("is on the page, and posts to the site's own server", () => {
    const form = document.querySelector("form#find")!;
    expect(form.getAttribute("action")).toBe("/api/find");
    expect(form.getAttribute("method")).toBe("post");
    expect(form.querySelector('label[for="postcode"]')!.textContent).toBe("Find your council by postcode");
    expect(form.querySelector("input#postcode")!.getAttribute("name")).toBe("postcode");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("names the councils found, or says why none was", async () => {
    const { render } = await import("@testing-library/react");
    const { FindByPostcode } = await import("../councils");
    const two = render(<FindByPostcode all={COUNCILS as never} found={["E2", "E1"]} problem="" />);
    expect(two.container.textContent).toContain(
      "That postcode is in the area of two councils: Guildford (district council) and Barnsley (district council).");
    expect(two.container.querySelector('a[href="/councils/E2"]')!.textContent).toBe("Guildford");
    two.unmount();
    const none = render(<FindByPostcode all={COUNCILS as never} found={[]} problem="notfound" />);
    expect(none.getByRole("alert").textContent).toMatch(/^No council was found for that postcode\./);
    expect(none.container.querySelector("input")!.getAttribute("aria-invalid")).toBe("true");
  });
});
