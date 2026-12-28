import { api } from "./api.js";
import { button, h, icon, pageLabel, plural, segments } from "./dom.js";
import * as reader from "./reader.js";
import { onChange, state } from "./store.js";

const METHODS = [["auto", "Best", "Keywords and meaning together when every document is prepared for it, otherwise keywords"], ["bm25", "Keywords"], ["semantic", "Meaning"], ["hybrid", "Both"]];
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

export function searchView(root, app) {
  let pending = null;
  const field = h("input", { type: "search", id: "search-field", "aria-label": "Search your documents", placeholder: "Search with words, a question or an “exact phrase”", value: memory.query, maxlength: "2000", autocomplete: "off" });
  const scope = h("select", { id: "search-scope", "aria-label": "Where to search", onchange: () => { memory.scope = scope.value; run(); } });
  const methods = segments("How to search", METHODS, (id) => { memory.method = id; drawMethods(); run(); });
  const summary = h("p", { class: "summary", role: "status", hidden: true });
  const results = h("div", { class: "results" });
  root.classList.add("searching");
  root.append(
    h("div", { class: "head" }, h("h1", {}, "Search")),
    h("div", { class: "body" }, h("div", { class: "column" },
      h("form", { class: "searchbox", onsubmit: (event) => { event.preventDefault(); run(); } }, icon("search"), field, h("button", { class: "button primary", type: "submit" }, "Search")),
      h("div", { class: "options" }, methods.node, scope), summary, results)));

  function drawMethods() {
    methods.update(memory.method, state.semantic_problem ? ["semantic", "hybrid"] : []);
  }

  function say(text) {
    summary.textContent = text;
    summary.hidden = !text;
  }

  // Before the first search.
  function welcome() {
    say("");
    results.replaceChildren(state.documents.length
      ? h("div", { class: "empty" }, h("h2", {}, "Find a passage"),
        h("p", {}, "Results quote your documents and open at the page. Move through them with the arrow keys."))
      : h("div", { class: "empty" }, h("h2", {}, "Nothing to search yet"),
        h("p", {}, "Add a PDF, and its text can be searched here."), button("Add PDFs", app.chooseFiles, { class: "button primary" })));
  }

  async function run() {
    memory.query = field.value;
    if (!memory.query.trim()) return;
    pending?.abort();
    const mine = pending = new AbortController();
    results.setAttribute("aria-busy", "true");
    const slow = setTimeout(() => say("Searching…"), 300);
    try {
      memory.reply = await api.post("/api/search", { query: memory.query, method: memory.method, document_ids: scopeIds(scope.value) }, { signal: mine.signal });
      draw();
    } catch (error) {
      if (error.name !== "AbortError") { say(error.message); results.replaceChildren(); }
    } finally {
      clearTimeout(slow);
      if (pending === mine) results.removeAttribute("aria-busy");
    }
  }

  function draw() {
    const reply = memory.reply;
    if (!reply) return welcome();
    const count = reply.passages.length;
    const byMeaning = reply.method === "bm25" && !state.semantic_problem;
    const text = count
      ? `${plural(count, "passage")} from ${plural(reply.searched, "document")}, ranked by ${NAMES[reply.method]}`
      : reply.searched ? `Nothing matches. Try other words${byMeaning ? ", or search by meaning" : ""}.` : "There is no searchable document here yet.";
    say([text, ...reply.notes].join(". ").replace(/\.\./g, "."));
    results.replaceChildren(
      ...reply.passages.map((item) => {
        const node = h("button", { class: "result", type: "button", onclick: () => {
          results.querySelector('[aria-current="true"]')?.removeAttribute("aria-current");
          node.setAttribute("aria-current", "true");
          reader.open(item.document_id, { spans: item.spans });
        } },
        h("span", { class: "tag num" }, pageLabel(item.pages)),
        h("div", {}, h("div", { class: "where" }, h("strong", { class: "clip" }, item.document_name)),
          item.heading ? h("div", { class: "section clip" }, item.heading) : null,
          h("p", { class: "quote" }, item.excerpt.map(([text, match]) => (match ? h("mark", {}, text) : text)))));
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
    if (forgetDeleted() || (!memory.reply && !pending)) welcome();
  });
  drawMethods();
  scopeOptions(scope, memory.scope);
  forgetDeleted();
  draw();
  field.focus();
  field.select();
  return () => { stop(); pending?.abort(); };
}

