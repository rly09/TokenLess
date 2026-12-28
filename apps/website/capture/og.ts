/** Draws the picture for links in social media, from the logo, the typeface and the slogan. */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";

const at = (path: string) => fileURLToPath(new URL(path, import.meta.url));
const as = (type: string, path: string) =>
  `data:${type};base64,${readFileSync(at(path)).toString("base64")}`;
const font = "../node_modules/@fontsource-variable/archivo/files/archivo-latin-wdth-normal.woff2";

const browser = await puppeteer.launch({
  executablePath:
    process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
});
try {
  const page = await browser.newPage();
  await page.setViewport({ width: 1200, height: 630 });
  await page.setContent(`<style>
    @font-face { font-family: A; src: url(${as("font/woff2", font)}); font-weight: 100 900; font-stretch: 62% 125%; }
    body { margin: 0; height: 630px; display: flex; flex-direction: column; justify-content: space-between;
      box-sizing: border-box; padding: 72px; background: #141414; color: #ffffff; }
    img { height: 56px; align-self: start; }
    p { margin: 0; font: 580 112px/1 A; font-stretch: 110%; letter-spacing: -0.038em; }
  </style><img src="${as("image/svg+xml", "../../../brand/logo-on-dark.svg")}"><p>Your context.<br>Across every AI.</p>`);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: at("../src/og.png") as `${string}.png` });
} finally {
  await browser.close();
}
