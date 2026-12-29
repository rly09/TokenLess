/** "Insert into Chat", in the real side panel of a real browser, with the installed Pannier.
 *
 *    node test/insert.ts chrome chatgpt        also: brave; claude, gemini, perplexity
 *
 *    node test/insert.ts chrome chatgpt dialogs        only the steps with other fields over a chat
 *    node test/insert.ts chrome chatgpt fields         the same for its plain text field
 *
 *  The websites are test pages (pages/editors.ts) that the browser gets under the real addresses.
 *  Nothing is loaded from the internet, so this says nothing about the real websites.
 *
 *  A program cannot answer the question for a permission. So the tests use the real extension until
 *  that question, and then a copy of it whose permission is given and taken away on the page of the
 *  browser for extensions. Only the answer "no" is played. */

import assert from "node:assert/strict";
import { cpSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { build } from "esbuild";
import type { Browser, Page } from "puppeteer-core";
import { SITES } from "../src/sites/tab.ts";
import {
  at,
  data,
  expected,
  has,
  ID,
  launch,
  name,
  openFiles,
  press,
  step as run,
  shot,
  tokenless,
  work,
} from "./world.ts";

const site = SITES.find((one) => one.id === process.argv[3]);
const other = SITES.find((one) => one !== site);
if (!site || !other) {
  throw new Error("Name a website: chatgpt, claude, gemini or perplexity");
}

const script = (
  await build({
    entryPoints: [at("pages/editors.ts")],
    bundle: true,
    write: false,
    format: "iife",
    charset: "utf8",
  })
).outputFiles[0]?.text;
const letters = (text: string) => text.replace(/[\s\u200b]+/g, "");
const lines = expected.complete.replaceAll("\r\n", "\n"); // a field changes line ends
const pause = (time: number) => new Promise((done) => setTimeout(done, time));
type Global = {
  sent: string[];
  box: { element: HTMLElement; read(): string } | null;
  redraw(): void;
  open(how: string, what: string): void;
  others(): string[];
};
/** Some steps are runs of their own: a browser without a window closes the panel after less than half
 *  a minute. */
const part = process.argv[4] ?? "";
const parts = ["tabs: ", "dialogs: ", "fields: "];
const step = async (title: string, steps: () => Promise<void>) => {
  const of = parts.find((one) => title.startsWith(one)) ?? ": ";
  if (of === `${part}: `) await run(title, steps);
};

let browser: Browser | undefined;
let chat!: Page;
let panel!: Page;

async function begin(extension: string): Promise<void> {
  browser = await launch([extension]);
  chat = await browser.newPage();
  await chat.setRequestInterception(true);
  chat.on("request", (request) => {
    const isPage = request.resourceType() === "document";
    void request.respond({
      status: isPage ? 200 : 404,
      contentType: "text/html; charset=utf-8",
      body: isPage
        ? `<!doctype html><title>Test</title><body><script id="code">${script?.replaceAll("</script", "<\\/script")}</script>`
        : "",
    });
  });
  await chat.goto(`${other?.origin}/`);
  await pause(500); // the worker sets what the icon does
  const found = [...(await browser.extensions()).values()].find((one) => one.id === ID);
  assert.ok(found);
  await found.triggerAction(chat);
  const target = await browser.waitForTarget((one) => one.url().endsWith("/panel.html"));
  panel = await target.asPage();
  panel.setDefaultTimeout(7000);
}
async function preview(row: string): Promise<void> {
  await press(panel, "Pannier");
  await panel.locator(`.row ::-p-text(${row})`).click();
  await press(panel, "Preview");
  await panel.waitForSelector(".preview");
}
const visit = (path: string, where = site) => chat.goto(`${where?.origin}${path}`);
const insert = () => press(panel, "Insert into Chat");
const state = (text: string) =>
  panel
    .waitForFunction(
      (wanted) => document.querySelector(".site")?.textContent?.includes(wanted),
      {},
      text,
    )
    .catch(async (cause) => {
      const said = await panel.$eval(".site", (one) => one.textContent).catch(() => "nothing");
      throw new Error(`Waited for "${text}", but the panel says "${said}"`, { cause });
    });
const content = () => chat.evaluate(() => (globalThis as unknown as Global).box?.read() ?? "");
const isDisabled = () =>
  panel.$eval("#foot .primary", (one) => (one as HTMLButtonElement).disabled);
async function type(text: string): Promise<void> {
  await chat.evaluate(async (some) => {
    (globalThis as unknown as Global).box?.element.focus();
    await new Promise((done) => setTimeout(done, 100)); // an editor notices the cursor with a delay
    document.execCommand("insertText", false, some);
  }, text);
  assert.equal(await content(), text);
}
/** After every step on a page: nothing was pressed or sent. */
async function nothingSent(): Promise<void> {
  assert.deepEqual(await chat.evaluate(() => (globalThis as unknown as Global).sent), []);
}
/** The websites that there is a permission for. */
async function allowed(): Promise<string[]> {
  const given = await panel.evaluate(
    (origins) => Promise.all(origins.map((one) => chrome.permissions.contains({ origins: [one] }))),
    SITES.map((one) => `${one.origin}/*`),
  );
  return SITES.filter((_, number) => given[number]).map((one) => one.id);
}

try {
  tokenless("browser", "install", "--data-dir", data);
  // --- The extension as it is built ---
  await begin(at("../dist"));

  await step(
    "before any permission: nothing is known about the tab, nothing is touched",
    async () => {
      await visit("/");
      await preview("Pack store");
      await state("Permission required");
      await shot(panel, "insert-1-permission");
      assert.deepEqual(await allowed(), []);
      assert.equal(
        await panel.evaluate(async () => {
          const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
          return tab?.url ?? "hidden";
        }),
        "hidden",
      );
    },
  );

  await step("a click asks which site, then the browser asks for that one", async () => {
    await insert();
    await state("Which chat does this tab show?");
    await shot(panel, "insert-2-which");
    // The question of the browser itself stays open here: only a person can answer it.
    await press(panel, site.name);
    await state(`Answer the question of the browser about ${site.name}`);
    await pause(500);
    assert.deepEqual(await allowed(), []);
    assert.equal(await content(), "");
    await nothingSent();
  });

  await step("a no (played) inserts nothing, and can be tried again", async () => {
    await panel.reload();
    await panel.evaluate(() => {
      chrome.permissions.request = (() => Promise.resolve(false)) as never;
    });
    await preview("Pack store");
    await state("Permission required");
    await insert();
    await press(panel, site.name);
    await state("Permission not given. Nothing was inserted.");
    await shot(panel, "insert-3-denied");
    assert.equal(await isDisabled(), false);
    assert.equal(await content(), "");
    await nothingSent();
  });
  await browser?.close();

  // --- A copy whose permission can be given and taken by the page for extensions ---
  const copy = join(work, "granted");
  cpSync(at("../dist"), copy, { recursive: true });
  const manifest = JSON.parse(readFileSync(join(copy, "manifest.json"), "utf8"));
  manifest.host_permissions = manifest.optional_host_permissions;
  delete manifest.optional_host_permissions;
  writeFileSync(join(copy, "manifest.json"), JSON.stringify(manifest));
  rmSync(join(work, "home/Library/Application Support/Google/Chrome/Default"), {
    recursive: true,
    force: true,
  });
  await begin(copy);
  const settings = await (browser as unknown as Browser).newPage();
  await settings.goto("chrome://extensions/");
  const permit = (what: "withhold" | "add" | "remove", origin = "") =>
    settings.evaluate(
      async (action, id, host) => {
        // biome-ignore lint/suspicious/noExplicitAny: only the pages of the browser have this
        const api = (chrome as any).developerPrivate;
        if (action === "add") await api.addHostPermission(id, host);
        else if (action === "remove") await api.removeHostPermission(id, host);
        else {
          await api.updateExtensionConfiguration({
            extensionId: id,
            hostAccess: "ON_SPECIFIC_SITES",
          });
        }
      },
      what,
      ID,
      `${origin}/*`,
    );
  await permit("withhold");
  await chat.bringToFront();

  await step("the permission of one site says nothing about the others", async () => {
    await visit("/", other);
    await preview("Pack store");
    await state("Permission required");
    await permit("add", site.origin);
    assert.deepEqual(await allowed(), [site.id]);
    const names = SITES.filter((one) => one !== site).map((one) => one.name);
    await state(`If this tab shows ${names[0]}, ${names[1]} or ${names[2]}, click Insert`);
    await visit("/");
    await state("Ready to insert");
    await has(panel, `Pannier may use ${site.name}.`);
    await shot(panel, "insert-4-ready");
  });

  await step("inserts exactly the text of the preview, and sends nothing", async () => {
    const shown = await panel.$eval(".preview", (one) => one.textContent);
    assert.equal(shown, expected.complete);
    await insert();
    await state(`Review it in ${site.name} and send it yourself.`);
    assert.equal(letters(await content()), letters(expected.complete));
    await shot(panel, "insert-5-inserted");
    await nothingSent();
  });

  await step(
    "a second time: says that it is there, and changes nothing without a choice",
    async () => {
      const before = await content();
      await insert();
      await state("This context is already there");
      await press(panel, "Cancel");
      await state("Ready to insert");
      assert.equal(await content(), before);
      await insert();
      await press(panel, "Add again");
      await state("Inserted");
      assert.equal(letters(await content()), letters(expected.complete).repeat(2));
      await nothingSent();
    },
  );

  await step(
    "text of the user: asks, adds below it, or replaces it, and can be undone",
    async () => {
      await visit("/");
      await state("Ready to insert");
      await type("My own words");
      await insert();
      await state("The message box has text");
      await shot(panel, "insert-6-question");
      assert.equal(await content(), "My own words");
      await press(panel, "Add below");
      await state("Inserted");
      const both = await content();
      assert.ok(both.startsWith("My own words\n"));
      assert.equal(letters(both), letters(`My own words${expected.complete}`));
      await visit("/");
      await state("Ready to insert");
      await type("My own words");
      await insert();
      await pause(700); // editors undo changes within half a second together
      await press(panel, "Replace all");
      await state("Inserted");
      assert.equal(letters(await content()), letters(expected.complete));
      await nothingSent();
      // The person changes their mind, with the keyboard.
      await chat.keyboard.down("Meta");
      await chat.keyboard.press("z");
      await chat.keyboard.up("Meta");
      assert.equal(await content(), "My own words");
    },
  );

  await step("text that the user has selected is kept by Add below", async () => {
    await visit("/");
    await state("Ready to insert");
    await type("My own words");
    await chat.evaluate(() => {
      const box = (globalThis as unknown as Global).box?.element as HTMLElement;
      getSelection()?.selectAllChildren(box);
    });
    await pause(200);
    await insert();
    await press(panel, "Add below");
    await state("Inserted");
    assert.equal(letters(await content()), letters(`My own words${expected.complete}`));
    await nothingSent();
  });

  await step("words that the user types during the insertion are kept, and it asks", async () => {
    await visit("/");
    await state("Ready to insert");
    await chat.evaluate(() => {
      // The insertion sets the cursor. A window behind others gets no "focus", but always this.
      (globalThis as unknown as Global).box?.element.blur();
      getSelection()?.removeAllRanges();
      setTimeout(() => {
        const typing = () => document.execCommand("insertText", false, "Wait");
        document.addEventListener("selectionchange", () => setTimeout(typing, 10), { once: true });
      }, 100);
    });
    await pause(200);
    await insert();
    await state("The message box has text");
    assert.equal(await content(), "Wait");
    await nothingSent();
  });

  await step("other languages, emoji, Markdown, tables and code", async () => {
    await visit("/");
    await openFiles(panel, "signs");
    await has(panel, "Always included");
    await press(panel, "Preview");
    await state("Ready to insert");
    await insert();
    if (site.id === "claude") {
      // The editor turns `x` into code, so the marks are gone. The panel must say so.
      await state("Inserted, with differences");
      const words = (text: string) => text.replace(/[^\p{L}\p{M}\p{N}]+/gu, "");
      assert.equal(words(await content()), words(expected.signs));
    } else {
      await state("Review it in");
      assert.equal(letters(await content()), letters(expected.signs));
    }
    await nothingSent();
  });

  await step("a pack without any chosen entry cannot be inserted", async () => {
    await openFiles(panel, "notes");
    await panel.locator("[id='text-entry:e1']").click();
    await has(panel, "Nothing is selected.");
    assert.equal(await isDisabled(), true);
  });

  await step("old messages, searches and edits are left alone", async () => {
    await visit("/conversation");
    await preview("Pack store");
    await state("Ready to insert");
    const old = () => chat.$eval("main", (one) => one.innerHTML);
    const before = await old();
    await insert();
    await state("Inserted");
    assert.equal(await old(), before);
    assert.equal(letters(await content()), letters(expected.complete));
    await nothingSent();
  });

  await step("a message box that appears late, or is drawn again", async () => {
    await visit("/late");
    await state("Composer unavailable");
    assert.equal(await isDisabled(), true);
    await shot(panel, "insert-7-unavailable");
    await state("Ready to insert");
    // The website throws the box away and draws another one.
    await chat.evaluate(() => (globalThis as unknown as Global).redraw());
    await insert();
    await state("Inserted");
    assert.equal(letters(await content()), letters(expected.complete));
    await nothingSent();
  });

  await step("text fields for anything else, also the only one on a page: refused", async () => {
    const pages = ["/settings", "/search", "/feedback", "/unrelated"];
    for (const path of [...pages, "/instructions", "/plain", "/renamed"]) {
      await visit("/");
      await state("Ready to insert"); // so that the answer below is about the new page
      await visit(path);
      await state("Composer unavailable");
      assert.equal(await isDisabled(), true, path);
      assert.equal(await content(), "", path);
      await nothingSent();
    }
  });

  if (site.id === "chatgpt" || site.id === "claude") {
    await step("a message box that is known by its whole label only", async () => {
      await visit("/label");
      await state("Ready to insert");
      await insert();
      await state("Inserted");
      assert.equal(letters(await content()), letters(expected.complete));
      await nothingSent();
    });
  }

  if (site.id === "chatgpt") {
    await step("the signed-in message box without a known name or label", async () => {
      await visit("/marked");
      await state("Ready to insert");
      const old = () => chat.$eval("main", (one) => one.innerHTML);
      const before = await old();
      await insert();
      await state("Inserted");
      assert.equal(await old(), before);
      assert.equal(letters(await content()), letters(expected.complete));
      await nothingSent();
      await visit("/marked-elsewhere");
      await state("Composer unavailable");
      assert.equal(await isDisabled(), true);
    });
  }

  await step("a message box that goes away after the click: nothing else is used", async () => {
    // The page for settings opens before the click, or while the text is about to be inserted.
    for (const during of [false, true]) {
      await visit("/");
      await state("Ready to insert");
      await chat.evaluate((later) => {
        const change = () => {
          document.body.innerHTML = `<form><textarea id="settings"></textarea></form>`;
          document.querySelector("textarea")?.focus();
        };
        if (!later) return change();
        (globalThis as unknown as Global).box?.element.blur();
        getSelection()?.removeAllRanges();
        document.addEventListener("selectionchange", change, { once: true });
      }, during);
      await insert();
      await state("Composer unavailable");
      const settings = () => document.querySelector("textarea")?.value;
      assert.equal(await chat.evaluate(settings), "");
      await nothingSent();
    }
  });

  if (site.id === "gemini") {
    await step(
      "a website that makes lists out of lines: says so, and keeps every word",
      async () => {
        await visit("/lists");
        await state("Ready to insert");
        await insert();
        await state("Inserted, with differences");
        const words = (text: string) => text.replace(/[^\p{L}\p{M}\p{N}]+/gu, "");
        assert.equal(words(await content()), words(expected.complete));
        await insert();
        await state("The message box has text");
        await press(panel, "Cancel");
        await nothingSent();
      },
    );
  } else if (site.id !== "claude") {
    await step("a plain text field, as some visitors have", async () => {
      await visit("/signed-out");
      await state("Ready to insert");
      await insert();
      await state("Inserted");
      assert.equal(await content(), lines); // here also every space and line
      await nothingSent();
    });
  }

  await step("no box, two message boxes or a locked one: no guess", async () => {
    for (const path of ["/none", "/two", "/locked"]) {
      await visit(path);
      await state("Composer unavailable");
      assert.equal(await isDisabled(), true);
      assert.equal(await content(), "");
    }
    await visit("/");
    await state("Ready to insert");
    await chat.evaluate(() => document.body.replaceChildren()); // gone before the click
    await insert();
    await state("Composer unavailable");
    await nothingSent();
  });

  await step("a box that is too small, or a website that takes the text away", async () => {
    if (site.id === "chatgpt" || site.id === "perplexity") {
      await visit("/limit");
      await state("Ready to insert");
      await insert();
      await state(`The text is longer than ${site.name} allows. Nothing was inserted.`);
      assert.equal(await content(), "");
    }
    await visit("/attach");
    await state("Ready to insert");
    await insert();
    await state("The text is not in the message box. It may be attached as a file.");
    await shot(panel, "insert-8-failed");
    assert.equal(await content(), "");
    await nothingSent();
  });

  await step("a website that cuts the end off: never called inserted", async () => {
    for (const mode of ["", "Add below", "Replace all"]) {
      await visit("/cut");
      await state("Ready to insert");
      if (mode) await type("My own words");
      await insert();
      if (mode) await press(panel, mode);
      await state(`Only a part was inserted. ${site.name} cut the end off.`);
      assert.equal((await content()).startsWith("My own words"), mode === "Add below");
    }
    await shot(panel, "insert-10-cut");
    await nothingSent();
  });

  await step("a large pack", async () => {
    await visit("/");
    await openFiles(panel, "large");
    await has(panel, "Entry number 4999");
    await panel.locator("#budget").fill("1000000");
    await has(panel, "Needs about");
    await press(panel, "Preview");
    await state("Ready to insert");
    const size = await panel.$eval(".preview", (one) => one.textContent?.length ?? 0);
    const start = Date.now();
    await insert();
    await panel.waitForFunction(
      () => document.querySelector(".site")?.textContent?.includes("send it yourself"),
      { timeout: 30_000 },
    );
    console.log(`      ${size} characters: ${Date.now() - start} ms`);
    const text = await panel.$eval(".preview", (one) => one.textContent ?? "");
    assert.equal(letters(await content()), letters(text));
    await nothingSent();
  });

  if (part === "tabs") await permit("add", site.origin);
  await step(
    "tabs: the panel follows the tab, and does not look when the preview is closed",
    async () => {
      await preview("Pack store");
      await visit("/", other);
      await state(`If this tab shows ${other.name}`);
      assert.equal(await panel.$eval(".access", (one) => one.textContent), "");
      await permit("add", other.origin);
      await state(`The message box of ${other.name} was found.`);
      // The browser hides this address, so it could still be a website without a permission.
      const rest = SITES.filter((one) => one !== site && one !== other);
      await chat.goto("https://example.com/");
      await state(`If this tab shows ${rest[0]?.name} or ${rest[1]?.name}, click Insert`);
      for (const one of rest) await permit("add", one.origin);
      await state("Website not supported. Open ChatGPT, Claude, Gemini or Perplexity");
      assert.equal(await isDisabled(), true);
      await shot(panel, "insert-9-unsupported");
      await press(panel, "Pannier");
      await panel.evaluate(() => {
        const count = { looks: 0 };
        Object.assign(globalThis, { count });
        const original = chrome.scripting.executeScript;
        chrome.scripting.executeScript = ((...given: unknown[]) => {
          count.looks++;
          return (original as (...some: unknown[]) => unknown)(...given);
        }) as never;
      });
      await visit("/");
      await pause(800);
      const looks = await panel.evaluate(
        () => (globalThis as unknown as { count: { looks: number } }).count.looks,
      );
      assert.equal(looks, 0);
    },
  );

  await step("tabs: access that is taken away in the browser is gone at once", async () => {
    await preview("Pack store");
    await state("Ready to insert");
    // This copy has the permission from its manifest, and the browser does not let it go by itself.
    await press(panel, "Remove access");
    await has(panel, `The browser kept the access to ${site.name}.`);
    // As when it was given by the user: the link asks for this one website, and nothing else.
    const asked = await panel.evaluate(() => {
      const given: unknown[] = [];
      chrome.permissions.remove = ((what: unknown) => {
        given.push(what);
        return Promise.resolve(true);
      }) as never;
      return Object.assign(globalThis, { given }).given.length;
    });
    assert.equal(asked, 0);
    await preview("Pack store");
    await state("Ready to insert");
    await press(panel, "Remove access");
    assert.deepEqual(
      await panel.evaluate(() => (globalThis as unknown as { given: unknown[] }).given),
      [{ origins: [`${site.origin}/*`] }],
    );
    await permit("remove", site.origin);
    await state("Permission required");
    // The other three keep theirs.
    assert.deepEqual(
      await allowed(),
      SITES.filter((one) => one !== site).map((one) => one.id),
    );
    assert.equal(await content(), "");
  });

  // --- Other fields while the chat stays open ---
  if (part) await permit("add", site.origin);
  const boxes = site.id === "chatgpt" || site.id === "perplexity" ? ["/", "/signed-out"] : ["/"];
  const others = () => chat.evaluate(() => (globalThis as unknown as Global).others());
  const open = (how: string, what: string) =>
    chat.evaluate(
      (...given) => (globalThis as unknown as Global).open(...given),
      ...([how, what] as const),
    );
  const REFUSED = "Composer unavailable";
  /** Presses and compares every other field of the page, byte for byte. */
  async function only(button: string, wanted: string, inside: string): Promise<void> {
    const before = await others();
    await press(panel, button);
    await state(wanted);
    if (wanted === REFUSED) await pause(200); // nothing comes later either
    assert.deepEqual(await others(), before);
    assert.equal(letters(await content()), letters(inside));
    await nothingSent();
  }
  /** Whether a dialog keeps the cursor. In a window that is not the active one, as after a click in the
   *  panel, a website is not told about the cursor. Then the text goes into the message box. */
  const keeps = async (how: string) =>
    how === "modal" || (how === "trap" && (await chat.evaluate(() => document.hasFocus())));
  const fresh = async (path: string) => {
    await visit(path);
    await state("Ready to insert");
  };

  for (const path of boxes) {
    const kind = path === "/" ? "dialogs" : "fields";
    if (kind !== part) continue;
    await preview("Pack store");
    await step(`${kind}: opened after the preview`, async () => {
      for (const [how, what] of [
        ["modal", "settings"],
        ["modal", "several"],
        ["trap", "settings"],
        ["trap", "several"],
        ["trap", "feedback"],
        ["trap", "instructions"],
      ] as const) {
        await fresh(path);
        await open(how, what);
        if (await keeps(how)) await only("Insert into Chat", REFUSED, "");
        else await only("Insert into Chat", "Review it in", expected.complete);
      }
      await shot(panel, "insert-11-dialog");
    });

    await step(`${kind}: one that lets the cursor go, or a search`, async () => {
      for (const [how, what] of [
        ["plain", "settings"],
        ["plain", "several"],
        ["plain", "feedback"],
        ["search", "search"],
      ] as const) {
        await fresh(path);
        await open(how, what);
        await only("Insert into Chat", "Review it in", expected.complete);
      }
    });

    await step(`${kind}: Add below, Replace all and Cancel`, async () => {
      for (const button of ["Add below", "Replace all"]) {
        for (const how of ["trap", "modal", "plain"]) {
          await fresh(path);
          await type("My own words");
          // Selected words are the first to be lost if an editor pastes without the cursor.
          await chat.evaluate(() => document.execCommand("selectAll"));
          await pause(600); // editors undo changes within half a second together
          await insert();
          await state("The message box has text");
          await open(how, "several");
          if (await keeps(how)) {
            await only(button, REFUSED, "My own words");
            continue;
          }
          const kept = button === "Add below" ? "My own words" : "";
          await only(button, "Review it in", kept + expected.complete);
          await chat.keyboard.down("Meta");
          await chat.keyboard.press("z", { commands: path === "/" ? [] : ["undo"] });
          await chat.keyboard.up("Meta");
          assert.equal(await content(), "My own words");
        }
      }
      await fresh(path);
      await type("My own words");
      await insert();
      await state("The message box has text");
      await open("trap", "settings");
      await only("Cancel", "Ready to insert", "My own words");
    });

    await step(`${kind}: a change while the text is being inserted`, async () => {
      // The insertion moves the cursor first. That is when the website does something.
      const during = (change: "open" | "redraw" | "second") =>
        chat.evaluate((what) => {
          const world = globalThis as unknown as Global;
          world.box?.element.blur();
          getSelection()?.removeAllRanges();
          const act = () => {
            if (what === "open") world.open("trap", "several");
            else if (what === "redraw") world.redraw();
            else {
              const box = world.box?.element as HTMLElement;
              const outer = box.closest("input-area-v2, .px-3") ?? box;
              outer.after(outer.cloneNode(true));
            }
          };
          document.addEventListener("selectionchange", act, { once: true });
        }, change);
      for (const change of ["open", "redraw", "second"] as const) {
        await fresh(path);
        await during(change);
        await pause(150);
        await insert();
        await state(REFUSED);
        await pause(200);
        assert.equal(await content(), "", change);
        const all = await others();
        const mark = expected.complete.slice(0, 40);
        assert.ok(!all.some((one) => one.includes(mark)), change);
        if (change === "open") assert.ok(all.includes("MINE"));
        await nothingSent();
      }
    });
  }

  await step("dialogs: there before the preview, over a chat with messages", async () => {
    await visit("/conversation");
    await open("trap", "settings");
    await preview("Pack store");
    await state("Ready to insert"); // the message box behind the dialog
    if (await keeps("trap")) await only("Insert into Chat", REFUSED, "");
    else await only("Insert into Chat", "Review it in", expected.complete);
    await visit("/conversation");
    await open("plain", "settings");
    await preview("Pack store");
    await state("Ready to insert");
    await only("Insert into Chat", "Review it in", expected.complete);
  });

  await step("dialogs: no message box behind it, or two", async () => {
    for (const path of ["/none", "/two"]) {
      await visit(path);
      await open("plain", "several");
      const before = await others();
      await state(REFUSED);
      assert.equal(await isDisabled(), true);
      assert.deepEqual(await others(), before);
    }
  });

  if (site.id === "chatgpt" || site.id === "perplexity") {
    await step("fields: other languages, Markdown and code", async () => {
      await openFiles(panel, "signs");
      await has(panel, "Always included");
      await press(panel, "Preview");
      await fresh("/signed-out");
      await open("plain", "several");
      await only("Insert into Chat", "Review it in", expected.signs);
      assert.equal(await content(), expected.signs.replaceAll("\r\n", "\n"));
    });
  }
  console.log(`${name}, ${site.id}: ${await (browser as unknown as Browser).version()}`);
} finally {
  await browser?.close();
  rmSync(work, { recursive: true, force: true, maxRetries: 5 });
}
