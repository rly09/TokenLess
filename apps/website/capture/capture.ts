/** Takes the pictures of the website from the real extension and the real desktop application.
 *
 *    npm run capture
 *
 *  Needs macOS, Google Chrome, the development environment (.venv) and a built extension
 *  (`npm ci && npm run build` in apps/extension). It also writes src/data/demo.json.
 *  Everything happens in a temporary home folder that is deleted. Nothing of the user is read, and
 *  nothing is loaded from the internet: the AI website is the test page of the extension. */

import { execFileSync, spawn } from "node:child_process";
import {
  cpSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  realpathSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import puppeteer, { type Browser, type Page } from "puppeteer-core";

const at = (path: string) => fileURLToPath(new URL(path, import.meta.url));
const root = at("../../..");
const bin = join(root, ".venv/bin");
const shots = at("../src/shots");
const work = realpathSync(mkdtempSync(join(tmpdir(), "tokenless-website-")));
const data = join(work, "data");
const env = {
  ...process.env,
  HOME: work,
  CFFIXED_USER_HOME: work,
  TOKENLESS_HOME: data,
  PYTHONDONTWRITEBYTECODE: "1",
};
const ID = "bjmacecanalghpoahndbnnoginamined";
const PACK = "Offline sync for Fieldbook";
const THEMES = ["light", "dark"] as const;
const pause = (time: number) => new Promise((done) => setTimeout(done, time));

async function shoot(page: Page, name: string): Promise<void> {
  for (const theme of THEMES) {
    await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: theme }]);
    await pause(250);
    await page.screenshot({ type: "webp" }); // the first picture after a change can miss a part
    await pause(150);
    const path = join(shots, `${name}-${theme}.webp`) as `${string}.webp`;
    await page.screenshot({ path, type: "webp", quality: 88 });
  }
  await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: "light" }]);
  console.log(`ok    ${name}`);
}
const press = (page: Page, label: string) =>
  page.locator(`::-p-aria([name="${label}"][role="button"])`).click();
const has = (page: Page, text: string) =>
  page.waitForFunction((wanted) => document.body.textContent.includes(wanted), {}, text);

const launch = (extensions: string[]) =>
  puppeteer.launch({
    executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    enableExtensions: extensions,
    userDataDir: join(work, "Library/Application Support/Google/Chrome"),
    env,
  });

/** The extension with the permission for claude.ai already given, because a program cannot answer
 *  the question of the browser. Nothing else differs from the extension that people load. */
function permitted(): string {
  const copy = join(work, "extension");
  cpSync(join(root, "apps/extension/dist"), copy, { recursive: true });
  const file = join(copy, "manifest.json");
  const manifest = JSON.parse(readFileSync(file, "utf8"));
  manifest.host_permissions = manifest.optional_host_permissions;
  delete manifest.optional_host_permissions;
  writeFileSync(file, JSON.stringify(manifest));
  return copy;
}

async function extension(browser: Browser): Promise<void> {
  const script = (
    await build({
      entryPoints: [join(root, "apps/extension/test/pages/editors.ts")],
      bundle: true,
      write: false,
      format: "iife",
      charset: "utf8",
    })
  ).outputFiles[0]?.text.replaceAll("</script", "<\\/script");
  const chat = await browser.newPage();
  await chat.setRequestInterception(true);
  chat.on("request", (request) => {
    const isPage = request.resourceType() === "document";
    void request.respond({
      status: isPage ? 200 : 404,
      contentType: "text/html; charset=utf-8",
      body: isPage ? `<!doctype html><title>Test</title><body><script>${script}</script>` : "",
    });
  });
  await chat.goto("https://claude.ai/");
  await pause(700);
  const found = [...(await browser.extensions()).values()].find((one) => one.id === ID);
  if (!found) throw new Error("The extension was not loaded");
  await found.triggerAction(chat);
  const target = await browser.waitForTarget((one) => one.url().endsWith("/panel.html"));
  const panel = await target.asPage();
  panel.setDefaultTimeout(25_000);
  await panel.setViewport({ width: 380, height: 720, deviceScaleFactor: 2 });

  await panel.waitForSelector("#list .row");
  await shoot(panel, "panel-packs");
  await panel.locator("::-p-aria(Search all packs)").fill("clocks differ");
  await has(panel, "match");
  await panel.evaluate(() => (document.activeElement as HTMLElement).blur());
  await shoot(panel, "panel-search");
  await press(panel, "TokenLess");
  await panel.locator(`.row ::-p-text(${PACK})`).click();
  await has(panel, "Always included");
  await has(panel, "Needs about");
  await shoot(panel, "panel-pack");
  await press(panel, "Preview");
  await panel.waitForSelector(".preview");
  await has(panel, "Ready to insert");
  await shoot(panel, "panel-preview");
  await press(panel, "Insert into Chat");
  await has(panel, "send it yourself");
  await panel.mouse.move(0, 0);
  await shoot(panel, "panel-inserted");
}

async function desktop(browser: Browser): Promise<void> {
  const program = join(bin, "tokenless-desktop");
  const service = spawn(program, ["--no-window", "--keywords-only", "--data-dir", data], { env });
  try {
    let address = "";
    for await (const line of createInterface(service.stdout)) {
      address = line.match(/http:\/\/\S+/)?.[0] ?? "";
      if (address) break;
    }
    const page = await browser.newPage();
    await page.setViewport({ width: 1280, height: 800, deviceScaleFactor: 2 });
    await page.goto(address);
    for (const name of ["field-trial-november", "storage-requirements", "sync-protocol"]) {
      const file = readFileSync(join(work, "papers", `${name}.pdf`)).toString("base64");
      await page.evaluate(
        async (text, title) => {
          const body = Uint8Array.from(atob(text), (letter) => letter.charCodeAt(0));
          const headers = { "x-file-name": title };
          const reply = await fetch("/api/documents", { method: "POST", headers, body });
          if (!reply.ok) throw new Error(await reply.text());
        },
        file,
        `${name}.pdf`,
      );
    }
    await page.waitForFunction(async () => {
      const state = await (await fetch("/api/state")).json();
      return state.documents.every((one: { state: string }) => one.state === "ready");
    });
    await page.reload();
    await has(page, "sync-protocol");
    await pause(600);
    await shoot(page, "desktop-library");
    await page.keyboard.down("Meta");
    await page.keyboard.press("k");
    await page.keyboard.up("Meta");
    await page.locator("#search-field").fill("clocks of the tablets differ");
    await page.keyboard.press("Enter");
    await page.locator(".result ::-p-text(sync-protocol.pdf)").click();
    await page.waitForSelector("#reader img");
    await pause(1500);
    await shoot(page, "desktop-search");
    await page.locator('[data-key="workspace:"]').click();
    await page.locator("#question").fill("What happens when two people change the same field?");
    await page.keyboard.press("Enter");
    await page.locator("::-p-text(Open p. 3)").click();
    await pause(1500);
    await page.evaluate(() => (document.activeElement as HTMLElement).blur());
    await shoot(page, "desktop-workspace");
  } finally {
    service.kill();
  }
}

mkdirSync(shots, { recursive: true });
let browser: Browser | undefined;
try {
  execFileSync(join(bin, "python"), [at("world.py"), work], { env, stdio: "inherit" });
  execFileSync(join(bin, "tokenless"), ["browser", "install", "--data-dir", data], { env });
  browser = await launch([permitted()]);
  const only = process.argv[2];
  if (only !== "desktop") await extension(browser);
  if (only !== "extension") await desktop(browser);
} finally {
  await browser?.close();
  rmSync(work, { recursive: true, force: true, maxRetries: 5 });
}
