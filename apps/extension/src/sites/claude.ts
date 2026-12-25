import type { Site } from "./site.ts";

/** From earlier knowledge: without an account, claude.ai shows only the page to sign in. */
export const claude: Site = {
  id: "claude",
  name: "Claude",
  origin: "https://claude.ai",
  composers: [
    '[data-testid="chat-input"][contenteditable="true"]',
    '[contenteditable="true"][aria-label*="Claude"]',
    'fieldset [contenteditable="true"]',
  ],
  ignore: '[data-testid="user-message"], nav, [role="dialog"], [role="search"]',
};
