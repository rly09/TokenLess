import type { Site } from "./site.ts";

export const chatgpt: Site = {
  id: "chatgpt",
  name: "ChatGPT",
  origin: "https://chatgpt.com",
  composers: [
    '#prompt-textarea:is(textarea, [contenteditable="true"])', // signed in, from earlier knowledge
    "textarea[data-mobile-composer-prompt]", // signed out, seen on 2026-12-25
    // The whole label: settings and feedback also have fields with "ChatGPT" in their labels.
    'form :is(textarea, .ProseMirror[contenteditable="true"])[aria-label="Chat with ChatGPT"]',
    // Signed in, seen on 2026-12-26: no name, and the label "Ask ChatGPT". This mark is not a text
    // in the language of the user.
    'form .ProseMirror[contenteditable="true"][role="textbox"][data-composer-markdown]',
  ],
  ignore: '[data-message-author-role], article, nav, dialog, [role="dialog"], [role="search"]',
};
