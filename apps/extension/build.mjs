// Writes the unpacked extension to dist/. Nothing is downloaded, and nothing is loaded at run time.
// The logo, the icons, the typeface, the colours and the controls come from brand/, which the
// desktop application uses too.
import { cp, rm } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const at = (path) => fileURLToPath(new URL(path, import.meta.url));

await rm(at("dist"), { recursive: true, force: true });
await cp(at("static"), at("dist"), { recursive: true });
const shared = ["pannier.svg", "tokens.css", "controls.css", "fonts"];
for (const name of [...shared, ...[16, 32, 48, 128].map((size) => `icon-${size}.png`)]) {
  await cp(at(`../../brand/${name}`), at(`dist/${name}`), { recursive: true });
}
await build({
  entryPoints: { worker: at("src/worker.ts"), panel: at("src/panel/app.ts") },
  outdir: at("dist"),
  bundle: true,
  format: "esm",
  target: "chrome120",
  charset: "utf8",
  logLevel: "warning",
});
