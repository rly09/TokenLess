import type { Site } from "./site.ts";

/** The editor is Quill. Everything was seen signed out on 2026-12-25, except what `ignore` names:
 *  that is from earlier knowledge. */
export const gemini: Site = {
  id: "gemini",
  name: "Gemini",
  origin: "https://gemini.google.com",
  composers: [
    'input-area-v2 rich-textarea .ql-editor[contenteditable="true"]',
    'fieldset.input-area-fieldset [contenteditable="true"][role="textbox"]',
    '[contenteditable="true"][role="textbox"][aria-label*="Gemini"]',
  ],
  // The instructions of a Gem and a document in Canvas are written in editors too.
  onlyKnown: true,
  ignore:
    '.ql-clipboard, user-query, model-response, immersive-panel, nav, [role="dialog"], [role="search"]',
};
