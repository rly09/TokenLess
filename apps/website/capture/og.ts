/** Draws the picture for links in social media, from the logo, the typeface and the slogan. */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";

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
  // The mark, larger than the picture: the frame, and the bag that hangs from it.
  await page.setContent(`<style>
    @font-face { font-family: A; src: url(${as("font/woff2", font)}); font-weight: 100 800; font-stretch: 75% 125%; }
    body { margin: 0; height: 630px; background: #0e3b36; position: relative; overflow: hidden; }
    img { position: absolute; left: 64px; top: 52px; height: 72px; }
    i { position: absolute; background: #eaf3f0; }
    p { position: absolute; left: 134px; top: 204px; right: 64px; bottom: 64px; margin: 0; box-sizing: border-box;
      padding: 42px 48px; background: #ffbe1a; color: #0d2420; border-radius: 0 0 170px 14px;
      font: 720 124px/0.98 A; letter-spacing: -0.03em; }
  </style><img src="${as("image/svg+xml", "../../../brand/logo-on-dark.svg")}">
  <i style="left:64px;top:156px;width:56px;bottom:0"></i>
  <i style="left:64px;top:156px;right:64px;height:36px;border-top-right-radius:36px"></i>
  <p>Pack once.<br>Clip onto any AI.</p>`);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: at("../src/og.png") as `${string}.png` });
} finally {
  await browser.close();
}
