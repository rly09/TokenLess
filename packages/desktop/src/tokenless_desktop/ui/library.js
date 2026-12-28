import { api } from "./api.js";
import { ask, button, fileSize, h, icon, iconButton, mark, menu, plural } from "./dom.js";
import { cover } from "./covers.js";
import * as reader from "./reader.js";
import { act, documentById, onChange, state } from "./store.js";

export function libraryView(root, app, { collection = null }) {
  const selected = new Set();
  const rows = new Map(); // id -> { text, node }
  let filter = "";

  const heading = h("h1", { class: "clip" });
  const more = iconButton("more", "Collection options", () => app.collectionMenu(more, group()));
  const tools = h("div", { class: "tools" });
  const field = h("input", {
    class: "field", type: "search", id: "library-filter", placeholder: "Filter by name", "aria-label": "Filter by name",
    oninput: () => { filter = field.value.trim().toLowerCase(); draw(); },
  });
  const all = h("input", { type: "checkbox", id: "select-all", "aria-label": "Select all documents", onchange: () => {
    for (const item of visible()) all.checked ? selected.add(item.id) : selected.delete(item.id);
    draw();
  } });
  const body = h("tbody");
  const table = h("div", { class: "body" }, h("table", {},
    h("thead", {}, h("tr", {},
      h("th", { class: "c-check" }, all), h("th", {}, "Name"), h("th", { class: "c-pages end" }, "Pages"),
      h("th", { class: "c-size end" }, "Size"), h("th", { class: "c-status" }, "Status"), h("th", { class: "c-more" }))),
    body));
  const empty = h("div", { class: "whole" });
  const shelf = h("nav", { class: "shelf", "aria-label": "Collections" });
  root.append(h("div", { class: "library" }, shelf, h("div", { class: "documents" },
    h("div", { class: "head" }, heading, collection ? more : null,
      button([icon("plus"), "Add PDFs"], app.chooseFiles, { class: "button primary" })), tools, table, empty)));

  const group = () => state.collections.find((item) => item.id === collection);
  const inScope = () => state.documents.filter((item) => !collection || item.collections.includes(collection));
  const visible = () => inScope().filter((item) => item.name.toLowerCase().includes(filter));

  let drawnShelf = "";
  function drawShelf() {
    const text = JSON.stringify([state.documents.length, state.collections]);
    if (text === drawnShelf) return; // keep the focus while something else changes
    drawnShelf = text;
    const focused = shelf.contains(document.activeElement) ? document.activeElement.dataset.key : null;
    const entry = (id, name, count, iconName) => h("button", {
      type: "button", "data-key": id ?? "all", "aria-current": id === collection ? "page" : null, onclick: () => app.show("library", { collection: id }),
    }, icon(iconName), h("span", { class: "clip" }, name), h("span", { class: "num" }, count));
    shelf.replaceChildren(entry(null, "All documents", state.documents.length, "library"),
      ...state.collections.map((item) => {
        const node = entry(item.id, item.name, item.document_count, "folder");
        node.addEventListener("contextmenu", (event) => { event.preventDefault(); app.collectionMenu(node, item); });
        return node;
      }),
      h("button", { type: "button", class: "add", "data-key": "new", onclick: app.newCollection }, icon("plus"), h("span", { class: "clip" }, "New collection")));
    if (focused) [...shelf.children].find((node) => node.dataset.key === focused)?.focus();
  }

  function draw() {
    drawShelf();
    const scope = inScope();
    const shown = visible();
    for (const id of [...selected]) if (!scope.some((item) => item.id === id)) selected.delete(id);
    heading.textContent = collection ? group()?.name ?? "" : "Library";
    all.checked = shown.length > 0 && shown.every((item) => selected.has(item.id));
    all.indeterminate = !all.checked && shown.some((item) => selected.has(item.id));
    table.hidden = !shown.length;
    tools.hidden = !scope.length;
    empty.hidden = Boolean(shown.length);
    drawTools(scope.length);
    drawRows(shown);
    if (!shown.length) empty.replaceChildren(emptyState(scope.length));
  }

  function emptyState(hasDocuments) {
    if (hasDocuments) return h("div", { class: "empty" }, h("h2", {}, "No document has this name"),
      h("p", {}, `Nothing in this list contains “${field.value.trim()}”.`),
      button("Clear filter", () => { field.value = filter = ""; draw(); field.focus(); }));
    return h("div", { class: "empty" }, collection ? null : mark(),
      h("h2", {}, collection ? "This collection is empty" : "Start with a PDF"),
      h("p", {}, collection
        ? "Drop PDFs here, or add documents from the library with their ⋯ menu."
        : "Drop files anywhere in this window. Pannier keeps a private copy, reads it here and makes every page searchable. The original is not changed."),
      button("Choose PDFs", app.chooseFiles, { class: "button primary" }));
  }

  function drawTools(total) {
    const mode = selected.size ? `selected ${selected.size}` : `all ${total}`;
    if (tools.dataset.mode === mode) return;
    tools.dataset.mode = mode;
    tools.classList.toggle("selected", selected.size > 0);
    if (!selected.size) {
      const focused = document.activeElement === field;
      tools.replaceChildren(field, h("span", { class: "faint num" }, plural(total, "document")));
      if (focused) field.focus();
      return;
    }
    const ids = [...selected];
    tools.replaceChildren(h("strong", { class: "num" }, `${selected.size} selected`), h("span", { class: "grow" }),
      button("Ask about these", () => app.show("workspace", { documents: ids }), { class: "button primary" }),
      button("Collections", (event) => collectionsMenu(event.currentTarget, ids)),
      button("Delete…", () => remove(ids)));
  }

  function drawRows(items) {
    for (const item of items) {
      const names = collectionNames(item);
      const text = JSON.stringify([item, names, selected.has(item.id), reader.openId() === item.id]);
      const known = rows.get(item.id);
      if (known?.text === text) continue;
      const node = row(item, names);
      if (known?.node.isConnected) {
        const focused = known.node.contains(document.activeElement) ? document.activeElement.dataset.part : null;
        known.node.replaceWith(node);
        if (focused) node.querySelector(`[data-part="${focused}"]`)?.focus();
      }
      rows.set(item.id, { text, node });
    }
    const nodes = items.map((item) => rows.get(item.id).node);
    if (nodes.length !== body.children.length || nodes.some((node, at) => body.children[at] !== node)) body.replaceChildren(...nodes);
  }

  const collectionNames = (item) => item.collections.map((id) => state.collections.find((found) => found.id === id)?.name).filter(Boolean);

  function row(item, names) {
    return h("tr", { class: reader.openId() === item.id ? "open" : null, onclick: (event) => rowClick(event, item) },
      h("td", { class: "c-check" }, h("input", {
        type: "checkbox", checked: selected.has(item.id), "aria-label": `Select ${item.name}`, "data-part": "check",
        onchange: (event) => { event.target.checked ? selected.add(item.id) : selected.delete(item.id); draw(); },
      })),
      h("td", {}, h("div", { class: "document" }, cover(item), h("div", {}, h("button", { class: "title clip", type: "button", title: item.name, "data-part": "name", onclick: () => reader.open(item.id) }, item.name),
        names.length ? h("div", { class: "sub clip" }, names.join(", ")) : null))),
      h("td", { class: "c-pages end num" }, item.page_count?.toLocaleString() ?? "–"),
      h("td", { class: "c-size end num quiet" }, fileSize(item.size_bytes)),
      h("td", { class: "c-status" }, status(item)),
      h("td", { class: "c-more end" }, iconButton("more", `Options for ${item.name}`, (event) => documentMenu(event.currentTarget, item), { "data-part": "more" })));
  }

  // The whole row can be clicked. The keyboard has the buttons in it.
  function rowClick(event, item) {
    if (event.target.closest("button, input") || !getSelection().isCollapsed) return;
    const check = event.target.closest(".c-check");
    if (check) check.firstChild.click();
    else reader.open(item.id);
  }

  function documentMenu(anchor, item) {
    menu(anchor, [
      { label: "Open", run: () => reader.open(item.id) },
      { label: "Ask about this document", run: () => app.show("workspace", { documents: [item.id] }) },
      { label: "Rename…", run: async () => {
        const name = await ask({ title: "Rename document", action: "Rename", value: item.name });
        if (name) await act(() => api.patch(`/api/documents/${item.id}`, { name }));
      } },
      { label: "Collections…", run: () => collectionsMenu(anchor, [item.id]) },
      "-",
      { label: "Delete…", run: () => remove([item.id]) },
    ]);
  }

  function collectionsMenu(anchor, ids) {
    const items = ids.map(documentById).filter(Boolean);
    menu(anchor, [
      ...(state.collections.length ? [] : ["There are no collections yet."]),
      ...state.collections.map((group) => {
        const checked = items.every((item) => item.collections.includes(group.id));
        return { label: group.name, checked, run: () => act(async () => {
          for (const id of ids) await api.post(`/api/collections/${group.id}/members`, { document_id: id, member: !checked });
        }) };
      }),
      "-",
      { label: "New collection…", run: async () => {
        const name = await ask({ title: "New collection", action: "Create", value: "" });
        if (name) await act(async () => {
          const made = await api.post("/api/collections", { name });
          for (const id of ids) await api.post(`/api/collections/${made.id}/members`, { document_id: id, member: true });
        });
      } },
    ]);
  }

  async function remove(ids) {
    const title = ids.length === 1 ? `Delete “${documentById(ids[0])?.name}”?` : `Delete ${ids.length} documents?`;
    const text = "This removes Pannier’s copy, its index, and the evidence and answers that came from it. Your original file is not touched.";
    if (!await ask({ title, text, action: "Delete" })) return;
    if (ids.includes(reader.openId())) reader.close();
    await act(async () => { for (const id of ids) await api.delete(`/api/documents/${id}`); });
  }

  const stops = [onChange(draw), reader.onOpenChange(draw)];
  draw();
  return () => stops.forEach((stop) => stop());
}

function status(item) {
  if (item.state === "queued") return h("span", { class: "faint" }, "Waiting");
  if (item.state === "indexing") return [h("span", {}, "Reading pages"), h("div", { class: "meter busy" }, h("i"))];
  if (item.state === "failed") {
    return h("div", { class: "failed" }, icon("alert", 14), h("span", {}, item.error_message),
      h("button", { class: "link", type: "button", onclick: () => act(() => api.post(`/api/documents/${item.id}/retry`)) }, "Retry"));
  }
  const scans = item.pages_without_text.length;
  const parts = ["Searchable"];
  if (scans) parts.push(h("div", { class: "sub" }, `${plural(scans, "page")} without text (scans)`));
  if (item.activity?.stage === "embedding") {
    const { done, total } = item.activity;
    parts[0] = "Searchable by keyword";
    parts.push(h("div", { class: "sub num" }, `Preparing meaning: ${Math.round((100 * done) / total)}%`),
      h("div", { class: "meter" }, h("i", { style: { width: `${(100 * done) / total}%` } })));
  } else if (item.activity?.stage === "embedding_failed") {
    parts[0] = "Searchable by keyword";
    parts.push(h("div", { class: "failed sub" }, h("span", {}, "Preparing meaning failed"),
      h("button", { class: "link", type: "button", onclick: () => act(() => api.post(`/api/documents/${item.id}/retry`)) }, "Retry")));
  } else if (!item.semantic) parts[0] = "Searchable by keyword";
  return h("div", { class: "quiet" }, parts);
}
