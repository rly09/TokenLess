// The adapters without a browser. Finding and inserting is tested in insert.ts, with real editors.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { isOn } from "../src/sites/site.ts";
import { SITES } from "../src/sites/tab.ts";

test("each adapter knows its own website only", () => {
  const known = (address: string) =>
    SITES.filter((site) => isOn(site, address)).map((site) => site.id);
  for (const [address, id] of [
    ["https://chatgpt.com/", "chatgpt"],
    ["https://chatgpt.com/c/1?x=https://claude.ai/", "chatgpt"],
    ["https://claude.ai/new", "claude"],
    ["https://claude.ai/chat/1#chatgpt.com", "claude"],
    ["https://gemini.google.com/app", "gemini"],
    ["https://gemini.google.com/u/1/app/1?q=www.perplexity.ai", "gemini"],
    ["https://www.perplexity.ai/", "perplexity"],
    ["https://www.perplexity.ai/search/1#gemini.google.com", "perplexity"],
  ] as const) {
    assert.deepEqual(known(address), [id], address);
  }
});

test("addresses that only look similar are not accepted", () => {
  for (const address of [
    "",
    "https://chatgpt.com.example.com/",
    "https://chatgpt.com@example.com/",
    "https://example.com/https://chatgpt.com/",
    "http://chatgpt.com/",
    "https://chatgpt.com:8443/",
    "https://evil-claude.ai/",
    "https://platform.claude.ai/",
    "https://google.com/",
    "https://accounts.google.com/",
    "https://aistudio.google.com/",
    "https://evil-gemini.google.com/",
    "https://gemini.google.com.example.com/",
    "http://gemini.google.com/",
    "https://perplexity.ai.example.com/",
    "https://api.perplexity.ai/",
    "http://www.perplexity.ai/",
    "chrome://extensions/",
  ]) {
    assert.ok(!SITES.some((site) => isOn(site, address)), address);
  }
});

test("the manifest allows to ask for exactly these websites", () => {
  const file = new URL("../static/manifest.json", import.meta.url);
  const manifest = JSON.parse(readFileSync(file, "utf8"));
  assert.deepEqual(
    manifest.optional_host_permissions,
    SITES.map((site) => `${site.origin}/*`),
  );
});
