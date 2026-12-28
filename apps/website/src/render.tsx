import type { VNode } from "preact";
import { renderToString } from "preact-render-to-string";
import { Docs } from "./pages/docs.tsx";
import { Home } from "./pages/home.tsx";
import { HowItWorks } from "./pages/how-it-works.tsx";
import { NotFound } from "./pages/not-found.tsx";
import { address, type Site, use } from "./site.ts";

const VIEWS: Record<string, () => VNode> = {
  "index.html": Home,
  "how-it-works.html": HowItWorks,
  "docs.html": Docs,
  "404.html": NotFound,
};

/** The text of every file that is made from code, by its name in dist/. */
export function render(site: Site): Record<string, string> {
  use(site);
  const paths = ["/", "/how-it-works", "/docs"];
  const places = paths.map((path) => `<url><loc>${address(path)}</loc></url>`).join("");
  return {
    ...Object.fromEntries(
      Object.entries(VIEWS).map(([name, View]) => [
        name,
        `<!doctype html>${renderToString(<View />)}`,
      ]),
    ),
    "robots.txt": `User-agent: *\nAllow: /\nSitemap: ${address("/sitemap.xml")}\n`,
    "sitemap.xml": `<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${places}</urlset>`,
  };
}
