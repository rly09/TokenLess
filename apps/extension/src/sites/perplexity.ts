import type { Site } from "./site.ts";

/** The editor is Lexical. The second and third place were seen signed out on 2026-12-25; the first is
 *  from earlier knowledge and was not there. */
export const perplexity: Site = {
  id: "perplexity",
  name: "Perplexity",
  origin: "https://www.perplexity.ai", // perplexity.ai leads here
  composers: [
    '#ask-input:is(textarea, [contenteditable="true"])',
    '[class*="composer"] [data-lexical-editor="true"][role="textbox"]',
    '[data-lexical-editor="true"][role="textbox"][aria-placeholder]',
  ],
  // Projects, automations and pages have text fields of their own.
  onlyKnown: true,
  ignore: 'article, nav, aside, [role="dialog"], [role="search"]',
};
