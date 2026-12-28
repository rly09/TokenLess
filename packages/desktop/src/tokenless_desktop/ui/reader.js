// The reader: every page has its place at once, and only the pages near the view are drawn.

import { api } from "./api.js";
import { h, iconButton, toast } from "./dom.js";
import { documentById, onChange } from "./store.js";

const CSS_PER_POINT = 96 / 72;
const MAX_FIT = 920; // a page that fits a wide window would be too large to read
const ZOOMS = [0.5, 0.67, 0.8, 1, 1.25, 1.5, 2, 2.5, 3, 4];
const NEAR = "900px 0px";

const root = document.getElementById("reader");
const measure = document.createElement("canvas").getContext("2d");
const openListeners = new Set();
const readingPlaces = new Map(); // document -> page and share of it, for this session
let doc = null;
let opener = null; // what had the focus when the document was opened

export const openId = () => doc?.id ?? null;
export const onOpenChange = (listener) => { openListeners.add(listener); return () => openListeners.delete(listener); };

export function setWide(wide) {
  document.body.classList.toggle("wide", wide && Boolean(doc));
  document.body.classList.toggle("split", !wide && Boolean(doc));
  if (doc) { doc.drawBar(); doc.fit(); }
}

export function close() {
  if (!doc) return;
  const inside = root.contains(document.activeElement) || document.activeElement === document.body;
  doc.leave();
  doc = null;
  root.hidden = true;
  root.replaceChildren();
  document.body.classList.remove("split", "wide");
  if (inside) (opener?.isConnected ? opener : document.getElementById("view")).focus();
  openListeners.forEach((listener) => listener());
}

export async function open(id, { spans = null } = {}) {
  if (doc?.id !== id) {
    doc?.leave();
    const next = doc = createReader(id);
    root.hidden = false;
    root.replaceChildren(...next.nodes);
    if (!document.body.classList.contains("wide")) document.body.classList.add("split");
    openListeners.forEach((listener) => listener());
    if (!root.contains(document.activeElement)) opener = document.activeElement;
    if (!document.getElementById("view").offsetWidth) next.focus(); // the list is covered
    next.load(!spans);
  }
  if (spans) await doc.showPassage(spans);
}

export function handleKey(event, command) {
  if (!doc) return;
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName);
  if (command && event.key.toLowerCase() === "f") { event.preventDefault(); doc.openFind(); }
  else if (command && (event.key === "=" || event.key === "+")) { event.preventDefault(); doc.zoomBy(1); }
  else if (command && event.key === "-") { event.preventDefault(); doc.zoomBy(-1); }
  else if (command && event.key === "0") { event.preventDefault(); doc.fitWidth(); }
  else if (event.key === "Escape" && !typing) doc.escape();
}

function createReader(id) {
  const scroller = h("div", { class: "pages", tabindex: "0", role: "document", "aria-label": "Pages" });
  const bar = h("div", { class: "bar" });
  const findBar = h("div", { class: "sub-bar", hidden: true });
  const passageBar = h("div", { class: "sub-bar marked", hidden: true });
  const number = h("input", { class: "field num", id: "page-number", inputmode: "numeric", "aria-label": "Page", onfocus: () => number.select(), onchange: () => {
    const wanted = Math.round(Number(number.value));
    if (wanted >= 1 && wanted <= pages.length) goTo(wanted);
    else number.value = current;
  } });
  const zoomLabel = h("button", { class: "zoom num", type: "button", title: "Fit to width", onclick: () => fitWidth() });
  let pages = []; // { node, width, height, drawn, text, hits }
  let zoom = null; // null: fit to width
  let current = 1;
  let passage = null; // { marks, order, at }
  let asked = 0; // number of the latest request for a passage
  let loading = null;
  let find = null; // { text, places: [[page, index]], at, pages: Map }
  let alive = true;
  let observer = null;

  // Pixels for each point. Fitted pages share one scale, set by the usual page width, so that a
  // few wide pages do not make all others small. Those are fitted on their own.
  const usualWidth = () => {
    const counts = new Map();
    for (const page of pages) counts.set(page.width, (counts.get(page.width) ?? 0) + 1);
    return [...counts].reduce((best, item) => (item[1] > best[1] ? item : best))[0];
  };
  let usual = 1;
  const scale = (page) => {
    if (zoom) return zoom * CSS_PER_POINT;
    const room = scroller.clientWidth - 48;
    const shared = Math.min(room, MAX_FIT) / usual;
    return page ? Math.min(shared, room / page.width) : shared;
  };

  function drawBar() {
    const wide = document.body.classList.contains("wide");
    const focused = [...bar.children].indexOf(document.activeElement);
    bar.replaceChildren(
      iconButton("close", "Close document", close),
      h("span", { class: "name clip", title: documentById(id)?.name }, documentById(id)?.name ?? ""),
      h("span", { class: "goto num" }, number, h("span", {}, `of ${pages.length || "–"}`)),
      iconButton("minus", "Zoom out", () => zoomBy(-1)), zoomLabel, iconButton("plus", "Zoom in", () => zoomBy(1)),
      iconButton("search", "Find in document", openFind, { "aria-pressed": String(!findBar.hidden) }),
      iconButton(wide ? "collapse" : "expand", wide ? "Show the list again" : "Use the whole window", () => setWide(!wide), { class: "icon widen" }));
    bar.children[focused]?.focus(); // the buttons are new
    number.value = current;
    if (pages.length) zoomLabel.textContent = `${Math.round((100 * scale()) / CSS_PER_POINT)}%`;
  }

  async function load(restore) {
    drawBar();
    let sizes;
    try {
      sizes = (await api.get(`/api/documents/${id}/layout`)).pages;
    } catch (error) {
      if (alive) scroller.replaceChildren(h("div", { class: "empty" }, h("h2", {}, "This PDF cannot be shown"), h("p", {}, error.message)));
      return;
    }
    if (!alive) return;
    pages = sizes.map(([width, height], index) => ({
      number: index + 1, width, height, drawn: 0, lines: null, node: h("div", { class: "page", role: "group", "aria-label": `Page ${index + 1}`, "data-page": index + 1 }),
    }));
    usual = usualWidth();
    resize();
    scroller.replaceChildren(...pages.map((page) => page.node));
    observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        const page = pages[entry.target.dataset.page - 1];
        page.near = entry.isIntersecting;
        page.near ? draw(page) : clear(page);
      }
    }, { root: scroller, rootMargin: NEAR });
    pages.forEach((page) => observer.observe(page.node));
    drawBar();
    const place = readingPlaces.get(id);
    if (restore && place) scrollToPlace(place);
  }

  function resize() {
    for (const page of pages) {
      const factor = scale(page);
      page.node.style.width = `${page.width * factor}px`;
      page.node.style.height = `${page.height * factor}px`;
    }
  }

  // Drawing

  async function draw(page) {
    const pixels = Math.round(page.width * scale(page) * Math.min(devicePixelRatio || 1, 3));
    if (page.drawn !== pixels) {
      page.drawn = pixels;
      const image = h("img", { alt: "", draggable: "false" });
      image.onload = () => {
        if (page.drawn !== pixels) return;
        page.node.querySelectorAll("img, .problem").forEach((old) => old.remove());
        page.node.prepend(image);
      };
      image.onerror = () => {
        if (page.drawn !== pixels) return;
        page.node.querySelector(".problem")?.remove();
        page.node.append(h("p", { class: "problem" }, "This page could not be drawn."));
      };
      image.src = `/api/documents/${id}/pages/${page.number}/image?width=${pixels}`;
    }
    drawText(page);
    drawHits(page);
  }

  function clear(page) {
    page.drawn = 0;
    page.node.replaceChildren();
  }

  // Invisible text over the picture, so that it can be selected, copied and read aloud.
  async function drawText(page) {
    if (!page.lines) {
      page.lines = api.get(`/api/documents/${id}/pages/${page.number}/text`).then((reply) => reply.lines).catch(() => []);
    }
    const lines = await page.lines;
    if (!page.near || !alive) return;
    const factor = scale(page);
    const [width, height] = [page.width * factor, page.height * factor];
    const layer = h("div", { class: "text" });
    for (const [text, x, y, w, tall] of lines) {
      const size = Math.max(1, tall * height * 0.86);
      measure.font = `${size}px Helvetica, Arial, sans-serif`;
      const natural = measure.measureText(text).width || 1;
      layer.append(h("span", { style: {
        left: `${x * width}px`, top: `${y * height}px`, "font-size": `${size}px`, transform: `scaleX(${(w * width) / natural})`,
      } }, text), "\n");
    }
    page.node.querySelector(".text")?.remove();
    page.node.append(layer);
  }

  const box = (name, [x, y, w, tall]) => h("div", { class: name, style: {
    left: `${100 * x}%`, top: `${100 * y}%`, width: `${100 * w}%`, height: `${100 * tall}%`,
  } });

  function drawHits(page) {
    page.node.querySelectorAll(".hit, .rule").forEach((old) => old.remove());
    const marks = passage?.marks[page.number] ?? [];
    page.node.append(...marks.map((rect) => box("hit passage", rect)));
    for (const group of columns(marks)) page.node.append(box("rule", [group.left - 0.012, group.top, 0, group.bottom - group.top]));
    page.node.querySelectorAll(".rule").forEach((rule) => rule.style.removeProperty("width"));
    const found = find?.pages.get(page.number) ?? [];
    const [activePage, activeIndex] = find?.places[find.at] ?? [];
    found.forEach((rects, index) => {
      const now = page.number === activePage && index === Math.min(activeIndex, found.length - 1);
      page.node.append(...rects.map((rect) => box(now ? "hit now" : "hit", rect)));
    });
  }

  // Places

  function goTo(pageNumber, share = 0, block = 0) {
    const page = pages[pageNumber - 1];
    if (!page) return;
    scroller.scrollTop = page.node.offsetTop - scroller.offsetTop + share * page.node.offsetHeight - (share ? scroller.clientHeight * 0.28 : 12) - block;
  }

  const scrollToPlace = ({ page, share }) => {
    const node = pages[page - 1]?.node;
    if (node) scroller.scrollTop = node.offsetTop - scroller.offsetTop + share * node.offsetHeight;
  };

  function place() {
    const top = scroller.scrollTop + scroller.offsetTop;
    const page = pages.find((item) => item.node.offsetTop + item.node.offsetHeight > top) ?? pages[pages.length - 1];
    return page ? { page: page.number, share: Math.max(0, (top - page.node.offsetTop) / page.node.offsetHeight) } : null;
  }

  scroller.addEventListener("scroll", () => {
    const middle = scroller.scrollTop + scroller.offsetTop + scroller.clientHeight * 0.4;
    const page = pages.find((item) => item.node.offsetTop + item.node.offsetHeight + 18 > middle);
    if (page && page.number !== current) {
      current = page.number;
      if (document.activeElement !== number) number.value = current;
    }
  }, { passive: true });

  // Zoom

  function setZoom(value) {
    if (!pages.length) return;
    const kept = place();
    zoom = value;
    resize();
    scrollToPlace(kept);
    pages.filter((page) => page.near).forEach(draw);
    drawBar();
  }
  const fitWidth = () => setZoom(null);
  const zoomBy = (direction) => {
    const now = scale() / CSS_PER_POINT;
    const next = direction > 0 ? ZOOMS.find((step) => step > now * 1.02) : ZOOMS.findLast((step) => step < now * 0.98);
    if (next) setZoom(next);
  };
  scroller.addEventListener("wheel", (event) => {
    if (!event.ctrlKey) return; // also a pinch on a trackpad
    event.preventDefault();
    if (pages.length) setZoom(Math.min(4, Math.max(0.4, (scale() / CSS_PER_POINT) * Math.exp(-event.deltaY / 200))));
  }, { passive: false });
  let settled = 0;
  let width = 0;
  const resizing = new ResizeObserver(() => {
    if (scroller.clientWidth === width) return;
    width = scroller.clientWidth;
    clearTimeout(settled);
    settled = setTimeout(() => { if (!zoom) setZoom(null); }, 60);
  });
  resizing.observe(scroller);

  // A passage from the search or the workspace

  async function showPassage(spans) {
    const mine = ++asked;
    await loading;
    if (!alive || mine !== asked || !pages.length) return;
    const first = spans[0]?.[0] ?? 1;
    let reply;
    try {
      reply = await api.post(`/api/documents/${id}/marks`, { spans });
    } catch (error) {
      if (!alive || mine !== asked) return;
      goTo(first);
      toast(error.message);
      return;
    }
    if (!alive || mine !== asked) return; // another passage was chosen meanwhile
    passage = { marks: reply.pages };
    const numbers = [...new Set(spans.map(([page]) => page))].sort((a, b) => a - b);
    const target = numbers.find((page) => reply.pages[page]?.length) ?? first;
    const tops = (reply.pages[target] ?? []).map((rect) => rect[1]);
    pages.filter((page) => page.near).forEach(drawHits);
    passageBar.replaceChildren(
      h("span", {}, numbers.length > 1 ? `Marked passage on pages ${numbers[0]} to ${numbers[numbers.length - 1]}` : `Marked passage on page ${target}`),
      reply.complete ? "" : h("span", { class: "faint" }, "Some of it could not be marked"),
      h("span", { class: "grow" }), iconButton("close", "Remove the marks", clearPassage));
    passageBar.hidden = false;
    goTo(target, tops.length ? Math.min(...tops) : 0);
  }

  function clearPassage() {
    asked += 1;
    passage = null;
    passageBar.hidden = true;
    pages.filter((page) => page.near).forEach(drawHits);
  }

  // Find

  const findField = h("input", { class: "field", id: "find-field", type: "search", "aria-label": "Find in document", placeholder: "Find in document", maxlength: "200", onkeydown: (event) => {
    if (event.key === "Enter") { event.preventDefault(); find?.text === findField.value ? step(event.shiftKey ? -1 : 1) : search(); }
    if (event.key === "Escape") { event.stopPropagation(); closeFind(); }
  }, oninput: () => { clearTimeout(typed); typed = setTimeout(search, 250); } });
  const findCount = h("span", { class: "num", role: "status" });
  let typed = 0;
  findBar.append(findField, findCount, h("span", { class: "grow" }), iconButton("up", "Previous", () => step(-1)), iconButton("down", "Next", () => step(1)), iconButton("close", "Close find", () => closeFind()));

  function openFind() {
    findBar.hidden = false;
    drawBar();
    findField.focus();
    findField.select();
  }

  function closeFind() {
    findBar.hidden = true;
    find = null;
    findCount.textContent = "";
    pages.filter((page) => page.near).forEach(drawHits);
    drawBar();
    scroller.focus({ preventScroll: true });
  }

  async function search() {
    clearTimeout(typed);
    const text = findField.value;
    if (!text.trim()) { find = null; findCount.textContent = ""; pages.filter((page) => page.near).forEach(drawHits); return; }
    try {
      const reply = await api.post(`/api/documents/${id}/find`, { text });
      if (!alive || findField.value !== text) return;
      const places = reply.pages.flatMap(([page, count]) => Array.from({ length: count }, (_, index) => [page, index]));
      const from = places.findIndex(([page]) => page >= current);
      find = { text, places, at: Math.max(0, from), pages: new Map() };
      if (places.length) await showFound();
      else { findCount.textContent = "Not found"; pages.filter((page) => page.near).forEach(drawHits); }
    } catch (error) { findCount.textContent = error.message; }
  }

  function step(direction) {
    if (!find?.places.length) return;
    find.at = (find.at + direction + find.places.length) % find.places.length;
    showFound();
  }

  async function showFound() {
    const mine = find;
    const [number, index] = mine.places[mine.at];
    findCount.textContent = `${(mine.at + 1).toLocaleString()} of ${mine.places.length.toLocaleString()}`;
    if (!mine.pages.has(number)) {
      const reply = await api.post(`/api/documents/${id}/pages/${number}/find`, { text: mine.text }).catch(() => ({ matches: [] }));
      mine.pages.set(number, reply.matches);
    }
    if (find !== mine || !alive) return;
    pages.filter((page) => page.near).forEach(drawHits);
    const matches = mine.pages.get(number);
    goTo(number, matches[Math.min(index, matches.length - 1)]?.[0]?.[1] ?? 0);
  }

  const stop = onChange(() => { if (documentById(id)) drawBar(); else close(); });

  return {
    id, nodes: [bar, findBar, passageBar, scroller], load: (restore) => { loading = load(restore); }, drawBar, showPassage, openFind, zoomBy, fitWidth,
    focus: () => scroller.focus({ preventScroll: true }),
    fit: () => { if (!zoom) setZoom(null); },
    escape: () => { if (!findBar.hidden) closeFind(); else if (passage) clearPassage(); },
    leave: () => {
      const kept = place();
      if (kept) readingPlaces.set(id, kept);
      alive = false;
      stop();
      observer?.disconnect();
      resizing.disconnect();
    },
  };
}

// Join marks that lie under each other, to draw one line beside each column.
function columns(rects) {
  const groups = [];
  for (const [x, y, w, tall] of rects) {
    const group = groups.find((item) => x < item.right && x + w > item.left && y - item.bottom < 0.05 && item.top - y < 0.05);
    if (group) Object.assign(group, { left: Math.min(group.left, x), right: Math.max(group.right, x + w), top: Math.min(group.top, y), bottom: Math.max(group.bottom, y + tall) });
    else groups.push({ left: x, right: x + w, top: y, bottom: y + tall });
  }
  return groups;
}
