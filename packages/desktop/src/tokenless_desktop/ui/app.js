import { api } from "./api.js";
import { ask, h, icon, logo, menu, plural, toast } from "./dom.js";
import { libraryView } from "./library.js";
import * as reader from "./reader.js";
import { searchView } from "./search.js";
import { settingsView } from "./settings.js";
import { act, onChange, refresh, state } from "./store.js";
import { workspaceView } from "./workspace.js";

const view = document.getElementById("view");
const VIEWS = { library: libraryView, search: searchView, workspace: workspaceView, settings: settingsView };
const app = { importFiles, chooseFiles, show, collection: null };
const MAC = /Mac/.test(navigator.platform);
let current = { name: "", leave: () => {} };

export function show(name, options = {}) {
  current.leave();
  app.collection = options.collection ?? null;
  const node = h("div", { style: { display: "contents" } });
  view.replaceChildren(node);
  current = { name, leave: VIEWS[name](node, app, options) || (() => {}) };
  if (document.body.classList.contains("wide")) reader.setWide(false);
  drawSide();
}

// The sidebar is built once. Then only what changed is set, so the focus stays where it is.
const count = h("span", { class: "num" });
const shelf = h("div", { class: "shelf", role: "group", "aria-label": "Collections" });
const entries = [
  navigation("library", "Library", "library", {}, count),
  shelf,
  navigation("search", "Search", "search", { key: "K" }),
  navigation("workspace", "Workspace", "workspace"),
  h("p", { class: "local" }, "Your documents stay on this computer."),
  navigation("settings", "Settings", "settings"),
];
document.getElementById("side").append(logo(), ...entries);

function navigation(name, label, iconName, { key } = {}, more = null) {
  return h("button", {
    class: "nav", type: "button", "data-key": name, "aria-keyshortcuts": key ? `${MAC ? "Meta" : "Control"}+${key}` : null,
    onclick: () => show(name),
  }, icon(iconName), h("span", {}, label), more,
  key ? h("kbd", { "aria-hidden": "true" }, `${MAC ? "⌘" : "Ctrl+"}${key}`) : null);
}

let drawnShelf = "";
function drawShelf() {
  const text = JSON.stringify(state.collections);
  if (text === drawnShelf) return; // keep the focus while something else changes
  drawnShelf = text;
  const focused = shelf.contains(document.activeElement) ? document.activeElement.dataset.key : null;
  shelf.replaceChildren(...state.collections.map((item) => {
    const node = h("button", { type: "button", "data-key": item.id, onclick: () => show("library", { collection: item.id }) },
      h("span", { class: "clip" }, item.name), h("span", { class: "num" }, item.document_count));
    node.addEventListener("contextmenu", (event) => { event.preventDefault(); collectionMenu(node, item); });
    return node;
  }), h("button", { type: "button", class: "add", "data-key": "new", onclick: newCollection }, h("span", { class: "clip" }, "New collection…")));
  if (focused) [...shelf.children].find((node) => node.dataset.key === focused)?.focus();
}

function drawSide() {
  drawShelf();
  count.textContent = state.documents.length || "";
  const here = app.collection ?? current.name;
  for (const entry of [...entries, ...shelf.children]) {
    if (entry.dataset.key === here) entry.setAttribute("aria-current", "page");
    else entry.removeAttribute("aria-current");
  }
}

async function newCollection() {
  const name = await ask({ title: "New collection", action: "Create", value: "" });
  if (!name) return;
  const made = await act(() => api.post("/api/collections", { name }));
  if (made) show("library", { collection: made.id });
}

export function collectionMenu(anchor, item) {
  menu(anchor, [
    { label: "Rename…", run: async () => {
      const name = await ask({ title: "Rename collection", action: "Rename", value: item.name });
      if (name) await act(() => api.patch(`/api/collections/${item.id}`, { name }));
    } },
    { label: "Delete collection…", run: async () => {
      const text = "The documents in it stay in your library.";
      if (!await ask({ title: `Delete “${item.name}”?`, text, action: "Delete collection" })) return;
      if (await act(() => api.delete(`/api/collections/${item.id}`)) && app.collection === item.id) show("library");
    } },
  ]);
}
app.collectionMenu = collectionMenu;

// Import

function chooseFiles() {
  const input = h("input", { type: "file", accept: ".pdf,application/pdf", multiple: true });
  input.addEventListener("change", () => importFiles([...input.files]));
  input.click();
}

async function importFiles(files) {
  const collection = app.collection;
  const pdfs = files.filter((file) => /\.pdf$/i.test(file.name) || file.type === "application/pdf");
  const problems = [];
  let known = 0;
  if (files.length > pdfs.length) problems.push(`${plural(files.length - pdfs.length, "file")} skipped: only PDFs can be added.`);
  for (const file of pdfs) {
    try {
      const reply = await api.upload(file, collection);
      if (!reply.new) known += 1;
      refresh().catch(() => {});
    } catch (error) {
      problems.push(`${file.name}: ${error.message}`);
      if (error.code === "OFFLINE") break;
    }
  }
  await refresh().catch(() => {});
  if (known) problems.unshift(`${plural(known, "document")} already in your library.`);
  problems.forEach(toast);
}

let depth = 0;
const carriesFiles = (event) => [...(event.dataTransfer?.types || [])].includes("Files");
const drop = document.getElementById("drop");
addEventListener("dragenter", (event) => { if (carriesFiles(event)) { depth += 1; drop.hidden = false; } });
addEventListener("dragleave", (event) => { if (carriesFiles(event) && --depth <= 0) { depth = 0; drop.hidden = true; } });
addEventListener("dragover", (event) => { if (carriesFiles(event)) event.preventDefault(); });
addEventListener("drop", (event) => {
  if (!carriesFiles(event)) return;
  event.preventDefault();
  depth = 0;
  drop.hidden = true;
  importFiles([...event.dataTransfer.files]);
});

// Keys

addEventListener("keydown", (event) => {
  if (document.querySelector("dialog[open]")) return;
  const command = event.metaKey || event.ctrlKey;
  const key = event.key.toLowerCase();
  if (command && key === "k") { event.preventDefault(); show("search"); }
  else if (command && key === "o") { event.preventDefault(); chooseFiles(); }
  else reader.handleKey(event, command);
});

onChange(() => {
  document.documentElement.dataset.theme = state.preferences.theme;
  if (app.collection && !state.collections.some((item) => item.id === app.collection)) show("library");
  drawSide();
});

refresh().then(() => show("library")).catch((error) => {
  view.replaceChildren(h("div", { class: "whole" }, h("div", { class: "empty" }, h("h2", {}, "Pannier is not running"), h("p", {}, error.message))));
});
