/** The real websites, for a person. Opens a browser with a temporary profile, the built extension and
 *  packs that were made up for the tests. Everything is deleted when the browser is closed.
 *
 *    npm run live                     you sign in, press, answer and look; the checklist is printed
 *    node test/live.ts chrome look    without a person: both websites as signed-out visitors see them
 *
 *  Nothing is ever sent by this program. If a website asks whether you are a robot, answer it
 *  yourself: this program does not try. */

import assert from "node:assert/strict";
import { cpSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { at, data, expected, ID, launch, name, press, shot, tokenless, work } from "./world.ts";

const alone = process.argv[3] === "look";
const letters = (text: string) => text.replace(/[\s\u200b]+/g, "");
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

try {
  tokenless("browser", "install", "--data-dir", data);
  const browser = await launch([extension], { headless: false });
  const chat = await browser.newPage();
  await chat.goto("https://chatgpt.com/", { waitUntil: "domcontentloaded" });
  if (!alone) {
    const claude = await browser.newPage();
    await claude.goto("https://claude.ai/new", { waitUntil: "domcontentloaded" });
    console.log(`For ChatGPT and for Claude, each in its own tab:
 1. Sign in, or stay signed out on ChatGPT. Open a new chat.
 2. Click the TokenLess icon. Open "Pack store", then "Preview": "Permission required".
 3. "Insert into Chat", choose the website, answer "Deny": nothing may be inserted.
 4. Again, answer "Allow": the text is in the message box and nothing was sent.
 5. Compare it with the preview. Write down what looks different.
 6. "Insert into Chat" again: it must ask before it changes anything.
 7. "Remove access": it must say "Permission required" again.
 8. Type words of your own in a new chat, insert, "Add below", then "Replace all" and undo.
Close the browser to finish. Everything in it is deleted.`);
    await new Promise<void>((done) => browser.once("disconnected", () => done()));
  } else {
    await new Promise((done) => setTimeout(done, 6000));
    const found = [...(await browser.extensions()).values()].find((one) => one.id === ID);
    await found?.triggerAction(chat);
    const target = await browser.waitForTarget((one) => one.url().endsWith("/panel.html"));
    const panel = await target.asPage();
    panel.setDefaultTimeout(10_000);
    const said = () => panel.$eval(".site", (one) => one.textContent);
    await panel.locator(".row ::-p-text(Pack store)").click();
    await press(panel, "Preview");
    await panel.waitForSelector(".site");
    await new Promise((done) => setTimeout(done, 6000));
    console.log("before:", await said());
    // For this check only: what is in the visible message box, and how many messages there are.
    const see = () =>
      chat.evaluate(() => {
        const boxes = [...document.querySelectorAll("form textarea, form [contenteditable=true]")];
        const box = boxes.find((one) => one.checkVisibility()) as HTMLElement | undefined;
        return {
          box: box && `${box.localName}#${box.id}`,
          text: box instanceof HTMLTextAreaElement ? box.value : (box?.textContent ?? ""),
          messages: document.querySelectorAll("[data-message-author-role]").length,
          address: location.pathname,
        };
      });
    await press(panel, "Insert into Chat");
    await new Promise((done) => setTimeout(done, 3000));
    console.log("after:", await said());
    const { text, ...rest } = await see();
    console.log(rest, `${text.length} characters in the box`);
    await shot(panel, "live-panel");
    await shot(chat, "live-chatgpt");
    assert.equal(letters(text), letters(expected.complete));
    assert.equal(rest.messages, 0);
    await press(panel, "Insert into Chat");
    await new Promise((done) => setTimeout(done, 1500));
    console.log("again:", await said());
    assert.equal((await see()).text, text);
    // Without an account, Claude shows no message box, only fields to sign in.
    await chat.goto("https://claude.ai/new", { waitUntil: "domcontentloaded" });
    await new Promise((done) => setTimeout(done, 8000));
    console.log(new URL(chat.url()).pathname, await said());
    assert.match((await said()) ?? "", /Composer unavailable/);
    console.log(`${name}: ${await browser.version()}, ${new Date().toISOString().slice(0, 10)}`);
    await browser.close();
  }
} finally {
  rmSync(work, { recursive: true, force: true, maxRetries: 5 });
}
