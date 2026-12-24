import { api } from "./api.js";
import { h, icon, pageLabel, plural } from "./dom.js";
import * as reader from "./reader.js";
import { onChange, state } from "./store.js";

const METHODS = [["auto", "Best"], ["bm25", "Keywords"], ["semantic", "Meaning"], ["hybrid", "Both"]];
const NAMES = { bm25: "keywords", semantic: "meaning", hybrid: "keywords and meaning" };
const memory = { query: "", method: "auto", scope: "all", reply: null };

// Fills a select with the library, its collections and its documents.
export function scopeOptions(select, value) {
  const documents = state.documents.filter((item) => item.state === "ready");
  // A document that is still being read stays chosen. Another choice would search other texts.
  const waiting = state.documents.find((item) => `d:${item.id}` === value && item.state !== "ready");
  select.replaceChildren(
    waiting ? h("option", { value }, `${waiting.name} (not ready)`) : "",
    h("option", { value: "all" }, "Whole library"),
    state.collections.length ? h("optgroup", { label: "Collections" }, state.collections.map((item) => h("option", { value: `c:${item.id}` }, item.name))) : "",
    documents.length ? h("optgroup", { label: "Documents" }, documents.map((item) => h("option", { value: `d:${item.id}` }, item.name))) : "");
  select.value = value;
  if (select.selectedIndex < 0) select.value = "all";
}

export function scopeIds(value) {
  if (value.startsWith("d:")) return [value.slice(2)];
  if (value.startsWith("c:")) return state.documents.filter((item) => item.collections.includes(value.slice(2))).map((item) => item.id);
  return null;
}

// Forget results with text of deleted documents, also if they were deleted in another view.
function forgetDeleted() {
  const gone = memory.reply?.passages.some((item) => !state.documents.some((found) => found.id === item.document_id));
  if (gone) memory.reply = null;
  return gone;
}

export function searchView(root) {
  let pending = null;
  const field = h("input", { type: "search", id: "search-field", "aria-label": "Search your documents", placeholder: "Search with words, a question or an “exact phrase”", value: memory.query, maxlength: "2000", autocomplete: "off" });
  const scope = h("select", { id: "search-scope", "aria-label": "Where to search", onchange: () => { memory.scope = scope.value; run(); } });
  const methods = h("div", { class: "segments", role: "group", "aria-label": "How to search" });
  const results = h("div");
  root.append(
    h("div", { class: "head" }, h("h1", {}, "Search")),
    h("div", { class: "body" },
      h("form", { class: "searchbox", onsubmit: (event) => { event.preventDefault(); run(); } }, icon("search"), field, h("button", { class: "button primary", type: "submit" }, "Search")),
      h("div", { class: "options" }, methods, scope), results));

  function drawMethods() {
    methods.replaceChildren(...METHODS.map(([id, label]) => h("button", {
      type: "button", "aria-pressed": String(memory.method === id), disabled: Boolean(state.semantic_problem) && (id === "semantic" || id === "hybrid"),
      title: id === "auto" ? "Keywords and meaning together when every document is prepared for it, otherwise keywords" : null,
      onclick: () => { memory.method = id; drawMethods(); run(); },
    }, label)));
  }

  async function run() {
    memory.query = field.value;
    if (!memory.query.trim()) return;
    pending?.abort();
    const mine = pending = new AbortController();
    try {
      memory.reply = await api.post("/api/search", { query: memory.query, method: memory.method, document_ids: scopeIds(scope.value) }, { signal: mine.signal });
      draw();
    } catch (error) {
      if (error.name !== "AbortError") results.replaceChildren(h("p", { class: "summary" }, error.message));
    }
  }

  function draw() {
    const reply = memory.reply;
    if (!reply) return;
    const count = reply.passages.length;
    const summary = count
      ? `${plural(count, "passage")} from ${plural(reply.searched, "document")}, ranked by ${NAMES[reply.method]}`
      : reply.searched ? "Nothing matches. Try other words, or search by meaning." : "There is no searchable document here yet.";
    results.replaceChildren(
      h("p", { class: "summary", role: "status" }, [summary, ...reply.notes].join(". ").replace(/\.\./g, ".")),
      ...reply.passages.map((item) => {
        const node = h("button", { class: "result", type: "button", onclick: () => {
          results.querySelector('[aria-current="true"]')?.removeAttribute("aria-current");
          node.setAttribute("aria-current", "true");
          reader.open(item.document_id, { spans: item.spans });
        } },
        h("div", { class: "where" }, h("strong", { class: "clip" }, item.document_name), h("span", { class: "num" }, pageLabel(item.pages))),
        item.heading ? h("div", { class: "section clip" }, item.heading) : null,
        h("p", { class: "quote" }, item.excerpt.map(([text, match]) => (match ? h("mark", {}, text) : text))));
        return node;
      }));
  }

  // The arrow keys move through the results.
  results.addEventListener("keydown", (event) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    const all = [...results.querySelectorAll(".result")];
    const next = all[all.indexOf(document.activeElement) + step];
    if (step && next) { event.preventDefault(); next.focus(); next.click(); }
  });

  const stop = onChange(() => {
    drawMethods();
    if (document.activeElement !== scope) scopeOptions(scope, memory.scope);
    if (forgetDeleted()) results.replaceChildren();
  });
  drawMethods();
  scopeOptions(scope, memory.scope);
  forgetDeleted();
  draw();
  field.focus();
  field.select();
  return () => { stop(); pending?.abort(); };
}

