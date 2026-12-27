import { api } from "./api.js";
import { ask as confirm, button, h, iconButton, mark, menu, pageLabel, plural, toast } from "./dom.js";
import * as reader from "./reader.js";
import { scopeIds, scopeOptions } from "./search.js";
import { documentById, onChange, state } from "./store.js";

const memory = { conversation: null, scope: "all", selection: null, draft: "", opened: 0 }; // opened: changes with the thread that is shown
const METHOD = { bm25: "keywords", semantic: "meaning", hybrid: "keywords and meaning" };

export function workspaceView(root, app, { documents = null }) {
  if (documents) Object.assign(memory, { conversation: null, selection: documents, scope: documents.length === 1 ? `d:${documents[0]}` : "selection" });
  let busy = false;

  const history = button("History", () => showHistory(), { "aria-haspopup": "menu" });
  const fresh = button("New question", () => { memory.conversation = null; load(); });
  const thread = h("div", { class: "body", role: "log", "aria-label": "Questions and evidence" });
  const field = h("textarea", { id: "question", rows: "2", maxlength: "2000", "aria-label": "Question", placeholder: "Ask a question about your documents", oninput: grow, onkeydown: (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) { event.preventDefault(); submit(); }
  } });
  field.value = memory.draft;
  const scope = h("select", { id: "question-scope", "aria-label": "Documents to ask about", onchange: () => { memory.scope = scope.value; } });
  const send = h("button", { class: "button primary", type: "submit" }, "Find evidence");
  const form = h("form", { class: "compose", onsubmit: (event) => { event.preventDefault(); submit(); } },
    h("div", { class: "composer" }, field, h("div", { class: "row" }, scope, h("span", { class: "grow" }), send)));
  root.append(h("div", { class: "head" }, h("h1", {}, "Workspace"), history, fresh), thread, form);

  function grow() {
    memory.draft = field.value;
    field.style.height = "auto";
    field.style.height = `${field.scrollHeight}px`;
  }

  function drawScope() {
    if (document.activeElement === scope) return;
    memory.selection = memory.selection?.filter(documentById) ?? null;
    if (memory.scope === "selection" && !(memory.selection?.length > 1)) {
      memory.scope = memory.selection?.length ? `d:${memory.selection[0]}` : "all";
    }
    scopeOptions(scope, memory.scope);
    if (memory.selection?.length > 1) {
      scope.prepend(h("option", { value: "selection" }, `${memory.selection.length} selected documents`));
      scope.value = memory.scope;
    }
    if (scope.selectedIndex < 0) scope.value = "all";
    memory.scope = scope.value;
    send.textContent = state.model ? "Ask" : "Find evidence";
  }

  function welcome() {
    const text = state.model
      ? `TokenLess finds the passages that matter, and ${state.model} answers from them on this computer. Both are shown apart.`
      : "TokenLess finds the passages that matter for a question and shows them with their pages. No language model is connected, so it quotes your documents and writes nothing itself.";
    thread.replaceChildren(h("div", { class: "empty" }, mark(), h("h2", {}, "Ask your documents"), h("p", {}, text),
      state.documents.length ? null : button("Add PDFs", app.chooseFiles)));
  }

  async function load() {
    const mine = ++memory.opened;
    if (!memory.conversation) return welcome();
    try {
      const { turns } = await api.get(`/api/conversations/${memory.conversation}`);
      if (mine !== memory.opened) return;
      thread.replaceChildren(h("div", { class: "thread" }, turns.map(turnNode)));
      thread.scrollTop = thread.scrollHeight;
    } catch (error) {
      if (mine !== memory.opened) return;
      memory.conversation = null;
      toast(error.message);
      welcome();
    }
  }

  async function submit() {
    const question = field.value.trim();
    if (!question || busy) return;
    busy = send.disabled = true;
    const mine = memory.opened;
    if (!thread.querySelector(".thread")) thread.replaceChildren(h("div", { class: "thread" }));
    const waiting = h("div", { class: "turn" }, h("h2", {}, question), h("p", { class: "note" }, "Searching your documents…"));
    thread.firstChild.append(waiting);
    waiting.scrollIntoView({ block: "start" });
    const ids = memory.scope === "selection" ? memory.selection : scopeIds(memory.scope);
    try {
      const reply = await api.post("/api/questions", { question, document_ids: ids, conversation_id: memory.conversation ?? "" });
      if (mine === memory.opened) { // otherwise the reply is in the history
        memory.conversation = reply.conversation_id;
        const node = turnNode(reply.turn);
        waiting.replaceWith(node);
        node.scrollIntoView({ block: "start" });
      }
      if (memory.draft.trim() === question) memory.draft = "";
      if (field.value.trim() === question) { field.value = ""; field.style.height = "auto"; }
    } catch (error) {
      waiting.remove();
      if (mine === memory.opened && !thread.querySelector(".turn")) welcome();
      toast(error.message);
    }
    busy = send.disabled = false;
    field.focus();
  }

  async function showHistory() {
    const { conversations } = await api.get("/api/conversations").catch(() => ({ conversations: [] }));
    const open = conversations.find((item) => item.id === memory.conversation);
    menu(history, [
      ...(conversations.length ? [] : ["Your questions will be listed here."]),
      ...conversations.map((item) => ({ label: item.title, checked: item === open, run: () => { memory.conversation = item.id; load(); } })),
      ...(open ? ["-", { label: "Delete this conversation…", run: async () => {
        if (!await confirm({ title: "Delete this conversation?", text: "Its questions, evidence and answers are removed. The documents stay.", action: "Delete" })) return;
        await api.delete(`/api/conversations/${open.id}`).catch((error) => toast(error.message));
        memory.conversation = null;
        load();
      } }] : []),
    ]);
  }

  const stop = onChange(drawScope);
  drawScope();
  load();
  field.focus();
  return stop;
}

// One question: the answer of a model, if there is one, and always the evidence, kept apart.
function turnNode(turn) {
  const missing = turn.evidence_found - turn.evidence.length;
  const cards = new Map();
  const list = h("ol", { class: "evidence", style: { margin: "10px 0 0", padding: "0", "list-style": "none" } }, turn.evidence.map((item) => {
    const card = evidenceNode(item, () => {
      for (const other of cards.values()) other.removeAttribute("aria-current");
      card.setAttribute("aria-current", "true");
      reader.open(item.document_id, { spans: item.spans });
    });
    cards.set(item.number, card);
    return card;
  }));
  const parts = [h("h2", {}, turn.question)];
  if (turn.answer) {
    parts.push(h("div", { class: "label" }, "Generated answer", h("span", { class: "faint" }, `Written by ${turn.answer_model}. Check it against the evidence.`)),
      h("div", { class: "answer" }, withCitations(turn.answer, cards)));
  } else if (turn.answer_error) parts.push(h("p", { class: "note" }, turn.answer_error));
  if (turn.evidence.length) {
    parts.push(h("div", { class: "label" }, "Evidence",
      h("span", { class: "faint" }, `${plural(turn.evidence.length, "passage")} quoted from your documents, found by ${METHOD[turn.method]}`),
      h("span", { class: "grow" }),
      iconButton("copy", "Copy question and evidence as a prompt", () => copyPrompt(turn.id))));
  } else if (!missing) parts.push(h("p", { class: "note" }, "No passage in these documents matches this question."));
  for (const note of turn.notes) parts.push(h("p", { class: "note" }, note));
  if (missing > 0) parts.push(h("p", { class: "note" }, `${plural(missing, "passage")} removed because the document was deleted.`));
  if (turn.evidence.length) parts.push(list);
  return h("article", { class: "turn" }, parts);
}

function evidenceNode(item, open) {
  const short = h("p", {}, item.excerpt.map(([part, match]) => (match ? h("mark", {}, part) : part)));
  const text = h("div", { class: "passage quote" }, short);
  const toggle = h("button", { class: "link", type: "button", "aria-expanded": "false", onclick: () => {
    const all = toggle.getAttribute("aria-expanded") === "false";
    text.replaceChildren(...(all ? blocks(item.text) : [short]));
    toggle.textContent = all ? "Show excerpt" : "Show whole passage";
    toggle.setAttribute("aria-expanded", String(all));
  } }, "Show whole passage");
  return h("li", { class: "source" }, h("span", { class: "no num" }, item.number), h("div", {},
    h("div", { class: "where" }, h("strong", { class: "clip" }, item.document_name), h("span", { class: "num" }, pageLabel(item.pages)),
      item.nearby ? h("span", { class: "faint" }, "next to a match") : null),
    item.heading ? h("div", { class: "section clip" }, item.heading) : null, text,
    h("div", { class: "acts" }, h("button", { class: "link", type: "button", onclick: open }, `Open ${pageLabel(item.pages)}`), toggle)));
}

// The engine writes passages as simple Markdown. Only tables and headings need a form here.
function blocks(text) {
  return text.split(/\n{2,}/).map((block) => {
    if (block.startsWith("|")) {
      const rows = block.split("\n").filter((line) => !/^\|(-\|)+$/.test(line));
      return h("div", { class: "scroll" }, h("table", {}, h("tbody", {}, rows.map((line) =>
        h("tr", {}, line.replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((cell) => h("td", {}, cell.replaceAll("\\|", "|"))))))));
    }
    const heading = block.match(/^#{1,6} (.*)$/s);
    return h("p", {}, heading ? h("strong", {}, heading[1]) : block);
  });
}

function withCitations(text, cards) {
  return text.split(/(\[\d+\])/).map((part) => {
    const card = cards.get(Number(part.match(/^\[(\d+)\]$/)?.[1]));
    return card ? h("button", { class: "cite", type: "button", title: "Open this passage", onclick: () => {
      card.scrollIntoView({ block: "nearest" });
      card.querySelector(".acts button").click();
    } }, part.slice(1, -1)) : part;
  });
}

async function copyPrompt(id) {
  try {
    const { prompt } = await api.get(`/api/questions/${id}/prompt`);
    await copy(prompt);
    toast("Copied. If you paste it into an online service, these passages leave your computer.");
  } catch (error) {
    toast(error.message || "The prompt could not be copied.");
  }
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
  } catch { // some web views allow only this older way
    const area = h("textarea", { style: { position: "fixed", opacity: "0" } });
    area.value = text;
    document.body.append(area);
    area.select();
    const done = document.execCommand("copy");
    area.remove();
    if (!done) throw new Error("The prompt could not be copied.");
  }
}
