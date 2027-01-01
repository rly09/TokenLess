/** Looks at the built website in Chrome, as Vercel would serve it.
 *
 *    npm run test:browser                      set CHROME for another place of the browser
 *    SHOTS=/some/folder npm run test:browser   also saves pictures of every page
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import puppeteer, { type Page } from "puppeteer-core";
// @ts-expect-error: the build has no types
import { serve } from "../build.mjs";

const PORT = 4179;
const PATHS = ["/", "/how-it-works", "/docs", "/404"];
const REPOSITORY = "https://github.com/rly09/TokenLess";
const WIDTHS = [320, 375, 768, 1024, 1440];
const axe = readFileSync(createRequire(import.meta.url).resolve("axe-core/axe.min.js"), "utf8");
const shots = process.env.SHOTS;
const failures: string[] = [];

const server = await serve(PORT);
const browser = await puppeteer.launch({
  executablePath:
    process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
});

/** Still pictures: with less motion, every page is complete at once. */
const still = (theme: string) => [
  { name: "prefers-color-scheme", value: theme },
  { name: "prefers-reduced-motion", value: "reduce" },
];

async function open(path: string, width: number, moving = false): Promise<Page> {
  // A window of its own: Chrome stops the animations of a tab in the background.
  const page = await (moving ? await browser.createBrowserContext() : browser).newPage();
  page.setDefaultTimeout(5000); // enough for a server on this computer
  page.on("pageerror", (error) => failures.push(`${path}: ${error}`));
  page.on("console", (message) => {
    // The browser reports the answer 404 of the page for missing addresses.
    if (message.type() === "error" && path !== "/404") failures.push(`${path}: ${message.text()}`);
  });
  await page.setViewport({ width, height: 900 });
  if (!moving) await page.emulateMediaFeatures(still("light"));
  await page.goto(`http://localhost:${PORT}${path}`, { waitUntil: "networkidle0" });
  return page;
}

/** One page, in every width and both themes. */
async function look(path: string): Promise<void> {
  const page = await open(path, 1440);
  await page.evaluate(() => {
    for (const image of document.images) image.loading = "eager";
  });
  for (const theme of ["light", "dark"]) {
    await page.emulateMediaFeatures(still(theme));
    for (const width of WIDTHS) {
      await page.setViewport({ width, height: 900 });
      await page.waitForFunction(() => [...document.images].every((one) => one.complete));
      const wide = await page.evaluate(() => {
        const limit = document.documentElement.clientWidth;
        if (document.documentElement.scrollWidth <= limit) return [];
        return [...document.querySelectorAll("body *")]
          .filter((one) => one.getBoundingClientRect().right > limit + 0.5)
          .map((one) => `${one.tagName}.${one.className}`);
      });
      if (wide.length)
        failures.push(`${path} at ${width}: wider than the window: ${wide.slice(0, 4)}`);
      if (shots) {
        const name = `${path.slice(1) || "home"}-${width}-${theme}.png` as `${string}.png`;
        await page.screenshot({ path: join(shots, name) as `${string}.png`, fullPage: true });
      }
      if (width === 375 || width === 1440) {
        await page.evaluate(axe);
        const found = await page.evaluate(async () => {
          // biome-ignore lint/suspicious/noExplicitAny: added to the page above
          const result = await (globalThis as any).axe.run(document);
          return result.violations.map(
            (one: { id: string; nodes: { html: string; failureSummary: string }[] }) =>
              `${one.id}: ${one.nodes.map((node) => `${node.html} ${node.failureSummary}`).join(" | ")}`,
          );
        });
        for (const one of found)
          failures.push(`${path} at ${width}, ${theme}: ${one.slice(0, 500)}`);
      }
    }
  }
  const broken = await page.evaluate(() =>
    [...document.images].filter((one) => !one.naturalWidth).map((one) => one.currentSrc),
  );
  failures.push(...broken.map((one) => `${path}: picture ${one} is broken`));
  await page.close();
  console.log(`ok    looked at ${path}`);
}

async function use(): Promise<void> {
  const page = await open("/", 1440);
  await page.keyboard.press("Tab");
  assert.equal(await page.evaluate(() => document.activeElement?.className), "skip");
  await page.keyboard.press("Enter");
  assert.equal(await page.evaluate(() => document.activeElement?.id), "content");
  // The playground, with the keyboard: a part stays behind, and another tool is chosen.
  const struck = () =>
    page.$eval('[value="code"] + span', (one) => getComputedStyle(one).textDecorationColor);
  const way = () =>
    page.$$eval(".ways p", (all) =>
      all
        .filter((one) => one.checkVisibility({ visibilityProperty: true }))
        .map((one) => one.textContent),
    );
  /** The number is written by the style sheet. The accessibility tree has it as people hear it. */
  const line = await page.$(".count");
  assert.ok(line);
  const count = async () =>
    JSON.stringify(await page.accessibility.snapshot({ interestingOnly: false, root: line })).match(
      /"name":"(\d+) ?"/,
    )?.[1];
  const before = await struck();
  assert.equal(await count(), "7");
  assert.equal(await page.$$eval(".pack [type=checkbox]", (all) => all.length), 4);
  await page.focus('.pack [value="code"]');
  await page.keyboard.press("Space");
  assert.notEqual(await struck(), before);
  assert.equal(await count(), "6");
  await page.keyboard.press("Space");
  assert.equal(await struck(), before);
  assert.match((await way()).join(), /^The side panel .* Claude\.$/);
  await page.focus('.pack [value="Claude"]');
  await page.keyboard.press("ArrowLeft");
  assert.deepEqual(await way(), ["Claude Code loads it through the local MCP server."]);
  // The button leads to the installation, where a command is copied as it is written.
  await Promise.all([page.waitForNavigation(), page.click(".hero .button")]);
  assert.equal(new URL(page.url()).pathname, "/docs");
  await browser
    .defaultBrowserContext()
    .overridePermissions(`http://localhost:${PORT}`, [
      "clipboard-read",
      "clipboard-write",
      "clipboard-sanitized-write",
    ]);
  await page.bringToFront();
  await page.click("#install .copy");
  await page.waitForFunction(
    () => document.querySelector("#install .copy")?.textContent === "Copied",
  );
  assert.equal(
    await page.evaluate(() => navigator.clipboard.readText()),
    "git clone https://github.com/rly09/TokenLess.git && cd TokenLess",
  );
  // The navigation leads to both pages and marks the open one.
  for (const path of ["/how-it-works", "/docs"]) {
    await Promise.all([page.waitForNavigation(), page.click(`.links a[href="${path}"]`)]);
    assert.equal(new URL(page.url()).pathname, path);
    assert.equal(await page.$eval(".links [aria-current]", (a) => a.getAttribute("href")), path);
  }
  // GitHub is an icon with a name and a tip, also for the keyboard.
  assert.equal(await page.$eval(".github", (a) => (a as HTMLAnchorElement).href), REPOSITORY);
  assert.equal(await (await page.$(".tip"))?.isVisible(), false);
  await page.hover(".github");
  assert.equal(await (await page.$(".tip"))?.isVisible(), true);
  await page.mouse.move(0, 500);
  await page.focus(".links li:last-child a");
  await page.keyboard.press("Tab");
  assert.equal(await page.evaluate(() => document.activeElement?.className), "github");
  assert.equal(await (await page.$(".tip"))?.isVisible(), true);
  await page.goto(`http://localhost:${PORT}/`);
  await page.close();

  const phone = await open("/", 320);
  await phone.focus(".menu summary");
  await phone.keyboard.press("Enter");
  assert.ok(await (await phone.$('.menu a[href="/docs"]'))?.isVisible());
  assert.ok(await (await phone.$(".github"))?.isVisible());
  await phone.keyboard.press("Escape");
  assert.equal(await phone.$(".menu[open]"), null);
  await phone.close();

  const plain = await browser.newPage();
  await plain.setJavaScriptEnabled(false);
  await plain.goto(`http://localhost:${PORT}/`);
  await plain.click('.pack [value="Gemini"]');
  assert.ok(await (await plain.$(".ways :nth-child(3)"))?.isVisible());
  await plain.close();
  console.log("ok    keyboard, playground, copying, navigation, menu, no script");
}

/** The one animation: the marker is drawn when the page opens, and then it rests. */
async function move(width: number): Promise<void> {
  const page = await open("/", width, true);
  const stroke = (part: string, length: RegExp) =>
    page.waitForFunction(
      (query, source) =>
        [...document.querySelectorAll(query)].every((one) =>
          new RegExp(source).test(getComputedStyle(one).backgroundSize),
        ),
      {},
      `${part} mark`,
      length.source,
    );
  await stroke(".example", /^100% /);
  await page.click('.pack [value="chat"]');
  await stroke('.pack [value="chat"] + span', /^0(px|%) /);
  await page.close();
  console.log(`ok    animation at ${width}`);
}

try {
  const checks = await Promise.allSettled([use(), move(1440), move(390), ...PATHS.map(look)]);
  for (const one of checks) if (one.status === "rejected") failures.push(String(one.reason?.stack));
} finally {
  await browser.close();
  server.close();
}
if (failures.length) {
  console.log([...new Set(failures)].join("\n"));
  process.exitCode = 1;
}
