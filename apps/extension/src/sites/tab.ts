/** The tab beside the panel: which website it shows, the permission for it, and the insertion.
 *
 *  Without a permission the browser does not tell the address of a tab. So before the first
 *  permission nobody can know which website is open, and the user has to say it. */

import { chatgpt } from "./chatgpt.ts";
import { claude } from "./claude.ts";
import { gemini } from "./gemini.ts";
import { inPage, type Mode, type PageAnswer, type PageRequest } from "./page.ts";
import { perplexity } from "./perplexity.ts";
import { isOn, type Site } from "./site.ts";

export const SITES: readonly Site[] = [chatgpt, claude, gemini, perplexity];

export type Seen =
  | { kind: "site"; site: Site; tab: number; address: string }
  | { kind: "unknown"; possible: Site[] } // of these sites, there is no permission yet
  | { kind: "other" };

const pattern = (site: Site) => ({ origins: [`${site.origin}/*`] });

export async function see(): Promise<Seen> {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab?.id === undefined) return { kind: "other" };
  if (tab.url) {
    const address = tab.url;
    const site = SITES.find((one) => isOn(one, address));
    return site ? { kind: "site", site, tab: tab.id, address } : { kind: "other" };
  }
  const allowed = await Promise.all(
    SITES.map((site) => chrome.permissions.contains(pattern(site))),
  );
  const possible = SITES.filter((_, number) => !allowed[number]);
  return possible.length > 0 ? { kind: "unknown", possible } : { kind: "other" };
}

/** Must be called directly in a click. Asks for this one website, and only if necessary. */
export const allow = (site: Site): Promise<boolean> => chrome.permissions.request(pattern(site));

export const forget = (site: Site): Promise<boolean> => chrome.permissions.remove(pattern(site));

export const look = (site: Site, tab: number): Promise<PageAnswer> => run(site, tab);

export const insert = (site: Site, tab: number, text: string, mode: Mode): Promise<PageAnswer> =>
  run(site, tab, { text, mode });

async function run(site: Site, tab: number, insert?: PageRequest["insert"]): Promise<PageAnswer> {
  const { origin, composers, onlyKnown = false, ignore } = site;
  const request: PageRequest = { origin, composers, onlyKnown, ignore, ...(insert && { insert }) };
  const [frame] = await chrome.scripting.executeScript({
    target: { tabId: tab }, // only the page itself, no frames in it
    func: inPage,
    args: [request],
  });
  if (!frame?.result) throw new Error("The page gave no answer.");
  return frame.result;
}

/** Calls back when another tab or website may be beside the panel. `loading` is a tab that loads a
 *  page, possibly the same one again. Returns how to stop. */
export function watch(changed: (loading?: number) => void): () => void {
  const other = () => changed();
  const updated = (tab: number, change: { status?: string; url?: string }) => {
    if (change.status === "loading") changed(tab);
    else if (change.status || change.url) changed();
  };
  chrome.tabs.onActivated.addListener(other);
  chrome.tabs.onUpdated.addListener(updated);
  chrome.permissions.onAdded.addListener(other);
  chrome.permissions.onRemoved.addListener(other);
  return () => {
    chrome.tabs.onActivated.removeListener(other);
    chrome.tabs.onUpdated.removeListener(updated);
    chrome.permissions.onAdded.removeListener(other);
    chrome.permissions.onRemoved.removeListener(other);
  };
}
