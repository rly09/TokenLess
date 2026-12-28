/** Checks the built website (dist/) without a browser: links, names, claims and colours. */

import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

const at = (path: string) => fileURLToPath(new URL(path, import.meta.url));
const root = at("../../..");
const dist = at("../dist");
const read = (path: string) => readFileSync(path, "utf8");
const pages = readdirSync(dist).filter((name) => name.endsWith(".html"));
const html = new Map(pages.map((name) => [name, read(join(dist, name))]));
const all = (text: string, pattern: RegExp) =>
  [...text.matchAll(pattern)].map((one) => one[1] ?? "");
const plain = (text: string) => text.replaceAll("&amp;", "&").replaceAll("&quot;", '"');

test("all pages are built", () => {
  assert.deepEqual(pages.sort(), ["404.html", "docs.html", "how-it-works.html", "index.html"]);
});

for (const [name, text] of html) {
  test(`${name}: internal links, anchors and files exist`, () => {
    const inside = all(text, /(?:href|src|srcset)="([/#][^"]*)"/g);
    assert.ok(inside.length > 10);
    for (const link of inside) {
      const [path = "", anchor] = link.split("#");
      const page = path === "" ? name : path === "/" ? "index.html" : `${path.slice(1)}.html`;
      if (path && !html.has(page)) assert.ok(existsSync(join(dist, path)), link);
      if (anchor) assert.ok(html.get(page)?.includes(`id="${anchor}"`), link);
    }
  });

  test(`${name}: links to the repository name real files`, () => {
    const links = all(text, /href="https:\/\/github\.com\/rly09\/TokenLess\/([^"]*)"/g);
    for (const link of links) {
      const path = link.match(/^(?:blob|tree)\/main\/(.+)$/)?.[1];
      assert.ok(path && existsSync(join(root, path)), link);
    }
  });

  test(`${name}: title, description, one h1, headings in order, pictures described`, () => {
    assert.match(text, /<title>[^<]{10,70}<\/title>/);
    assert.match(text, /<meta name="description" content="[^"]{20,180}"/);
    assert.equal(all(text, /<(h1)[ >]/g).length, 1);
    const levels = all(text, /<h([1-6])[ >]/g).map(Number);
    levels.reduce((before, level) => {
      assert.ok(level <= before + 1, `h${before}, then h${level}`);
      return level;
    }, 0);
    for (const image of text.match(/<img [^>]*>/g) ?? []) {
      assert.match(image, / alt="[^"]+"/);
      assert.match(image, / width="\d+"/);
      assert.match(image, / height="\d+"/);
    }
  });

  test(`${name}: nothing is loaded from elsewhere, and no style is in the page`, () => {
    assert.deepEqual(
      all(text, /<(?:script|img|source|iframe)[^>]*(?:src|srcset)="(https?:[^"]*)"/g),
      [],
    );
    assert.doesNotMatch(text, / style="|<style/);
  });
}

test("commands on the website are commands of TokenLess", () => {
  const commands = [...html.values()]
    .flatMap((text) => all(text, /data-copy="([^"]*)"/g))
    .map(plain);
  const readme = [
    "README.md",
    "docs/MCP_SERVER.md",
    "docs/CONVERSATIONS.md",
    "docs/CONTEXT_PACKS.md",
  ].map((file) => read(join(root, file)));
  assert.ok(commands.length > 12);
  for (const command of commands.filter((one) => one.startsWith("tokenless"))) {
    const [program, first, second] = command.split(" ");
    const known =
      first === "chats" || first === "pack"
        ? `${program} ${first} ${second}`
        : `${program} ${first}`;
    assert.ok(
      readme.some((text) => text.includes(known)),
      command,
    );
  }
});

test("the navigation and the footer hold only what they should", () => {
  const part = (text: string, name: string) =>
    text.match(new RegExp(`<${name} class=.*?</${name}>`, "s"))?.[0] ?? "";
  for (const text of html.values()) {
    assert.deepEqual(
      [...new Set(all(part(text, "header"), /href="([^"]*)"/g))],
      ["/", "/how-it-works", "/docs", "https://github.com/rly09/TokenLess"],
    );
    assert.match(part(text, "header"), /aria-label="View GitHub repository"/);
    assert.deepEqual(all(part(text, "footer"), /href="([^"]*)"/g), [
      "https://github.com/rly09/TokenLess/blob/main/LICENSE",
    ]);
    assert.doesNotMatch(text, /contribut/i);
  }
  // One way into the documentation, and one to the repository.
  const home = all(html.get("index.html") ?? "", /<a [^>]*href="([^"]*)"/g);
  assert.equal(home.filter((link) => link.startsWith("/docs")).length, 2); // top bar and phone menu
  assert.equal(home.filter((link) => link === "https://github.com/rly09/TokenLess").length, 1);
});

test("every page can be reached from the first one", () => {
  const seen = new Set(["index.html"]);
  for (const name of seen)
    for (const link of all(html.get(name) ?? "", /<a [^>]*href="\/([a-z-]+)[^"]*"/g))
      seen.add(`${link}.html`);
  assert.deepEqual([...seen, "404.html"].sort(), [...pages].sort());
});

test("the license is the one of the repository", () => {
  assert.match(read(join(root, "LICENSE")), /^MIT License\n/);
});

test("the colours are those of the applications", () => {
  const themes = (file: string) =>
    [...read(file).matchAll(/\{([^{}]*--ground:[^{}]*)\}/g)].map((block) =>
      Object.fromEntries(
        [...(block[1] ?? "").matchAll(/--([\w-]+):\s*(#[0-9a-f]{6})/g)].map((one) => [
          one[1],
          one[2],
        ]),
      ),
    );
  const ours = themes(at("../src/styles/base.css"));
  const theirs = themes(join(root, "packages/desktop/src/tokenless_desktop/ui/app.css"));
  assert.equal(ours.length, 2);
  ours.forEach((theme, number) => {
    for (const [name, colour] of Object.entries(theme)) {
      assert.equal(colour, theirs[number]?.[name], name);
    }
  });
  const styles = readdirSync(at("../src/styles")).map((name) => read(at(`../src/styles/${name}`)));
  const outside = styles.join("").match(/#[0-9a-f]{3,8}\b/gi)?.length;
  assert.equal(outside, ours.flatMap((theme) => Object.keys(theme)).length); // tokens only
});
