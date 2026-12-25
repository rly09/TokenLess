// The adapters without a browser. Finding and inserting is tested in insert.ts, with real editors.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { chatgpt } from "../src/sites/chatgpt.ts";
import { claude } from "../src/sites/claude.ts";
import { isOn } from "../src/sites/site.ts";
import { SITES } from "../src/sites/tab.ts";

test("each adapter knows its own website only", () => {
  for (const address of ["https://chatgpt.com/", "https://chatgpt.com/c/1?x=https://claude.ai/"]) {
    assert.deepEqual([isOn(chatgpt, address), isOn(claude, address)], [true, false]);
  }
  for (const address of ["https://claude.ai/new", "https://claude.ai/chat/1#chatgpt.com"]) {
    assert.deepEqual([isOn(chatgpt, address), isOn(claude, address)], [false, true]);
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
