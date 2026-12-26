import type { Caution, PackView } from "../service.ts";
import type { App, View } from "./app.ts";
import { h, number, plural } from "./dom.ts";
import { insertion } from "./insert.ts";
import { selectionOf } from "./pack.ts";

export async function showPreview(app: App, opened: PackView): Promise<View> {
  const { pack } = opened.pack;
  const prepared = await app.service.prepare(selectionOf(app, opened), true);
  const copy = h("button", { type: "button", class: "button" }, "Copy");
  const inserting = insertion(prepared.text);
  copy.disabled = prepared.text === "";
  const state = h("p", { class: "size", role: "status" });
  state.textContent = `${number(prepared.tokens)} tokens, ${prepared.count_type}`;
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(prepared.text);
      state.textContent = "Copied. What you paste goes to the provider of that AI tool.";
    } catch {
      state.textContent = "The browser refused to copy. Select the text and copy it by hand.";
    }
  });
  const missing = `${plural(prepared.left_out, "part")} of your selection did not fit into the budget. The text names what is missing.`;
  return {
    view: [
      h(
        "header",
        { class: "head" },
        h(
          "button",
          { type: "button", class: "back", click: () => void app.pack(pack) },
          "← Selection",
        ),
        h("h1", {}, "Preview"),
        h("p", { class: "faint" }, "Exactly this text is inserted or copied."),
      ),
      ...(prepared.left_out > 0 ? [h("p", { class: "warning", role: "note" }, missing)] : []),
      ...warnings(app, pack, prepared.cautions),
      h("pre", { class: "preview", tabindex: 0, "aria-label": "Text to hand over" }, prepared.text),
    ],
    foot: [state, h("div", { class: "actions" }, inserting.button, copy), ...inserting.nodes],
    after: () => {
      inserting.start();
      copy.focus();
    },
    leave: inserting.stop,
  };
}

function warnings(app: App, pack: string, cautions: Caution[]): HTMLElement[] {
  if (cautions.length === 0) return [];
  return [
    h(
      "section",
      { class: "warning", role: "note" },
      h("h2", {}, "Check before you hand it over"),
      h("ul", {}, ...cautions.map((caution) => warning(app, pack, caution))),
      h("p", { class: "faint" }, "Only known patterns are found. Nothing was removed."),
    ),
  ];
}

function warning(app: App, pack: string, caution: Caution): HTMLElement {
  const said = ` seems to contain ${caution.detail}.`;
  if (caution.type === "other") {
    const places: Record<string, string> = { title: "The title", text: "The text" };
    return h("li", {}, places[caution.id] ?? `Source ${caution.id}`, said);
  }
  const click = () => void app.pack(pack, `${caution.type}:${caution.id}`);
  const name = `${caution.type === "entry" ? "Entry" : "Quote"} ${caution.id}`;
  return h("li", {}, h("button", { type: "button", class: "link", click }, name), said);
}
