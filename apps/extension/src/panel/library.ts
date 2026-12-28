import type { Match, Matches, PackSummary } from "../service.ts";
import type { App, View } from "./app.ts";
import { day, h, number, plural } from "./dom.ts";

const PAUSE = 120; // milliseconds without a key before the search starts

export async function showLibrary(app: App): Promise<View> {
  const packs = await app.service.packs();
  if (packs.length === 0) return { step: "Packs", view: [welcome(app)], foot: [] };
  const list = h("div", { id: "list" });
  const field = h("input", {
    type: "search",
    class: "field",
    placeholder: "Search all packs",
    "aria-label": "Search all packs",
    maxlength: 1000,
    spellcheck: "false",
  });
  field.value = app.words;
  let turn = 0;
  const update = async (pause: number) => {
    const mine = ++turn;
    app.words = field.value;
    const words = field.value.trim();
    if (!words) {
      list.replaceChildren(...packs.map((pack) => row(app, pack)));
      return;
    }
    if (pause > 0) await new Promise((done) => setTimeout(done, pause));
    if (mine !== turn) return;
    const found = await app.service.find(words);
    if (mine === turn) list.replaceChildren(...results(app, found, words));
  };
  field.addEventListener("input", () => void update(PAUSE).catch(app.failed));
  await update(0);
  return {
    step: "Packs",
    view: [h("div", { class: "search" }, field), list],
    foot: [],
    after: () => field.focus(),
  };
}

function welcome(app: App): HTMLElement {
  return h(
    "section",
    { class: "welcome" },
    h("h1", {}, "No context packs yet"),
    h("p", {}, "Pannier is connected. Packs that you create appear here."),
    h("h2", {}, "Create one in a terminal"),
    h("pre", {}, 'pannier pack create --title "My task" --goal "What I want"'),
    h("h2", {}, "Or look into a pack file"),
    h("p", {}, "It is not stored, and forgotten when the panel closes."),
    h("button", { type: "button", class: "button primary", click: app.chooseFiles }, "Open files"),
  );
}

function row(app: App, pack: PackSummary): HTMLElement {
  return h(
    "button",
    { type: "button", class: "row", click: () => void app.pack(pack.pack) },
    h("span", { class: "title" }, pack.title),
    h(
      "span",
      { class: "meta" },
      h("span", { class: "tag" }, pack.space ?? "Opened file, not stored"),
      h("span", { class: "faint" }, `Revision ${number(pack.revision)}, ${day(pack.updated_at)}`),
    ),
  );
}

function results(app: App, { matches, more, unreadable }: Matches, words: string): HTMLElement[] {
  let count = plural(matches.length, "match", "matches");
  if (matches.length === 0) count = "Nothing matches.";
  if (more) count = `The best ${number(matches.length)} matches`;
  if (unreadable > 0) count += ` ${plural(unreadable, "pack")} could not be read.`;
  return [
    h("p", { class: "count", role: "status" }, count),
    ...matches.map((match) => result(app, match, words)),
  ];
}

function result(app: App, match: Match, words: string): HTMLElement {
  const inside = match.type !== "title";
  const target = inside ? `${match.type}:${match.id}` : null;
  return h(
    "button",
    { type: "button", class: "row", click: () => void app.pack(match.pack, target) },
    h(
      "span",
      { class: "meta" },
      h("span", { class: "tag" }, match.label),
      match.superseded && h("span", { class: "faint" }, "superseded"),
    ),
    h("span", { class: "snippet" }, ...marked(match.text, words)),
    inside && h("span", { class: "faint clip" }, match.pack_title),
  );
}

/** For the eye only: what matches was decided by the engine, which also finds other word forms. */
function marked(text: string, words: string): (Node | string)[] {
  const escaped = words
    .normalize("NFC")
    .split(/\s+/)
    .map((word) => word.replace(/[\\^$.*+?()[\]{}|]/g, "\\$&"));
  const pattern = new RegExp(`(${escaped.join("|")})`, "giu");
  return text.split(pattern).map((piece, n) => (n % 2 ? h("mark", {}, piece) : piece));
}
