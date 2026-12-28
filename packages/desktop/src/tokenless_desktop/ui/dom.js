// Small helpers to build the interface. Text is always set as text, never as markup.

const ICONS = {
  library: "M1.8 2.8h12.4M3.6 2.8v9.7h3.2V2.8M9.2 2.8v9.7h1.2a2.4 2.4 0 0 0 2.4-2.4V2.8",
  search: "M7 2.5a4.5 4.5 0 1 1 0 9 4.5 4.5 0 0 1 0-9M10.3 10.3l3.4 3.4",
  workspace: "M2.3 2.8h11.4v5.6a3 3 0 0 1-3 3H7l-2.9 2.5v-2.5H2.3z",
  folder: "M2.5 3.2h11M3.4 6h9.2v3.6a3.4 3.4 0 0 1-3.4 3.4H3.4z",
  file: "M3.7 2.3h5.6l3 3v5.4a3 3 0 0 1-3 3H3.7zM9.3 2.3v3h3",
  settings: "M2.5 5h6M11.5 5h2M10 3.5v3M2.5 11h2M7.5 11h6M6 9.5v3",
  plus: "M8 3v10M3 8h10",
  minus: "M3 8h10",
  more: "M3.5 8h.01M8 8h.01M12.5 8h.01",
  close: "M4 4l8 8M12 4l-8 8",
  check: "M3.5 8.5l3 3 6-7",
  lock: "M4 7.5h8v5.5H4zM5.8 7.5V5.2a2.2 2.2 0 0 1 4.4 0v2.3",
  up: "M4 10l4-4 4 4",
  down: "M4 6l4 4 4-4",
  expand: "M9.5 2.5h4v4M13.5 2.5L9 7M6.5 13.5h-4v-4M2.5 13.5L7 9",
  collapse: "M13 7H9V3M9 7l4.5-4.5M3 9h4v4M7 9l-4.5 4.5",
  width: "M2.5 3v10M13.5 3v10M5 8h6M6.5 6L4.7 8l1.8 2M9.5 6l1.8 2-1.8 2",
  alert: "M8 2.8l5.7 10H2.3zM8 6.6v2.8M8 11.1h.01",
  copy: "M5.5 5.5h7.5V13H5.5zM3 10.5V3h7.5",
};

export function h(tag, props, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (name === "style") for (const [key, item] of Object.entries(value)) node.style.setProperty(key, item);
    else if (name in node && typeof value !== "string") node[name] = value;
    else if (name === "value") node.value = value;
    else node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...children.flat(Infinity).filter((item) => item !== null && item !== undefined && item !== false));
  return node;
}

export function icon(name, size = 16) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  for (const [key, value] of Object.entries({
    viewBox: "0 0 16 16", width: size, height: size, fill: "none", stroke: "currentColor",
    "stroke-width": name === "more" ? 2.4 : 1.6, "stroke-linecap": "square", "stroke-linejoin": "miter", "aria-hidden": "true",
  })) svg.setAttribute(key, value);
  path.setAttribute("d", ICONS[name]);
  svg.append(path);
  return svg;
}

// The identity is drawn once, in pannier.svg (made by scripts/build_brand.py).
function brand(name, width, height, props) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  for (const [key, value] of Object.entries({ class: name, width, height, ...props })) svg.setAttribute(key, value);
  use.setAttribute("href", `pannier.svg#${name}`);
  svg.append(use);
  return svg;
}

const LOGO = 77.23 / 16; // its width for each pixel of height
export const logo = (height = 22) => brand("logo", height * LOGO, height, { role: "img", "aria-label": "Pannier" });
export const mark = () => brand("mark", 80, 80, { "aria-hidden": "true" });

export const iconButton = (name, label, onclick, props = {}) =>
  h("button", { class: "icon", type: "button", "aria-label": label, title: label, onclick, ...props }, icon(name));

export const button = (label, onclick, props = {}) =>
  h("button", { class: "button", type: "button", onclick, ...props }, label);

export function toast(message) {
  const node = h("div", { class: "toast" }, h("span", {}, message),
    iconButton("close", "Dismiss", () => node.remove()));
  document.getElementById("toasts").append(node);
  const time = 4000 + 45 * message.length;
  const end = () => (node.matches(":hover, :focus-within") ? setTimeout(end, 1000) : node.remove());
  setTimeout(end, time);
}

// A choice of one of a few. The buttons stay when the choice changes, and so does the focus.
export function segments(label, options, choose) {
  const buttons = options.map(([id, text, title]) => h("button", { type: "button", title, onclick: () => choose(id) }, text));
  const node = h("div", { class: "segments", role: "group", "aria-label": label }, buttons);
  const update = (chosen, disabled = []) => options.forEach(([id], at) => {
    buttons[at].setAttribute("aria-pressed", String(id === chosen));
    buttons[at].disabled = disabled.includes(id);
  });
  return { node, update };
}

export async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
  } catch { // some web views allow only this older way
    const area = h("textarea", { style: { position: "fixed", opacity: "0" } });
    area.value = text;
    document.body.append(area);
    area.select();
    const done = document.execCommand("copy");
    area.remove();
    if (!done) throw new Error("The text could not be copied.");
  }
}

let closeMenu = () => {};

export function menu(anchor, entries) {
  closeMenu();
  const node = h("div", { class: "menu", role: "menu" }, entries.map((entry) => {
    if (entry === "-") return h("hr");
    if (typeof entry === "string") return h("p", {}, entry);
    const checked = entry.checked === undefined ? null : h("span", { class: "tick" }, entry.checked ? icon("check", 14) : null);
    return h("button", {
      type: "button", role: checked ? "menuitemcheckbox" : "menuitem",
      "aria-checked": checked ? String(entry.checked) : null,
      onclick: () => { closeMenu(); anchor.focus(); entry.run(); },
    }, checked, h("span", { class: "clip" }, entry.label));
  }));
  document.body.append(node);
  const box = anchor.getBoundingClientRect();
  const left = Math.min(box.left, innerWidth - node.offsetWidth - 10);
  const below = box.bottom + 5 + node.offsetHeight < innerHeight;
  node.style.left = `${Math.max(10, left)}px`;
  node.style.top = `${below ? box.bottom + 5 : Math.max(10, box.top - node.offsetHeight - 5)}px`;
  anchor.setAttribute("aria-expanded", "true");
  const items = [...node.querySelectorAll("button")];
  items[0]?.focus();
  const outside = (event) => { if (!node.contains(event.target)) closeMenu(); };
  const keys = (event) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) {
      event.preventDefault();
      items[(items.indexOf(document.activeElement) + step + items.length) % items.length]?.focus();
    } else if (event.key === "Escape" || event.key === "Tab") {
      event.preventDefault();
      event.stopPropagation();
      closeMenu();
      anchor.focus();
    }
  };
  closeMenu = () => {
    node.remove();
    anchor.removeAttribute("aria-expanded");
    document.removeEventListener("pointerdown", outside, true);
    document.removeEventListener("keydown", keys, true);
    closeMenu = () => {};
  };
  document.addEventListener("pointerdown", outside, true);
  document.addEventListener("keydown", keys, true);
}

// Resolves to the text of the field, to true without a field, or to null if cancelled.
export function ask({ title, text, action, value }) {
  return new Promise((resolve) => {
    const field = value === undefined ? null
      : h("input", { class: "field", id: "dialog-field", "aria-label": title, value, maxlength: "200", required: true });
    let result = null;
    const form = h("form", {
      onsubmit: (event) => {
        event.preventDefault();
        result = field ? field.value.trim() : true;
        if (result) dialog.close();
      },
    }, h("h2", {}, title), text ? h("p", {}, text) : null, field,
    h("div", { class: "row" },
      button("Cancel", () => dialog.close()),
      h("button", { class: "button primary", type: "submit" }, action)));
    const dialog = h("dialog", { "aria-label": title, onclose: () => { dialog.remove(); resolve(result); } }, form);
    document.body.append(dialog);
    dialog.showModal();
    if (field) { field.focus(); field.select(); }
  });
}

export const plural = (count, word) => `${count.toLocaleString()} ${word}${count === 1 ? "" : "s"}`;

export function pageLabel(pages) {
  if (!pages.length) return "";
  const last = pages[pages.length - 1];
  return pages.length === 1 ? `p. ${pages[0]}` : `pp. ${pages[0]}–${last}`;
}

export function fileSize(bytes) {
  if (bytes < 1e6) return `${Math.ceil(bytes / 1e3).toLocaleString()} KB`;
  return `${(bytes / 1e6).toFixed(bytes < 1e7 ? 1 : 0)} MB`;
}
