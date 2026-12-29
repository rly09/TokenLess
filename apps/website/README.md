# Pannier website

Static pages for the website: home, how it works and documentation. They are written as components in TypeScript
(Preact, only while building) and become plain HTML. Browsers get one style sheet, one typeface and one script of about 1 KB for the copy buttons
and the menu on phones. Everything else works without a script. The website imports nothing from the desktop application or the extension.

Needs Node.js 22.18 or newer. Run in this folder:

| Command                   |                                                                                                                                                  |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| `npm ci --ignore-scripts` | Installs the pinned packages                                                                                                                     |
| `npm run dev`             | Builds, shows the result on <http://localhost:4173>, and builds again after changes                                                              |
| `npm run check`           | Lint, types, build, and tests of links, headings, commands, license and colours                                                                  |
| `npm run test:browser`    | The built pages in Chrome: five widths, both themes, accessibility (axe), keyboard, copying, animation, no script. `SHOTS=folder` saves pictures |
| `npm run capture`         | Takes the screenshots again and writes `src/data/demo.json`. macOS, `.venv` and a built extension needed                                         |

## Where things are

|                                   |                                                                                                                  |
| --------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `src/site.ts`                     | Address of the repository, license                                                                               |
| `src/pages`, `src/components`     | One file for each page, and the parts that they share                                                            |
| `src/styles`                      | The colours, shapes and the typeface come from `brand/tokens.css`. A test forbids others                         |
| `src/shots`, `src/data/demo.json` | Made by `npm run capture`. Do not edit them                                                                      |
| `capture/world.py`                | The made-up project in all examples. The real Pannier produces every output, and `pack verify` checks the quotes |
| `build.mjs`, `vercel.json`        | Build, and what Vercel needs                                                                                     |

Logo, icons, colours and the typeface (Anek Latin, OFL-1.1) come from `brand/`. `node capture/og.ts` draws the picture for links.

**Design.** A document with marks in it (`brand/README.md`). Each section has a title, one short line, and an example or a picture that shows the rest.
What needs more words belongs into the documentation. Yellow lies only on words. No slogans.

**The opening** shows one thing: a decision, and the message that it rests on. Controls come after the first scroll.

**Motion.** The marker in the opening is drawn once. Everything else answers a click or a pointer. Nothing moves with less motion.

**The Context Playground** (`src/components/pack.tsx`) is the second section of the start page. The goal and the decisions always go along;
the other four parts have a check box, as in the side panel. A choice below says how the pack gets into the next tool. The style sheet does all of it with `:has()` and a counter.

**Claims.** Say only what is built, and name what was not tested. The facts are in the documents that each section links to. When they change, change the page.

## Deploy on Vercel

Import the repository and set **Root Directory** to `apps/website`. Leave "Include files outside the root directory" on, because the build reads `brand/`. The rest
is in `vercel.json`. Canonical links use the production domain that Vercel reports; `SITE_URL` replaces it, for example `https://example.com`.

The links to GitHub work for visitors only when the repository is public.
