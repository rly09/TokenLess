import type { Item, PackView, Selection } from "../service.ts";
import type { App, View } from "./app.ts";
import { day, h, longText, number, plural } from "./dom.ts";
import { BUDGET, isBudget } from "./settings.ts";

export const keyOf = (item: { type: string; id: string }): string => `${item.type}:${item.id}`;

export function selectionOf(app: App, opened: PackView): Selection {
  const chosen = app.chosen(opened);
  const items = opened.groups.flatMap((group) => group.items);
  const wanted = items.filter((item) => item.required || chosen.has(keyOf(item)));
  const ids = (type: Item["type"]) =>
    wanted.filter((item) => item.type === type).map((item) => item.id);
  return {
    pack: opened.pack.pack,
    revision: opened.pack.revision,
    entries: ids("entry"),
    evidence: ids("evidence"),
    budget: app.budget,
  };
}

export async function showPack(app: App, name: string, itemKey: string | null): Promise<View> {
  const opened = await app.service.get(name);
  const { pack } = opened;
  const chosen = app.chosen(opened);
  const foot = footer(app, opened);
  const updates: (() => void)[] = [];
  const changed = () => {
    for (const update of updates) update();
    foot.refresh();
  };

  const groups = opened.groups.map(({ title, items }) => {
    const boxes = items.map((item) => boxOf(item, chosen, changed));
    const rows = items.map((item, n) => itemRow(item, boxes[n] as HTMLInputElement));
    const head = h("div", { class: "group" }, h("h2", {}, title));
    const free = items.flatMap((item, n) => (item.required ? [] : [{ key: keyOf(item), n }]));
    if (free.length === 0) {
      head.append(h("span", { class: "faint" }, "Always included"));
      return h("section", {}, head, ...rows);
    }
    const every = h("button", { type: "button", class: "link" });
    const allChosen = () => free.every(({ key }) => chosen.has(key));
    const update = () => {
      every.textContent = allChosen() ? "Select none" : "Select all";
      every.setAttribute("aria-label", `${every.textContent}: ${title}`);
    };
    every.addEventListener("click", () => {
      const add = !allChosen();
      for (const { key, n } of free) {
        if (add) chosen.add(key);
        else chosen.delete(key);
        (boxes[n] as HTMLInputElement).checked = add;
      }
      changed();
    });
    update();
    updates.push(update);
    head.append(every);
    return h("section", {}, head, ...rows);
  });

  await foot.update();
  return {
    step: "Choose",
    view: [
      h(
        "header",
        { class: "head" },
        h("h1", {}, pack.title),
        h("p", { class: "faint" }, `Revision ${number(pack.revision)}, ${day(pack.updated_at)}`),
      ),
      ...groups,
      ...superseded(opened.superseded),
    ],
    foot: foot.nodes,
    after: () => reveal(itemKey),
  };
}

/** Bring an entry that was found into view. */
function reveal(itemKey: string | null): void {
  const target = itemKey === null ? null : document.getElementById(`item-${itemKey}`);
  if (!target) return;
  target.closest("details")?.setAttribute("open", "");
  target.classList.add("found");
  target.scrollIntoView({ block: "center" });
  target.querySelector<HTMLElement>("input:not(:disabled)")?.focus({ preventScroll: true });
}

function boxOf(item: Item, chosen: Set<string>, changed: () => void): HTMLInputElement {
  const key = keyOf(item);
  const box = h("input", { type: "checkbox", disabled: item.required });
  box.checked = item.required || chosen.has(key);
  box.setAttribute("aria-labelledby", `text-${key}`);
  box.addEventListener("change", () => {
    if (box.checked) chosen.add(key);
    else chosen.delete(key);
    changed();
  });
  return box;
}

function itemRow(item: Item, box: HTMLInputElement): HTMLElement {
  const label = h("div", { class: "text", id: `text-${keyOf(item)}` }, ...content(item));
  // The whole row can be clicked, but not while the user selects text or presses a button in it.
  label.addEventListener("click", (event) => {
    const inButton = (event.target as Element).closest("button");
    if (!item.required && !inButton && getSelection()?.isCollapsed) box.click();
  });
  return h("div", { class: "item", id: `item-${keyOf(item)}` }, box, label);
}

function content(item: Item): HTMLElement[] {
  const parts = [longText(item.text, item.style)];
  if (item.path) parts.unshift(h("div", { class: "faint" }, item.path));
  if (item.reason) parts.push(longText(`Reason: ${item.reason}`, "words quiet"));
  if (item.notes.length > 0) parts.push(h("div", { class: "faint" }, item.notes.join(", ")));
  return parts;
}

function superseded(items: Item[]): HTMLElement[] {
  if (items.length === 0) return [];
  const count = plural(items.length, "superseded entry", "superseded entries");
  return [
    h(
      "details",
      {},
      h("summary", {}, `${count}, never included`),
      ...items.map((item) =>
        h(
          "div",
          { class: "item old", id: `item-${keyOf(item)}` },
          h("div", { class: "text" }, ...content(item)),
        ),
      ),
    ),
  ];
}

function footer(app: App, opened: PackView) {
  const size = h("p", { class: "size", role: "status" });
  const meter = h("i", {});
  const bar = h("div", { class: "meter", "aria-hidden": "true" }, meter);
  const field = h("input", {
    type: "number",
    class: "field budget",
    id: "budget",
    min: BUDGET.least,
    max: BUDGET.most,
    step: 100,
  });
  field.value = String(app.budget);
  const next = h(
    "button",
    { type: "button", class: "button primary", click: () => void app.preview(opened) },
    "Preview",
  );
  let turn = 0;
  const update = async () => {
    const mine = ++turn;
    const valid = isBudget(field.valueAsNumber);
    field.setAttribute("aria-invalid", String(!valid));
    if (!valid) {
      size.textContent = `Enter a budget from ${number(BUDGET.least)} to ${number(BUDGET.most)} tokens.`;
      next.disabled = true;
      return;
    }
    const selection = selectionOf(app, opened);
    if (selection.entries.length + selection.evidence.length === 0) {
      size.textContent = "Nothing is selected.";
      meter.style.width = "0";
      next.disabled = true;
      return;
    }
    const found = await app.service.prepare(selection, false);
    if (mine !== turn) return;
    const needed = `about ${number(found.budget_needed)} tokens`;
    if (found.status === "ok") size.textContent = `Needs ${needed}`;
    else if (found.status === "partial") {
      size.textContent = `Your selection needs ${needed}. ${plural(found.left_out, "part")} will be left out.`;
    } else {
      size.textContent = `What is always included needs ${needed}. Raise the budget.`;
    }
    meter.style.width = `${Math.min(100, (100 * found.budget_needed) / app.budget)}%`;
    bar.classList.toggle("over", found.budget_needed > app.budget);
    next.disabled = found.status === "budget_insufficient";
  };
  const refresh = () => void update().catch((error) => app.failed(error, opened.pack.pack));
  field.addEventListener("input", () => {
    if (isBudget(field.valueAsNumber)) app.setBudget(field.valueAsNumber);
    refresh();
  });
  return {
    update,
    refresh,
    nodes: [
      bar,
      size,
      h("div", { class: "actions" }, h("label", { for: "budget" }, "Budget"), field, next),
    ],
  };
}
