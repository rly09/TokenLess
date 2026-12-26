/** What the tests in a real browser share: a temporary home folder with packs, the browser that is
 *  named in the first argument, and what a person does in the panel. Nothing of the user is read. */

import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import puppeteer, { type Browser, type Page } from "puppeteer-core";

export const at = (path: string) => fileURLToPath(new URL(path, import.meta.url));
const root = at("../../..");
const bin = process.env.TOKENLESS_BIN ?? join(root, ".venv/bin");
export const ID = "bjmacecanalghpoahndbnnoginamined";
export const HOST = "com.tokenless.browser_host";
const BROWSERS = {
  chrome: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  brave: "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
};
const wanted = process.argv[2] as keyof typeof BROWSERS | undefined;
if (!wanted || !BROWSERS[wanted]) throw new Error("Name a browser: chrome or brave");
export const name = wanted;
if (!existsSync(BROWSERS[name])) {
  console.log(`${name}: not installed, nothing was tested`);
  process.exit(0);
}

export const work = mkdtempSync(join(tmpdir(), "tokenless-panel-"));
export const home = join(work, "home");
export const data = join(work, "data");
const env = { ...process.env, HOME: home, CFFIXED_USER_HOME: home };
mkdirSync(home);
export const tokenless = (...words: string[]) =>
  execFileSync(join(bin, "tokenless"), words, { env, encoding: "utf8" });
execFileSync(join(bin, "python"), [join(root, "tests/browser_packs.py"), work], {
  env: { ...env, PYTHONPATH: join(root, "tests") },
});
export const expected = JSON.parse(readFileSync(join(work, "expected.json"), "utf8")) as Record<
  "complete" | "without_note" | "small" | "signs",
  string
>;

const shots = process.env.SHOTS;
let running: Browser | undefined;

export async function launch(extensions: string[], options: { headless?: boolean } = {}) {
  running = await puppeteer.launch({
    executablePath: BROWSERS[name],
    headless: options.headless ?? !process.env.HEADED, // its clipboard is not the one of the computer
    enableExtensions: extensions,
    userDataDir: join(home, "Library/Application Support/Google/Chrome"),
    env,
  });
  return running;
}

/** Later steps use what earlier ones left, so the first failure ends the test. */
export async function step(title: string, run: () => Promise<void>): Promise<void> {
  try {
    await run();
  } catch (error) {
    console.log(`FAIL  ${name}: ${title}`);
    for (const page of (await running?.pages()) ?? []) {
      console.log((await page.evaluate(() => document.body.textContent)).slice(0, 500));
    }
    throw error;
  }
  console.log(`ok    ${name}: ${title}`);
}
export const has = (page: Page, text: string) =>
  page.waitForFunction((wanted) => document.body.textContent.includes(wanted), {}, text);
export async function press(page: Page, label: string): Promise<void> {
  await page.locator(`::-p-aria([name="${label}"][role="button"])`).click();
}
export async function shot(page: Page, title: string): Promise<void> {
  if (shots && name === "chrome") {
    await page.screenshot({ path: join(shots, `${title}.png`) as `${string}.png` });
  }
}
export async function openFiles(page: Page, ...names: string[]): Promise<void> {
  const picker = await page.$("#picker");
  assert.ok(picker);
  await (picker as unknown as { uploadFile(...files: string[]): Promise<void> }).uploadFile(
    ...names.map((one) => join(work, `${one}.json`)),
  );
}
