import type { Site } from "./site.ts";

export const chatgpt: Site = {
  id: "chatgpt",
  name: "ChatGPT",
  origin: "https://chatgpt.com",
  composers: [
    "#prompt-textarea", // the editor when signed in, from earlier knowledge
    "textarea[data-mobile-composer-prompt]", // signed out, seen on 2026-12-25
    'form :is(textarea, [contenteditable="true"])[aria-label*="ChatGPT"]',
    'form [contenteditable="true"]',
  ],
  ignore: '[data-message-author-role], article, nav, [role="dialog"], [role="search"]',
};
