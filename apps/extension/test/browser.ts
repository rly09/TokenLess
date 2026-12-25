/** Uses the built extension and the installed TokenLess in a real browser.
 *
 *    npm run test:browser                      Chrome and Brave, if they are installed
 *    SHOTS=/some/folder npm run test:browser   also saves pictures
 *
 *  Everything happens in a temporary home folder that is deleted: the profile, the packs and the
 *  registration, which `tokenless browser install` makes there. Nothing of the user is read. The panel
 *  page is tested in a tab, because a side panel cannot be resized by a program. That the icon opens
 *  the real side panel is a step of its own. */

import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { join } from "node:path";
import type { Browser, Page } from "puppeteer-core";
import {
  at,
  data,
  expected,
  HOST,
  has,
  ID,
  launch,
  name,
  openFiles,
  press,
  shot,
  step,
  tokenless,
  work,
} from "./world.ts";

/** Another extension that asks for the same program. */
const stranger = join(work, "stranger");
mkdirSync(stranger);
writeFileSync(join(stranger, "page.html"), "<title>Stranger</title>");
writeFileSync(
  join(stranger, "manifest.json"),
  JSON.stringify({
    manifest_version: 3,
    name: "Stranger",
    version: "1",
    permissions: ["nativeMessaging"],
  }),
);
/** A website on this computer, the nearest that a page can come. */
const site = createServer((_, response) => {
  response.setHeader("content-type", "text/html");
  response.end("<title>Site</title>");
}).listen(0, "127.0.0.1");

let browser: Browser | undefined;

const search = (page: Page, words: string) =>
  page.locator("::-p-aria(Search all packs)").fill(words);
const preview = (page: Page) => page.$eval(".preview", (element) => element.textContent);

try {
  browser = await launch([at("../dist"), stranger]);
  const extensions = [...(await browser.extensions()).values()];
  const extension = extensions.find((one) => one.name === "TokenLess");
  assert.ok(extension, "The extension was not loaded.");
  const url = `chrome-extension://${ID}/panel.html`;
  const page = await browser.newPage();
  page.setDefaultTimeout(5000);
  await page.setViewport({ width: 380, height: 760, deviceScaleFactor: 2 });
  await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: "light" }]);
  const requests: string[] = [];
  const problems: string[] = [];
  page.on("request", (request) => requests.push(request.url()));
  page.on("pageerror", (error) => problems.push(String(error)));
  page.on("console", (message) => {
    if (["error", "warn"].includes(message.type())) problems.push(message.text());
  });

  await step("the extension has its fixed ID", async () => {
    assert.equal(extension.id, ID);
  });

  await step("without a registration, the panel says how to connect", async () => {
    await page.goto(url);
    await has(page, "Connect TokenLess");
    await has(page, "tokenless browser install");
    await shot(page, "1-connect");
  });

  await step("after `tokenless browser install` it finds the stored packs", async () => {
    assert.match(tokenless("browser", "install", "--data-dir", data), /Connected/);
    const start = Date.now();
    await press(page, "Try again");
    // The first start of a new program can be slow. The panel itself waits for 20 seconds.
    await page.waitForSelector("#list .row", { timeout: 25_000 });
    console.log(`      first connection: ${Date.now() - start} ms`);
    await has(page, "Pack store – Überblick");
    await has(page, "work · revision 1");
    assert.equal((await page.$$(".row")).length, 7);
    await shot(page, "2-packs");
  });

  await step("searches all packs, by relevance and by the start of a word", async () => {
    await search(page, "ending the leases");
    await has(page, "Goal");
    const first = await page.$eval(".row", (row) => row.textContent);
    assert.match(first, /End the lease by 31\.03\.2027.*Task: contract/s);
    await shot(page, "3-search");
    await search(page, "landl");
    await has(page, "1 match");
    await search(page, "postgres");
    await has(page, "superseded");
    await search(page, "(.*\\ zzz[");
    await has(page, "Nothing matches.");
  });

  await step("shows a pack, with fixed and free entries", async () => {
    await press(page, "TokenLess");
    await page.locator(".row ::-p-text(Pack store)").click();
    await has(page, "Always included");
    await has(page, "contract.pdf, p. 4");
    await has(page, "never included");
    assert.equal((await page.$$("input[type=checkbox]:disabled")).length, 3);
    await shot(page, "4-pack");
  });

  await step("previews and copies exactly the text of the Python package", async () => {
    await press(page, "Preview");
    await has(page, "Exactly this text is inserted or copied.");
    assert.equal(await preview(page), expected.complete);
    await shot(page, "5-preview");
    await press(page, "Copy");
    await has(page, "Copied.");
    // Pasted into a field of the test, as a person would do it.
    await page.evaluate(() => {
      const field = document.createElement("textarea");
      field.id = "paste";
      document.body.append(field);
      field.focus();
    });
    await page.keyboard.press("v", { commands: ["paste"] });
    const pasted = await page.$eval("#paste", (field) => (field as HTMLTextAreaElement).value);
    await page.$eval("#paste", (field) => field.remove());
    assert.equal(pasted, expected.complete.replaceAll("\r\n", "\n")); // a field changes line ends
  });

  await step("leaves out what was deselected, as the Python package does", async () => {
    await press(page, "← Selection");
    await page.locator("[id='text-entry:e8']").click();
    await press(page, "Preview");
    await has(page, "Left out by the user: 1 note.");
    assert.equal(await preview(page), expected.without_note);
  });

  await step("keeps to the budget, and says what does not fit", async () => {
    await press(page, "← Selection");
    await page.locator("#budget").fill("360");
    await has(page, "will be left out");
    await shot(page, "6-budget");
    await press(page, "Preview");
    await has(page, "did not fit into the budget");
    assert.equal(await preview(page), expected.small);
    await press(page, "← Selection");
    await page.locator("#budget").fill("150");
    await has(page, "What is always included needs");
    assert.equal(
      await page.$eval("#foot .primary", (b) => (b as HTMLButtonElement).disabled),
      true,
    );
    await page.locator("#budget").fill("5");
    await has(page, "Enter a budget from 100");
    await page.locator("#budget").fill("3000");
    await has(page, "Needs about");
  });

  await step("warns about likely secrets, and only about chosen ones", async () => {
    await press(page, "TokenLess");
    await page.locator(".row ::-p-text(Secrets)").click();
    await press(page, "Preview");
    await has(page, "Check before you hand it over");
    // The place of each, for exactly what is in the text below, and never the secret itself.
    const [warned, text] = await page.evaluate(() =>
      [".warning ul", ".preview"].map((one) => document.querySelector(one)?.textContent ?? ""),
    );
    assert.equal(
      warned,
      "Entry e1 seems to contain a GitHub token." +
        "Entry e3 seems to contain a GitHub token in the path of the code." +
        "Quote v1 seems to contain an AWS key in the title of a section." +
        "Quote v1 seems to contain characters that are not visible in the title of a section.",
    );
    for (const part of ["a1".repeat(18), "b2".repeat(18), "C".repeat(16), "\u202e"]) {
      assert.ok(text?.includes(part));
      assert.ok(!warned?.includes(part));
    }
    await press(page, "Entry e1");
    for (const one of ["entry:e1", "entry:e3", "evidence:v1"]) {
      await page.locator(`[id='text-${one}']`).click();
    }
    await press(page, "Preview");
    await has(page, "Left out by the user: ");
    assert.equal(await page.$(".warning"), null);
  });

  await step("a pack that changed must be looked at again", async () => {
    await press(page, "TokenLess");
    await page.locator(".row ::-p-text(Task: bug)").click();
    await has(page, "Needs about");
    const listed = JSON.parse(tokenless("pack", "list", "--json", "--data-dir", data));
    const { id } = listed.find((one: { title: string }) => one.title === "Task: bug");
    tokenless("pack", "add", id, "--requirement", "Added in between", "--data-dir", data);
    await page.locator("#budget").fill("2900");
    await has(page, "The pack was changed in the meantime.");
    await has(page, "Added in between");
    tokenless("pack", "add", id, "--requirement", "And once more", "--data-dir", data);
    await press(page, "Preview");
    await has(page, "And once more");
    assert.equal(await page.$(".preview"), null); // the user looks at the entries first
    await press(page, "Preview");
    await page.waitForSelector(".preview");
    assert.match((await preview(page)) ?? "", /And once more/);
  });

  await step("opens a file without storing it, and names files that it cannot read", async () => {
    await openFiles(page, "opened", "damaged", "other", "bytes");
    await has(page, "damaged.json: The content does not match its digest.");
    await has(page, "other.json: The file is not a context pack.");
    await has(page, "bytes.json: The file could not be read, or is not UTF-8 text.");
    await has(page, "Opened file, not stored");
    assert.equal((await page.$$(".row")).length, 8);
    assert.doesNotMatch(tokenless("pack", "list", "--data-dir", data), /Zeichen/);
    await page.locator(".row ::-p-text(Räume)").click();
    await has(page, "From a <i>file</i>");
    assert.equal(await page.$("#view b, #view i:not(.meter i)"), null); // text never becomes markup
  });

  await step("shows the largest list that a pack may have, sent in parts", async () => {
    const start = Date.now();
    await openFiles(page, "large");
    await has(page, "Entry number 4999");
    const opened = Date.now() - start;
    const from = Date.now();
    const before = await page.$eval("#foot .size", (size) => size.textContent);
    await page.locator("[id='text-entry:e1']").click();
    await page.waitForFunction(
      (old) => document.querySelector("#foot .size")?.textContent !== old,
      {},
      before,
    );
    console.log(`      5000 entries: open ${opened} ms, choose ${Date.now() - from} ms`);
    assert.ok(opened < 5000);
  });

  const processes = () =>
    execFileSync("/bin/ps", ["-axo", "pid=,command="], { encoding: "utf8" })
      .split("\n")
      .filter((line) => line.includes(`browser.host chrome-extension://${ID}/`))
      .map((line) => Number(line.trim().split(" ")[0]))
      // Only the one of this browser: another test may run at the same time.
      .filter((pid) => environmentOf(pid).includes(data));
  const stop = () => {
    const running = processes();
    assert.equal(running.length, 1);
    process.kill(running[0] as number);
  };

  await step("a program that was stopped is started again by the next click", async () => {
    await press(page, "TokenLess");
    await has(page, "Opened file, not stored");
    stop();
    await page.locator(".row ::-p-text(Task: study)").click();
    await has(page, "Always included");
    assert.equal(processes().length, 1);
    await press(page, "← Packs");
    await page.waitForFunction(() => document.querySelectorAll(".row").length === 7); // no files
  });

  await step("a program that does not start is reported, and works after a repair", async () => {
    writeFileSync(join(data, "browser-host"), "#!/bin/sh\nexit 3\n");
    stop();
    await page.locator(".row ::-p-text(Task: study)").click();
    await has(page, "No connection to TokenLess");
    await has(page, "tokenless browser status");
    await shot(page, "7-stopped");
    assert.throws(() => tokenless("browser", "status"), /does not answer/);
    tokenless("browser", "install", "--data-dir", data);
    await press(page, "Try again");
    await page.waitForSelector("#list .row", { timeout: 25_000 });
  });

  await step("works with the keyboard, narrow and in dark colours", async () => {
    await page.keyboard.press("Tab");
    await page.keyboard.press("Enter");
    await has(page, "← Packs");
    await page.setViewport({ width: 280, height: 700, deviceScaleFactor: 2 });
    await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: "dark" }]);
    const wide = await page.evaluate(() => document.documentElement.scrollWidth);
    assert.ok(wide <= 280, `${wide} px`);
    await new Promise((done) => setTimeout(done, 400)); // colours change slowly
    await shot(page, "8-dark");
  });

  await step("stores the budget and nothing else in the browser", async () => {
    const stored = await page.evaluate(async () => ({
      local: await chrome.storage.local.get(),
      session: await chrome.storage.session.get(),
      web: localStorage.length + sessionStorage.length,
      databases: (await indexedDB.databases()).length,
    }));
    assert.deepEqual(stored, { local: { budget: 2900 }, session: {}, web: 0, databases: 0 });
  });

  await step("asked for its own files only, without errors", async () => {
    const own = `chrome-extension://${ID}/`;
    assert.deepEqual(
      requests.filter((request) => !request.startsWith(own)),
      [],
    );
    assert.deepEqual(problems, []);
    const granted = await page.evaluate(() => chrome.permissions.getAll());
    assert.deepEqual(granted.origins, []);
    assert.deepEqual(granted.permissions?.sort(), [
      "nativeMessaging",
      "scripting",
      "sidePanel",
      "storage",
    ]);
    const refused = await page.evaluate(() =>
      fetch("https://example.com/").then(
        () => false,
        () => true,
      ),
    );
    assert.ok(refused);
  });

  await step("a website cannot reach the extension or the program", async () => {
    const visitor = await (browser as Browser).newPage();
    await visitor.goto(`http://127.0.0.1:${(site.address() as AddressInfo).port}/`);
    const found = await visitor.evaluate(async (panel) => {
      const runtime = globalThis.chrome?.runtime as typeof chrome.runtime | undefined;
      const frame = document.createElement("iframe");
      const loaded = new Promise((done) => frame.addEventListener("load", done));
      frame.src = panel;
      document.body.append(frame);
      await loaded;
      return {
        native: typeof runtime?.connectNative,
        message: typeof runtime?.sendMessage,
        file: await fetch(panel).then(
          () => "read",
          () => "refused",
        ),
      };
    }, url);
    assert.deepEqual(found, { native: "undefined", message: "undefined", file: "refused" });
    assert.ok(!visitor.frames().some((frame) => frame.url() === url));
    await visitor.close();
  });

  await step("another extension cannot reach the extension or the program", async () => {
    const other = extensions.find((one) => one.name === "Stranger");
    assert.ok(other);
    const visitor = await (browser as Browser).newPage();
    await visitor.goto(`chrome-extension://${other.id}/page.html`);
    const [program, panel] = await visitor.evaluate(
      async (host, id) => {
        const hello = { v: 1, id: 1, method: "hello", params: {} };
        const outcome = (sent: Promise<unknown>) =>
          sent.then(
            () => "answered",
            (error: Error) => error.message,
          );
        return [
          await outcome(chrome.runtime.sendNativeMessage(host, hello)),
          await outcome(chrome.runtime.sendMessage(id, hello)),
        ];
      },
      HOST,
      ID,
    );
    assert.match(program ?? "", /forbidden/);
    assert.match(panel ?? "", /Receiving end does not exist/);
    await visitor.close();
  });

  await step("the icon opens the side panel, which is connected too", async () => {
    const tab = await (browser as Browser).newPage();
    await tab.goto("about:blank");
    await extension.triggerAction(tab);
    const types = await page.evaluate(async () => {
      for (let n = 0; ; n++) {
        const contexts = await chrome.runtime.getContexts({});
        const found = contexts.map((context) => String(context.contextType));
        if (found.includes("SIDE_PANEL") || n === 30) return found;
        await new Promise((done) => setTimeout(done, 100));
      }
    });
    assert.ok(types.includes("SIDE_PANEL"), types.join(", "));
    // One program for the page of this test, and one for the side panel.
    for (let n = 0; processes().length < 2 && n < 30; n++) {
      await new Promise((done) => setTimeout(done, 100));
    }
    assert.equal(processes().length, 2);
  });

  await step("after `tokenless browser uninstall` there is no connection", async () => {
    tokenless("browser", "uninstall");
    await page.goto(url);
    await has(page, "Connect TokenLess");
  });
  console.log(`${name}: ${await browser.version()}`);
} finally {
  await browser?.close();
  site.close();
  rmSync(work, { recursive: true, force: true, maxRetries: 5 });
}

function environmentOf(pid: number): string {
  return execFileSync("/bin/ps", ["-E", "-p", String(pid), "-o", "command="], { encoding: "utf8" });
}
