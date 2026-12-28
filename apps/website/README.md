# Pannier website

Static pages for the website: home, how it works and documentation. They are written as components in TypeScript
(Preact, only while building) and become plain HTML. Browsers get one style sheet, one typeface and a script of a few KB for the copy buttons,
the menu and the playground. The animations (`src/client/motion.ts`, with [Motion](https://motion.dev), MIT) are a file of their own, 36 KB compressed. It is not loaded
for people who ask for less motion. All choices and demonstrations work without any script. The website imports nothing from the desktop application or the extension.

Needs Node.js 22.18 or newer. Run in this folder:

| Command                   |                                                                                                                                                   |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| `npm ci --ignore-scripts` | Installs the pinned packages                                                                                                                      |
| `npm run dev`             | Builds, shows the result on <http://localhost:4173>, and builds again after changes                                                               |
| `npm run check`           | Lint, types, build, and tests of links, headings, commands, license and colours                                                                   |
| `npm run test:browser`    | The built pages in Chrome: five widths, both themes, accessibility (axe), keyboard, copying, animations, no script. `SHOTS=folder` saves pictures |
| `npm run capture`         | Takes the screenshots again and writes `src/data/demo.json`. macOS, `.venv` and a built extension needed                                          |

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

**Design.** The page is the mark: a spruce rack with things that hang from it. Yellow is what you carry, and nothing else (`brand/README.md`).

**Motion.** Movement shows where something comes from or goes to. It runs
once or follows the reader, never in a loop, and never carries information of its own.

**The Context Playground** (`src/client/playground.ts`) shows eight parts of a real pack in a yellow bag on a rack: the
mark, large. A strap leads to the chosen AI tool. Parts can be clicked, carried with the mouse, or moved with the keyboard. With less motion they change place at once.

**Claims.** Say only what is built, and name what was not tested. The facts are in the documents that each section links to. When they change, change the page.

## Deploy on Vercel

Import the repository and set **Root Directory** to `apps/website`. Leave "Include files outside the root directory" on, because the build reads `brand/`. The rest
is in `vercel.json`. Canonical links use the production domain that Vercel reports; `SITE_URL` replaces it, for example `https://example.com`.

The links to GitHub work for visitors only when the repository is public.
