/** The real websites. Opens a browser with a temporary profile, the built extension and packs that were
 *  made up for the tests. Everything is deleted when the browser is closed.
 *
 *    npm run live                            for a person: you sign in, press, answer and look
 *    npm run live -- gemini perplexity       the same, for these websites only
 *    node test/live.ts chrome look gemini    without a person, as a signed-out visitor
 *
 *  Nothing is ever sent by this program. If a website asks whether you are a robot, answer it
 *  yourself: this program does not try. */

import assert from "node:assert/strict";
import { cpSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import type { Page } from "puppeteer-core";
import type { Site } from "../src/sites/site.ts";
import { SITES } from "../src/sites/tab.ts";
import {
  at,
  data,
  expected,
  ID,
  launch,
  name,
  openFiles,
  press,
  shot,
  tokenless,
  work,
} from "./world.ts";

const words = process.argv.slice(3);
const alone = words.includes("look");
const named = SITES.filter((site) => words.includes(site.id));
const sites = named.length > 0 ? named : SITES;
const letters = (text: string) => text.replace(/[\s\u200b]+/g, "");
/** Gemini makes a list of lines that begin with "- ". There, only letters and numbers are compared. */
const plain = (site: Site, text: string) =>
  site.id === "gemini" ? text.replace(/[^\p{L}\p{M}\p{N}]+/gu, "") : letters(text);
const pause = (time: number) => new Promise((done) => setTimeout(done, time));
const start = (site: Site) => `${site.origin}${{ claude: "/new", gemini: "/app" }[site.id] ?? "/"}`;
let extension = at("../dist");
if (alone) {
  // Nobody can answer the question for the permission, so this copy has it from the start.
  extension = join(work, "granted");
  cpSync(at("../dist"), extension, { recursive: true });
  const manifest = JSON.parse(readFileSync(join(extension, "manifest.json"), "utf8"));
  manifest.host_permissions = manifest.optional_host_permissions;
  delete manifest.optional_host_permissions;
  writeFileSync(join(extension, "manifest.json"), JSON.stringify(manifest));
}

/** For this check only: what is in the visible message box, and how many messages there are. The box
 *  is found without the adapter. */
const see = (chat: Page) =>
  chat.evaluate(() => {
    const boxes = [...document.querySelectorAll("textarea, [contenteditable=true]")];
    const box = boxes.find(
      (one) => one.checkVisibility() && one.getBoundingClientRect().height > 9,
    ) as HTMLElement | undefined;
    return {
      box: box && `${box.localName}#${box.id}`,
      text: box instanceof HTMLTextAreaElement ? box.value : (box?.textContent ?? ""),
      messages: document.querySelectorAll("[data-message-author-role], user-query").length,
      address: location.pathname,
    };
  });

async function look(site: Site, chat: Page, panel: Page): Promise<void> {
  const said = () => panel.$eval(".site", (one) => one.textContent ?? "");
  const until = async (wanted: RegExp) => {
    for (let turn = 0; turn < 40 && !wanted.test(await said()); turn++) await pause(250);
    assert.match(await said(), wanted);
  };
  await until(/Ready to insert|Composer unavailable/);
  if (site.id === "claude") {
    // Without an account, Claude shows no message box, only fields to sign in.
    assert.match(await said(), /Composer unavailable/);
    console.log("ok   no message box without an account");
    return;
  }
  const before = await see(chat);
  const unsent = async () => {
    const { messages, address } = await see(chat);
    assert.deepEqual([messages, address], [before.messages, before.address]);
  };
  const type = async (text: string) => {
    await chat.evaluate(() => {
      const boxes = [...document.querySelectorAll("textarea, [contenteditable=true]")];
      const box = boxes.find(
        (one) => one.checkVisibility() && one.getBoundingClientRect().height > 9,
      );
      (box as HTMLElement).focus();
    });
    await chat.keyboard.type(text);
  };
  const undo = async () => {
    // An editor has its own undo. A plain field needs the name of the command of the browser.
    const isField = (await see(chat)).box?.startsWith("textarea");
    await chat.keyboard.down("Meta");
    await chat.keyboard.press("z", { commands: isField ? ["undo"] : [] });
    await chat.keyboard.up("Meta");
    await pause(300);
  };
  const again = async () => {
    await chat.goto(start(site), { waitUntil: "domcontentloaded" });
    await pause(1000);
    await until(/Ready to insert/);
    // Some websites keep what was not sent, and bring it back, also while the page still loads.
    for (let tries = 0; tries < 5 && letters((await see(chat)).text); tries++) {
      await type("");
      await chat.keyboard.down("Meta");
      await chat.keyboard.press("a", { commands: ["selectAll"] });
      await chat.keyboard.up("Meta");
      await chat.keyboard.press("Backspace");
      await pause(1000);
      console.log("     (the website had kept the text; removed)");
    }
    assert.equal(letters((await see(chat)).text), "");
  };

  await press(panel, "Insert into Chat");
  await until(/Inserted|failed|has text/);
  const { text } = await see(chat);
  console.log(`     ${await said()} ${text.length} characters`);
  await shot(panel, `live-${site.id}-panel`);
  await shot(chat, `live-${site.id}`);
  assert.equal(plain(site, text), plain(site, expected.complete));
  await unsent();
  console.log("ok   every word is in the box, nothing sent");

  await press(panel, "Insert into Chat");
  await until(/already there|has text/);
  assert.equal((await see(chat)).text, text);
  await press(panel, "Cancel");
  console.log("ok   a second time asks first");

  await again();
  await type("My own words");
  await press(panel, "Insert into Chat");
  await until(/has text/);
  assert.equal((await see(chat)).text, "My own words");
  await press(panel, "Add below");
  await until(/Inserted/);
  assert.equal(
    plain(site, (await see(chat)).text),
    plain(site, `My own words${expected.complete}`),
  );
  await unsent();
  console.log("ok   add below keeps the words");

  await again();
  await type("My own words");
  await press(panel, "Insert into Chat");
  await until(/has text/);
  await pause(1200); // editors undo quick changes together
  await press(panel, "Replace all");
  await until(/Inserted/);
  assert.equal(plain(site, (await see(chat)).text), plain(site, expected.complete));
  await undo();
  console.log(`ok   replace all; after undo: "${(await see(chat)).text.slice(0, 40)}"`);
  await unsent();

  for (const [pack, budget] of [
    ["signs", "4000"],
    ["large", "4000"],
    ["large", "8000"],
    ["large", "50000"],
  ] as const) {
    await openFiles(panel, pack);
    await panel.waitForSelector("#budget");
    await panel.locator("#budget").fill(budget);
    await press(panel, "Preview");
    await again();
    const wanted = await panel.$eval(".preview", (one) => one.textContent ?? "");
    const begin = Date.now();
    await press(panel, "Insert into Chat");
    await until(/inserted\.|Inserted, with|failed|too long/i);
    const now = (await see(chat)).text;
    let same = `NOT the same (${now.length})`;
    if (letters(now) === letters(wanted)) same = "the same";
    else if (plain(site, now) === plain(site, wanted)) same = "the same letters and numbers";
    const time = Date.now() - begin;
    console.log(
      `     ${pack} ${budget}: ${wanted.length} characters, ${time} ms, ${same}. ${await said()}`,
    );
    await shot(chat, `live-${site.id}-${pack}`);
    await unsent();
  }
}

try {
  tokenless("browser", "install", "--data-dir", data);
  const browser = await launch([extension], { headless: false });
  if (!alone) {
    for (const site of sites) {
      const tab = await browser.newPage();
      await tab.goto(start(site), { waitUntil: "domcontentloaded" });
    }
    console.log(`For ${sites.map((site) => site.name).join(", ")}, each in its own tab:
 1. Sign in, or stay signed out where the website allows it. Open a new chat.
 2. Click the TokenLess icon. Open "Pack store", then "Preview": "Permission required".
 3. "Insert into Chat", choose the website, answer "Deny": nothing may be inserted.
 4. Again, answer "Allow": the text is in the message box and nothing was sent.
 5. Compare it with the preview. Write down what looks different.
 6. "Insert into Chat" again: it must ask before it changes anything.
 7. "Remove access": it must say "Permission required" again. The other websites keep theirs.
 8. Type words of your own in a new chat, insert, "Add below", then "Replace all" and undo.
 9. The same in a chat that has messages already, also while an old message is being edited.
Close the browser to finish. Everything in it is deleted.`);
    await new Promise<void>((done) => browser.once("disconnected", () => done()));
  } else {
    for (const site of sites) {
      console.log(`${site.name}:`);
      const chat = await browser.newPage();
      await chat.goto(start(site), { waitUntil: "domcontentloaded" });
      await pause(4000);
      const found = [...(await browser.extensions()).values()].find((one) => one.id === ID);
      const opening = browser.waitForTarget((one) => one.url().endsWith("/panel.html"));
      await found?.triggerAction(chat);
      const panel = await (await opening).asPage();
      panel.setDefaultTimeout(10_000);
      await panel.locator(".row ::-p-text(Pack store)").click();
      await press(panel, "Preview");
      await panel.waitForSelector(".site");
      try {
        await look(site, chat, panel);
      } catch (error) {
        await shot(chat, `live-${site.id}-failed`);
        console.log(await panel.$eval(".site", (one) => one.textContent).catch(() => ""));
        throw error;
      }
      await panel.close();
      await chat.close();
    }
    console.log(`${name}: ${await browser.version()}, ${new Date().toISOString().slice(0, 10)}`);
    await browser.close();
  }
} finally {
  rmSync(work, { recursive: true, force: true, maxRetries: 5 });
}
