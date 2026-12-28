// Writes the website to dist/: one HTML file for each page, one style sheet, one small script.
// The logo, the icons, the typeface and the colours come from brand/. `--serve` also shows the result and builds again after changes.
import { createHash } from "node:crypto";
import { watch } from "node:fs";
import { cp, mkdir, readdir, readFile, rm, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { basename, dirname, extname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { build } from "esbuild";

const at = (path) => fileURLToPath(new URL(path, import.meta.url));
const dist = at("dist");
const PORT = Number(process.env.PORT ?? 4173);

/** The address for canonical links and previews. Vercel sets the second name. */
function address() {
  const host = process.env.VERCEL_PROJECT_PRODUCTION_URL;
  const url = process.env.SITE_URL ?? (host ? `https://${host}` : `http://localhost:${PORT}`);
  return url.replace(/\/$/, "");
}

/** Copies a file under a name with a part of its hash, so that browsers can keep it for ever. */
async function hashed(source) {
  const bytes = await readFile(source);
  const end = extname(source);
  const hash = createHash("sha256").update(bytes).digest("hex").slice(0, 8);
  const name = `/assets/${basename(source, end)}-${hash}${end}`;
  await writeFile(join(dist, name), bytes);
  return name;
}

async function run() {
  await rm(dist, { recursive: true, force: true });
  await mkdir(join(dist, "assets"), { recursive: true });

  const files = {};
  for (const name of await readdir(at("src/shots")))
    files[name] = await hashed(at(`src/shots/${name}`));
  files["logo-on-dark.svg"] = await hashed(at("../../brand/logo-on-dark.svg"));
  files["og.png"] = await hashed(at("src/og.png"));
  // Browsers keep an icon for a long time, so a new icon needs a new address. The plain addresses
  // stay for programs that ask for them without reading the page.
  for (const name of ["favicon.ico", "icon.svg", "icon-512.png"]) {
    files[name] = await hashed(at(`../../brand/${name}`));
    await cp(at(`../../brand/${name}`), join(dist, name));
  }

  const { metafile } = await build({
    entryPoints: { site: at("src/styles/site.css"), page: at("src/client/page.ts") },
    outdir: join(dist, "assets"),
    entryNames: "[name]-[hash]",
    chunkNames: "[name]-[hash]",
    splitting: true, // the animations are a file of their own, loaded only where they are wanted
    assetNames: "[name]-[hash]",
    loader: { ".woff2": "file" },
    bundle: true,
    minify: true,
    format: "esm",
    target: ["chrome120", "safari17", "firefox121"],
    metafile: true,
    logLevel: "warning",
  });
  for (const [path, { entryPoint }] of Object.entries(metafile.outputs)) {
    const url = `/assets/${basename(path)}`;
    if (extname(path) === ".woff2") files.font = url;
    else if (entryPoint?.endsWith("site.css")) files["site.css"] = url;
    else if (entryPoint?.endsWith("page.ts")) files["page.js"] = url;
  }

  const code = at("node_modules/.cache/pages.mjs");
  await build({
    entryPoints: [at("src/render.tsx")],
    outfile: code,
    bundle: true,
    platform: "node",
    format: "esm",
    jsx: "automatic",
    jsxImportSource: "preact",
    logLevel: "warning",
  });
  const { render } = await import(`${pathToFileURL(code)}?${Date.now()}`);
  for (const [path, text] of Object.entries(render({ files, url: address() }))) {
    await mkdir(dirname(join(dist, path)), { recursive: true });
    await writeFile(join(dist, path), text);
  }
}

const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css",
  ".js": "text/javascript",
  ".svg": "image/svg+xml",
  ".webp": "image/webp",
  ".png": "image/png",
  ".ico": "image/x-icon",
  ".woff2": "font/woff2",
  ".txt": "text/plain",
  ".xml": "application/xml",
};

/** Like Vercel with `cleanUrls`, with the same headers. */
export async function serve(port = PORT) {
  const { headers } = JSON.parse(await readFile(at("vercel.json"), "utf8"));
  const server = createServer(async (request, response) => {
    const path = new URL(request.url ?? "/", "http://localhost").pathname;
    const name = path === "/" ? "/index.html" : extname(path) ? path : `${path}.html`;
    const file = join(dist, name); // `new URL` has already removed every ".."
    for (const { key, value } of headers[0].headers) response.setHeader(key, value);
    try {
      const bytes = await readFile(file);
      response.writeHead(200, {
        "content-type": TYPES[extname(file)] ?? "application/octet-stream",
      });
      response.end(bytes);
    } catch {
      response.writeHead(404, { "content-type": TYPES[".html"] });
      response.end(await readFile(join(dist, "404.html")).catch(() => "Not found"));
    }
  });
  await new Promise((done) => server.listen(port, "127.0.0.1", done));
  return server;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  await run();
  if (process.argv.includes("--serve")) {
    await serve();
    console.log(`http://localhost:${PORT}`);
    let timer;
    watch(at("src"), { recursive: true }, () => {
      clearTimeout(timer);
      timer = setTimeout(() => run().catch((error) => console.error(error.message)), 80);
    });
  }
}
