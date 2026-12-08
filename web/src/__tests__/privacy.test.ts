/** The privacy notices take the blocks every Where They Stand site shares from the family kit (kit 2.9.0; decision
 * 61): web/privacy.html and web/privacy-measurement.html have an include line where each block goes, and the build's
 * include step (web/includes.ts, which vite.config.ts runs on every page) puts the kit's file from web/privacy in its
 * place. This runs that step over both notices as they are written and reads the result as a browser would: each
 * block's words from the kit's privacy.json are there once, in their place, under headings like the site's own.
 * tests/test_privacy_blocks.py checks that the folder is the kit's, untouched, and not served. */
import { describe, expect, it } from "vitest";
import { includeFile, withIncludes } from "../../includes";
import json from "../../privacy/privacy.json?raw";

type Block = { heading?: string; id?: string; paragraphs: string[] };
const kit = JSON.parse(json) as Record<"plain" | "measurement", Record<string, Block>>;

// every file an include can name, by its path from web/, as the build reads them from the disk
const files: Record<string, string> = {};
const sources = {
  ...import.meta.glob("../../*.html", { query: "?raw", import: "default", eager: true }),
  ...import.meta.glob("../../partials/*.html", { query: "?raw", import: "default", eager: true }),
  ...import.meta.glob("../../public/family/*.html", { query: "?raw", import: "default", eager: true }),
  ...import.meta.glob("../../privacy/**/*.html", { query: "?raw", import: "default", eager: true }),
};
for (const [path, text] of Object.entries(sources)) files[path.replace("../../", "")] = text as string;
const read = (file: string) => {
  if (!(file in files)) throw new Error(`no such file: ${file}`);
  return files[file];
};

const NOTICES = { "privacy.html": "plain", "privacy-measurement.html": "measurement" } as const;
const SITES_OWN = ["Visitors", "People named in council records", "Legal basis"];
const flat = (s: string) => s.replace(/\s+/g, " ").trim();
/** A paragraph of privacy.json as a reader sees it: a link is its words. */
const words = (paragraph: string) => paragraph.replace(/\[([^\]]+)\]\([^)\s]+\)/g, "$1");
const links = (paragraph: string) => [...paragraph.matchAll(/\[([^\]]+)\]\(([^)\s]+)\)/g)].map((m) => [m[1], m[2]]);
const count = (all: string, part: string) => all.split(part).length - 1;

function built(name: string): { html: string; main: HTMLElement } {
  const html = withIncludes(read(name), read);
  return { html, main: new DOMParser().parseFromString(html, "text/html").querySelector("main")! };
}

describe("the build's include step", () => {
  it("finds a page's own partials, the kit's files and the kit's privacy blocks", () => {
    expect(includeFile("header")).toBe("partials/header.html");
    expect(includeFile("family/shelf")).toBe("public/family/shelf.html");
    expect(includeFile("privacy/rights")).toBe("privacy/rights.html");
    expect(includeFile("privacy/measurement/measurement")).toBe("privacy/measurement/measurement.html");
    // nothing of the privacy folder is under public/, which the build copies to the site as it is
    expect(Object.keys(files).filter((f) => f.startsWith("privacy/")).length).toBe(11);
    expect(Object.keys(files).some((f) => f.startsWith("public/") && f.includes("privacy"))).toBe(false);
  });

  it("stops at an include it can't place, where it would have dropped a section from the page", () => {
    expect(() => withIncludes("<main><!--#include privacy/../partials/why--></main>", read)).toThrow(/can't place/);
    expect(() => withIncludes("<main><!--#include other/rights--></main>", read)).toThrow(/can't place/);
    expect(() => withIncludes("<main><!--#include privacy/no-such-block--></main>", read)).toThrow(/no such file/);
  });

  it("leaves no include line in any page", () => {
    for (const page of Object.keys(files).filter((f) => !f.includes("/"))) {
      expect(withIncludes(read(page), read), page).not.toContain("#include");
    }
  });
});

describe.each(Object.entries(NOTICES))("%s, as the build makes it", (name, variant) => {
  const blocks = kit[variant];
  const { html, main } = built(name);
  const seen = flat(main.textContent!);
  const headings = [...main.querySelectorAll("h2")];

  it("takes its blocks from its own set of the kit's files", () => {
    const set = variant === "plain" ? /<!--#include privacy\/[\w-]+-->/g : /<!--#include privacy\/measurement\/[\w-]+-->/g;
    const lines = read(name).match(/<!--#include privacy\/[\w/-]+-->/g)!;
    expect(lines).toEqual(read(name).match(set));
    expect(lines.length).toBe(Object.keys(blocks).length);
    expect(new Set(lines).size).toBe(lines.length);
  });

  it("holds each block's words once, with its links", () => {
    for (const [key, block] of Object.entries(blocks)) {
      for (const paragraph of block.paragraphs) {
        expect(count(seen, words(paragraph)), `${key}: ${paragraph.slice(0, 40)}`).toBe(1);
        // and no second paragraph that starts as it does: an old copy of the block left in the page
        expect(count(seen, words(paragraph).split(" ").slice(0, 4).join(" ")), key).toBe(1);
        const p = [...main.querySelectorAll("p")].filter((e) => flat(e.textContent!) === words(paragraph));
        expect(p.length, key).toBe(1);
        expect([...p[0].querySelectorAll("a")].map((a) => [flat(a.textContent!), a.getAttribute("href")])).toEqual(
          links(paragraph));
      }
    }
  });

  it("has each block's heading once, an <h2> like the site's own, with the kit's id where it has one", () => {
    const kits = Object.values(blocks).filter((b) => b.heading);
    expect(kits.length).toBe(Object.keys(blocks).length - 1);     // all but the paragraph about Cloudflare
    for (const block of kits) {
      const found = headings.filter((h) => flat(h.textContent!) === block.heading);
      expect(found.length, block.heading).toBe(1);
      expect(found[0].id).toBe(block.id ?? "");
      expect(found[0].className).toBe("");
      // straight after it, the block's paragraphs, in order
      let next = found[0].nextElementSibling;
      for (const paragraph of block.paragraphs) {
        expect(next?.tagName).toBe("P");
        expect(flat(next!.textContent!)).toBe(words(paragraph));
        next = next!.nextElementSibling;
      }
    }
    // every heading is the kit's or one of the site's own three; none is said twice
    const said = headings.map((h) => flat(h.textContent!));
    expect(new Set(said).size).toBe(said.length);
    expect(said.filter((h) => !kits.some((b) => b.heading === h))).toEqual(SITES_OWN);
    expect(main.querySelectorAll("h1").length).toBe(1);
    expect(main.querySelector("h3, h4")).toBeNull();
  });

  it("keeps the blocks where they stood, the paragraph about Cloudflare as one item under “Visitors”", () => {
    const order = ["Data controller", "Visitors"];
    if (variant === "measurement") order.push(blocks.measurement.heading!);
    order.push("People named in council records", "Outside the UK", "Legal basis", "Your rights", "Complaints");
    expect(headings.map((h) => flat(h.textContent!))).toEqual(order);
    const list = headings[1].nextElementSibling!;
    expect(list.tagName).toBe("UL");
    const items = [...list.children];
    expect(items.length).toBe(10);   // 8 December 2026 (decision 70): the postcode box's item, after Cloudflare's
    const item = items.filter((li) => flat(li.textContent!) === words(blocks.cloudflare.paragraphs[0]));
    expect(item.length).toBe(1);
    expect(items.indexOf(item[0])).toBe(6);
    expect(item[0].children.length).toBe(1);
    expect(item[0].firstElementChild!.tagName).toBe("P");
    expect(flat(items[5].textContent!)).toMatch(/^Your question and the minutes found are sent to Anthropic/);
    expect(flat(items[7].textContent!)).toMatch(/^A postcode typed in the box on the councils page is sent, from the site’s server/);
    expect(flat(items[8].textContent!)).toMatch(/^The site runs on a virtual server rented from Hostkey/);
    expect(items.filter((li) => li.querySelector("p")).length).toBe(1);
  });

  it(variant === "plain" ? "says nothing of measurement" : "is still a draft, by the kit's number and its own date", () => {
    if (variant === "plain") {
      expect(html).not.toContain("NNNNNNN");
      expect(html).not.toContain('id="measurement"');
      expect(seen).not.toContain("Google LLC");
      expect(seen).toContain("Last updated 8 December 2026. Data controller");
    } else {
      expect(count(html, "NNNNNNN")).toBe(1);
      expect(read(name)).not.toContain("NNNNNNN");
      expect(seen).toContain("Last updated 8 December 2026 (draft, for when measurement is turned on).");
      expect(main.querySelector("h2#measurement")).not.toBeNull();
    }
  });
});
