/** Builds elements. Text is always set as text, so nothing in a pack can become markup. */

type Child = Node | string | null | false | undefined;
type Properties = Record<string, string | number | boolean | null | ((event: Event) => void)>;

export function h<Tag extends keyof HTMLElementTagNameMap>(
  tag: Tag,
  properties: Properties = {},
  ...children: Child[]
): HTMLElementTagNameMap[Tag] {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(properties)) {
    if (typeof value === "function") element.addEventListener(name, value);
    else if (value === true) element.setAttribute(name, "");
    else if (value !== null && value !== false) element.setAttribute(name, String(value));
  }
  element.append(
    ...children.filter((child) => child !== null && child !== false && child !== undefined),
  );
  return element;
}

export function byId(id: string): HTMLElement {
  const found = document.getElementById(id);
  if (!found) throw new Error(`The page has no #${id}.`);
  return found;
}

export const number = (value: number): string => value.toLocaleString("en-US");

export const plural = (count: number, one: string, many = `${one}s`): string =>
  `${number(count)} ${count === 1 ? one : many}`;

export function day(time: string): string {
  return new Date(time).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

const LONG = 480;

/** Long texts are shown in part, with a button for the rest. */
export function longText(text: string, className: string): HTMLElement {
  const lines = text.split("\n", 11);
  let start = lines.length > 10 ? lines.slice(0, 8).join("\n") : text;
  if (start.length > LONG)
    start = start
      .slice(0, LONG)
      .toWellFormed()
      .replace(/\ufffd$/, "");
  const shown = h("div", { class: className }, start);
  if (start.length === text.length) return shown;
  shown.append("…");
  const more = h("button", { type: "button", class: "link" }, "Show all");
  more.addEventListener("click", () => {
    shown.textContent = text;
    more.remove();
  });
  return h("div", {}, shown, more);
}
