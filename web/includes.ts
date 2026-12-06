/** The include step of the build (vite.config.ts), kept apart from it so the tests can run it on the pages as they
 * are written (src/__tests__/privacy.test.ts).
 *
 * Pages share one head, header and footer: <!--#include header--> pulls in partials/header.html, and
 * <!--#include family/shelf--> the Where They Stand family kit's public/family/shelf.html (README, "The Where They
 * Stand family"). The kit's footer.html leaves <!-- wts:notices --> for the site's licence sentence, which is
 * partials/notices.html.
 *
 * The privacy notices take the blocks every Where They Stand site shares from the kit too (kit 2.9.0; decision 61):
 * <!--#include privacy/rights--> pulls in privacy/rights.html, and <!--#include privacy/measurement/rights--> the
 * same block as it reads while measurement is on. That folder is beside the pages, not under public/, so the build
 * copies none of it: its words reach a reader only inside a notice. */

const INCLUDE = /<!--#include ((?:family\/|privacy\/(?:measurement\/)?)?[\w-]+)-->/g;

/** The file an include names, from this folder (web/). */
export function includeFile(name: string): string {
  if (name.startsWith("family/")) return `public/${name}.html`;
  if (name.startsWith("privacy/")) return `${name}.html`;
  return `partials/${name}.html`;
}

/** A page with each include line replaced by its file, which `read` fetches by the path includeFile gives. An include
 * line that names no file this step knows is a mistake that would drop a section from a page, so it stops the build. */
export function withIncludes(html: string, read: (file: string) => string): string {
  for (let depth = 0; depth < 5 && html.includes("<!--#include "); depth++) {
    html = html.replace(INCLUDE, (_m, name: string) => read(includeFile(name)));
  }
  const left = html.match(/<!--#include[^>]*>/);
  if (left) throw new Error(`an include the build can't place: ${left[0]}`);
  return html.replace("<!-- wts:notices -->", () => read(includeFile("notices")).trim());
}
