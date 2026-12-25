import type { Site } from "./site.ts";

/** From earlier knowledge: without an account, claude.ai shows only the page to sign in. */
export const claude: Site = {
  id: "claude",
  name: "Claude",
  origin: "https://claude.ai",
  composers: [
    '[data-testid="chat-input"][contenteditable="true"]',
    // The whole label: settings and feedback also have fields with "Claude" in their labels.
    '.ProseMirror[contenteditable="true"][aria-label="Write your prompt to Claude"]',
  ],
  ignore: '[data-testid="user-message"], nav, dialog, [role="dialog"], [role="search"]',
};
