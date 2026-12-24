import { api } from "./api.js";
import { ask, button, fileSize, h, plural, toast } from "./dom.js";
import * as reader from "./reader.js";
import { act, onChange, state } from "./store.js";

export function settingsView(root) {
  const themes = h("div", { class: "segments", role: "group", "aria-label": "Theme" });
  const meaning = h("p");
  const model = h("p");
  const facts = h("dl", { class: "facts" });
  const wipe = button("Delete everything…", deleteEverything);
  root.append(h("div", { class: "head" }, h("h1", {}, "Settings and privacy")), h("div", { class: "body" }, h("div", { class: "settings" },
    h("section", {}, h("h2", {}, "Appearance"), h("p", {}, "The pages of your PDFs keep their own colours."), themes),
    h("section", {}, h("h2", {}, "Privacy"),
      h("p", {}, "Documents, indexes and questions are stored in one folder on this computer, without encryption. TokenLess has no account, no telemetry and does not use the internet."),
      facts),
    h("section", {}, h("h2", {}, "Search by meaning"), meaning),
    h("section", {}, h("h2", {}, "Answers"), model),
    h("section", {}, h("h2", {}, "Delete all data"),
      h("p", {}, "Removes every copy, index, collection and question. Your original files are not touched. Backups of this computer may still have older versions."), wipe))));

  function draw() {
    themes.replaceChildren(...[["system", "Automatic"], ["light", "Light"], ["dark", "Dark"]].map(([id, label]) => h("button", {
      type: "button", "aria-pressed": String(state.preferences.theme === id),
      onclick: () => act(() => api.patch("/api/preferences", { theme: id })),
    }, label)));
    meaning.textContent = state.semantic_problem
      ? `${state.semantic_problem} Keyword search works without it. To install it, run tokenless setup --tokenizer none --embedding-model bge-small-en-v1.5 --data-dir "${state.home_folder}" (a download of about 130 MB) and start TokenLess again.`
      : "A small model on this computer compares the meaning of your question with every passage. It is prepared once for each document.";
    model.textContent = state.model
      ? `${state.model} writes answers on this computer.`
      : "No language model is connected. The workspace shows evidence from your documents and writes no answers.";
    loadFacts();
  }

  async function loadFacts() {
    try {
      const { folder, bytes } = await api.get("/api/privacy");
      facts.replaceChildren(...[
        ["Folder", folder], ["Copies of PDFs", fileSize(bytes.documents)],
        ["Search index", fileSize(bytes.index)], ["Library and questions", fileSize(bytes.library)],
      ].flatMap(([name, value]) => [h("dt", {}, name), h("dd", {}, value)]));
    } catch (error) { toast(error.message); }
  }

  async function deleteEverything() {
    const count = state.documents.length;
    const text = `${plural(count, "document")} with ${count === 1 ? "its" : "their"} index, all collections and all questions are removed. This cannot be undone.`;
    if (!await ask({ title: "Delete all data?", text, action: "Delete everything" })) return;
    reader.close();
    if (await act(() => api.post("/api/privacy/delete-everything", { confirm: true }))) toast("All data was deleted.");
    loadFacts();
  }

  draw();
  return onChange(draw);
}
