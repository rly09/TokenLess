/** The side panel: packs and search, choosing, and the preview from which the text is copied. */

import { installedPannier } from "../host.ts";
import { type ContextService, type PackView, ServiceError } from "../service.ts";
import { showConnection } from "./connection.ts";
import { byId, h } from "./dom.ts";
import { showLibrary } from "./library.ts";
import { keyOf, showPack } from "./pack.ts";
import { showPreview } from "./preview.ts";
import { loadBudget, saveBudget } from "./settings.ts";

/** Choosing a pack, choosing from it, and handing it over. */
export type Step = "Packs" | "Choose" | "Preview";
const STEPS: readonly Step[] = ["Packs", "Choose", "Preview"];

export interface View {
  /** Where the user is. Without it, the steps are not shown. */
  step?: Step;
  /** The open pack, to go back to its choices. */
  opened?: string;
  view: Node[];
  foot: Node[];
  after?: () => void;
  /** Called when another view is shown. */
  leave?: () => void;
}

export interface App {
  readonly service: ContextService;
  budget: number;
  words: string;
  /** Everything is chosen at first. Parts that a new revision removed are forgotten. */
  chosen(view: PackView): Set<string>;
  library(): Promise<void>;
  pack(pack: string, itemKey?: string | null): Promise<void>;
  /** Of what the user has seen. If the pack was changed since then, it is shown again first. */
  preview(opened: PackView): Promise<void>;
  setBudget(value: number): void;
  chooseFiles(): void;
  say(text: string): void;
  /** Shows a failure where the user is, or how to connect if that is the problem. With `pack`,
   *  a pack that was changed is shown again. */
  failed(error: unknown, pack?: string): void;
}

const picker = byId("picker") as HTMLInputElement;
const view = byId("view");
const foot = byId("foot");
const steps = byId("steps");
const choices = new Map<string, { revision: number; keys: Set<string> }>();
let shown = 0;
let leave: (() => void) | undefined;

const app: App = {
  service: installedPannier(),
  budget: await loadBudget(),
  words: "",
  chosen({ pack, groups }) {
    let found = choices.get(pack.pack);
    if (found?.revision !== pack.revision) {
      const all = groups.flatMap((group) => group.items).filter((item) => !item.required);
      found = { revision: pack.revision, keys: new Set(all.map(keyOf)) };
      choices.set(pack.pack, found);
    }
    return found.keys;
  },
  library: () => show(() => showLibrary(app)),
  pack: (pack, itemKey = null) => show(() => showPack(app, pack, itemKey)),
  preview: (opened) => show(() => showPreview(app, opened), opened.pack.pack),
  setBudget(value) {
    app.budget = value;
    void saveBudget(value);
  },
  chooseFiles: () => picker.click(),
  say(text) {
    byId("message").replaceChildren(text ? h("p", { class: "message" }, text) : "");
  },
  failed(error, pack) {
    document.getElementById("loading")?.remove();
    const known = error instanceof ServiceError;
    if (known && ["CONNECTION", "NOT_INSTALLED", "PROTOCOL_MISMATCH"].includes(error.code)) {
      void show(async () => showConnection(app, error));
      return;
    }
    if (known && error.code === "PACK_CHANGED" && pack) void app.pack(pack);
    app.say(known ? error.message : "Something went wrong in the panel. Close it and try again.");
  },
};

/** A view is built completely and then shown, unless the user has moved on in the meantime. */
async function show(build: () => Promise<View>, pack?: string): Promise<void> {
  const turn = ++shown;
  let built: View;
  try {
    built = await build();
  } catch (error) {
    if (turn === shown) app.failed(error, pack);
    return;
  }
  if (turn !== shown) return;
  leave?.();
  leave = built.leave;
  view.replaceChildren(...built.view);
  foot.replaceChildren(...built.foot);
  foot.hidden = built.foot.length === 0;
  drawSteps(built);
  view.scrollTop = 0;
  built.after?.();
}

/** The way so far. Only the earlier steps are buttons: they lead back. */
function drawSteps({ step, opened }: View): void {
  const at = step ? STEPS.indexOf(step) : -1;
  const back: Partial<Record<Step, () => Promise<void>>> = {
    Packs: app.library,
    Choose: () => app.pack(opened ?? ""),
  };
  const labels = STEPS.map((name, n) => {
    if (n < at) return h("button", { type: "button", click: () => void back[name]?.() }, name);
    return h("span", { "aria-current": n === at && "step" }, name);
  });
  steps.replaceChildren(...labels);
  steps.hidden = at < 0;
}

async function addFiles(files: File[]): Promise<void> {
  const notes: string[] = [];
  let last: string | null = null;
  for (const file of files) {
    try {
      const { pack, outcome } = await app.service.openFile(file);
      last = pack.pack;
      if (outcome === "unchanged") notes.push(`${file.name}: already open.`);
      if (outcome === "replaced") {
        choices.delete(pack.pack);
        notes.push(`${file.name}: replaces the version that was open.`);
      }
    } catch (error) {
      if (!(error instanceof ServiceError) || !/^(PACK|BAD)_/.test(error.code)) {
        app.failed(error);
        return;
      }
      notes.push(`${file.name}: ${error.message}`);
    }
  }
  app.say(notes.join("\n"));
  if (files.length === 1 && last) await app.pack(last);
  else if (files.length > 0) await app.library();
}

picker.addEventListener("change", () => {
  const files = [...(picker.files ?? [])];
  picker.value = ""; // so that the same file can be chosen again
  void addFiles(files);
});
byId("open").addEventListener("click", app.chooseFiles);
byId("home").addEventListener("click", () => {
  app.say("");
  app.words = ""; // the step "Packs" keeps the search, this does not
  void app.library();
});

const drop = byId("drop");
const hasFiles = (event: DragEvent) => event.dataTransfer?.types.includes("Files") ?? false;
document.addEventListener("dragover", (event) => {
  event.preventDefault();
  drop.hidden = !hasFiles(event);
});
document.addEventListener("dragleave", (event) => {
  if (!event.relatedTarget) drop.hidden = true;
});
document.addEventListener("drop", (event) => {
  event.preventDefault();
  drop.hidden = true;
  if (event.dataTransfer?.files.length) void addFiles([...event.dataTransfer.files]);
});

await app.library();
