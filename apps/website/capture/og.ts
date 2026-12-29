/** Draws the picture for links in social media, from the logo, the typeface and the sentence that
 *  the start page opens with. */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";
import { PURPOSE } from "../src/site.ts";

const at = (path: string) => fileURLToPath(new URL(path, import.meta.url));
const as = (type: string, path: string) =>
  `data:${type};base64,${readFileSync(at(path)).toString("base64")}`;
const font = "../../../brand/fonts/anek-latin.woff2";

const browser = await puppeteer.launch({
  executablePath:
    process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
});
try {
  const page = await browser.newPage();
  await page.setViewport({ width: 1200, height: 630 });
  await page.setContent(`<style>
    @font-face { font-family: A; src: url(${as("font/woff2", font)}); font-weight: 100 800; font-stretch: 75% 125%; }
    body { margin: 0; height: 630px; background: #fff; color: #1b201d; position: relative; }
    img { position: absolute; left: 80px; top: 72px; height: 48px; }
    h1 { position: absolute; left: 80px; bottom: 64px; margin: 0; width: 1000px; text-wrap: balance; font: 590 96px/1.1 A; letter-spacing: -0.012em; }
  </style><img src="${as("image/svg+xml", "../../../brand/logo-on-light.svg")}"><h1>${PURPOSE}</h1>`);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: at("../src/og.png") as `${string}.png` });
} finally {
  await browser.close();
}
