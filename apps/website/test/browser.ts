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
      await page
        .waitForFunction(
          (name) =>
            document.querySelector<HTMLImageElement>(".logo img")?.currentSrc.includes(name),
          {},
          `logo-on-${theme}`,
        )
        .catch(() => failures.push(`${path}: not the logo for ${theme}`));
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
  // With less motion, the playground still works, at once and with the keyboard.
  await page.focus(".piece");
  await page.keyboard.press("Enter");
  assert.equal(await page.$eval(".piece", (one) => one.getAttribute("aria-pressed")), "false");
  assert.match(await page.$eval(".play [role=status]", (one) => one.textContent ?? ""), /^One/);
  await page.keyboard.press("Enter");
  assert.match(await page.$eval(".play [role=status]", (one) => one.textContent ?? ""), /^All/);
  // A command is copied as it is written.
  await browser
    .defaultBrowserContext()
    .overridePermissions(`http://localhost:${PORT}`, [
      "clipboard-read",
      "clipboard-write",
      "clipboard-sanitized-write",
    ]);
  await page.bringToFront();
  await page.click(".source .copy");
  await page.waitForFunction(
    () => document.querySelector(".source .copy")?.textContent === "Copied",
  );
  assert.equal(
    await page.evaluate(() => navigator.clipboard.readText()),
    "git clone https://github.com/rly09/TokenLess.git",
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
  // The budget works with the keyboard, and shows one result.
  await page.focus('.budget [value="450"]');
  await page.keyboard.press("ArrowLeft");
  const visible = () =>
    page.$$eval(".result", (all) =>
      all
        .filter((one) => one.checkVisibility({ visibilityProperty: true }))
        .map((one) => one.textContent),
    );
  assert.deepEqual(await visible(), ["Too small: the rules need 425"]);
  await page.click('.budget [value="900"]');
  assert.deepEqual(await visible(), ["623 of 900 tokens, estimated"]);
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
  assert.ok(await (await plain.$(".piece"))?.isVisible());
  await plain.click('.budget [value="700"]');
  assert.ok(await (await plain.$('[data-budget="700"]'))?.isVisible());
  await plain.close();
  console.log("ok    keyboard, budget, copying, navigation, menu, no script");
}

/** The animations: they finish, follow the reader, and leave nothing hidden. */
async function move(width: number): Promise<void> {
  const page = await open("/", width, true);
  page.setDefaultTimeout(9000);
  const seen = (query: string) =>
    page.waitForFunction(
      (name) =>
        [...document.querySelectorAll(name)].every(
          (one) =>
            one.checkVisibility({ opacityProperty: true }) && getComputedStyle(one).opacity === "1",
        ),
      {},
      query,
    );
  await page.waitForSelector(".play.live");
  await page.$eval(".cells", (one) => one.scrollIntoView({ block: "center" }));
  const inside = (count: number) =>
    page.waitForFunction((n) => document.querySelectorAll(".piece.in").length === n, {}, count);
  const copied = (tool: string) =>
    page.waitForFunction(
      (name) =>
        document.querySelectorAll(`label:has([value="${name}"]) rect.in`).length ===
        document.querySelectorAll(".piece.in").length,
      {},
      tool,
    );
  // Five parts find their place. A click brings the next one, and all of it goes to each tool.
  await inside(5);
  const middle = (query: string) =>
    page.$eval(query, (one) => {
      const box = one.getBoundingClientRect();
      return [box.x + box.width / 2, box.y + box.height / 2] as const;
    });
  const loose = '.piece[aria-pressed="false"]';
  await page.$eval(loose, (one) => (one as HTMLElement).click());
  await inside(6);
  if (width > 1000) {
    // Carried by the mouse, first beside the pack and then into it.
    const [x, y] = await middle(loose);
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x + 60, y + 20, { steps: 4 });
    await page.mouse.up();
    await inside(6);
    const [from, down] = await middle(loose);
    const [to, across] = await middle(".cells");
    await page.mouse.move(from, down);
    await page.mouse.down();
    await page.mouse.move(to, across, { steps: 6 });
    await page.mouse.up();
  } else await page.$eval(loose, (one) => (one as HTMLElement).click());
  await inside(7);
  await copied("Claude");
  await page.click('.tools [value="Gemini"]');
  await copied("Gemini");
  await page.click(".again");
  await inside(0);
  await page.click(".again");
  await inside(8);
  await copied("Gemini");
  // Then it rests: no packet, and every part exactly in its cell.
  await page.waitForFunction(
    () =>
      !document.querySelector(".packet") &&
      [...document.querySelectorAll<HTMLElement>(".piece")].every((one) => !one.style.transform),
  );

  const pinned = await page.$(".flow.pinned");
  assert.equal(pinned !== null, width > 1000);
  for (const [n, name] of ["import", "search", "organize", "transfer"].entries()) {
    if (pinned) await page.click(`#${name} h2 a`);
    else await page.$eval(`#${name} .scene`, (one) => one.scrollIntoView({ block: "center" }));
    await page.waitForSelector(`.flow-steps > .on:nth-child(${n + 1})`);
    await seen(`#${name} :is(.stored li, .hits li, .made > *, blockquote, .shot)`);
  }

  // The way of a reader through the whole page. After it, nothing may still be hidden.
  const height = await page.evaluate(() => document.documentElement.scrollHeight);
  for (let top = 0; top < height; top += 500) {
    await page.evaluate((y) => scrollTo(0, y), top);
    await new Promise((done) => setTimeout(done, 90));
  }
  await seen("[data-reveal], .highlights > li, .statement h2 span");
  assert.equal(await page.$(".dry > :not(.wet)"), null);

  await page.click('.showcase [value="packs"]');
  await page.waitForFunction(
    () =>
      getComputedStyle(document.querySelector('[data-front="packs"]') as Element).zIndex === "3",
  );
  await page.click('.budget [value="900"]');
  await page.waitForFunction(
    () => document.querySelector('[data-budget="900"] .used')?.getAttribute("width") === "623",
  );
  await page.close();
  console.log(`ok    animations at ${width}`);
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
