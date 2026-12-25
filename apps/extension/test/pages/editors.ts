/** Message boxes for the tests, made with the real editors ProseMirror, Tiptap, Quill and Lexical. The
 *  pages are built from what is known about the websites, and are not copies of them. The path chooses one.
 *  `sent` counts everything that would send a message. */

import { createEmptyHistoryState, registerHistory } from "@lexical/history";
import { registerPlainText } from "@lexical/plain-text";
import { Editor, Extension } from "@tiptap/core";
import { baseKeymap } from "@tiptap/pm/commands";
import { history, undo } from "@tiptap/pm/history";
import { keymap } from "@tiptap/pm/keymap";
import { Schema } from "@tiptap/pm/model";
import { EditorState } from "@tiptap/pm/state";
import { EditorView } from "@tiptap/pm/view";
import StarterKit from "@tiptap/starter-kit";
import {
  $getRoot,
  COMMAND_PRIORITY_CRITICAL,
  createEditor,
  KEY_DOWN_COMMAND,
  KEY_ENTER_COMMAND,
  UNDO_COMMAND,
} from "lexical";
import Quill from "quill";

type Box = { element: HTMLElement; read: () => string };
const page = globalThis as unknown as {
  sent: string[];
  box: Box | null;
  keys: number;
  redraw: () => void;
};
page.sent = [];
page.keys = 0;
page.box = null;
for (const type of ["keydown", "keypress", "submit", "click"]) {
  document.addEventListener(type, () => page.sent.push(type), true);
}
const send = () => {
  page.sent.push("editor");
  return true;
};

const form = document.createElement("form");
form.innerHTML = `<div class="place"></div><button type="submit">Send</button>`;
const place = form.querySelector(".place") as HTMLElement;

const schema = new Schema({
  nodes: {
    doc: { content: "paragraph+" },
    paragraph: { content: "(text|br)*", parseDOM: [{ tag: "p" }], toDOM: () => ["p", 0] },
    text: {},
    br: { inline: true, selectable: false, parseDOM: [{ tag: "br" }], toDOM: () => ["br"] },
  },
});

/** Like ChatGPT when signed in: plain paragraphs. */
function proseMirror(attributes: Record<string, string>): Box {
  const view = new EditorView(place, {
    state: EditorState.create({
      schema,
      plugins: [history(), keymap({ Enter: send, "Mod-z": undo }), keymap(baseKeymap)],
    }),
    attributes,
  });
  return {
    element: view.dom,
    read: () => view.state.doc.textBetween(0, view.state.doc.content.size, "\n", "\n"),
  };
}

/** Like Claude: Tiptap, with formatting. */
function tiptap(attributes: Record<string, string>): Box {
  const editor = new Editor({
    element: place,
    extensions: [
      StarterKit,
      Extension.create({ priority: 1000, addKeyboardShortcuts: () => ({ Enter: send }) }),
    ],
    editorProps: { attributes },
  });
  return { element: editor.view.dom, read: () => editor.getText({ blockSeparator: "\n" }) };
}

/** Like Gemini: Quill, with its second hidden editor for the clipboard. */
function quill(lists = false): Box {
  const outer = document.createElement("input-area-v2");
  outer.innerHTML =
    "<fieldset class='input-area-fieldset'><rich-textarea></rich-textarea></fieldset>";
  place.append(outer);
  const editor = new Quill(outer.querySelector("rich-textarea") as HTMLElement, {
    modules: {
      history: { delay: 400 },
      keyboard: { bindings: { enter: { key: "Enter", handler: send } } },
    },
  });
  editor.root.setAttribute("role", "textbox");
  editor.root.setAttribute("aria-label", "Enter a prompt for Gemini");
  if (lists) {
    // Gemini does this for some visitors: "- " at the beginning of a line becomes a real list.
    editor.clipboard.onPaste = (range, { text = "" }) => {
      const Delta = Quill.import("delta");
      const delta = new Delta().retain(range.index).delete(range.length);
      for (const line of text.split("\n")) {
        if (line.startsWith("- ")) delta.insert(line.slice(2)).insert("\n", { list: "bullet" });
        else delta.insert(`${line}\n`);
      }
      editor.updateContents(delta, "user");
    };
  }
  return { element: editor.root, read: () => editor.getText().replace(/\n$/, "") };
}

/** Like Perplexity: Lexical, with plain text only. */
function lexical(): Box {
  const outer = document.createElement("div");
  outer.className = "px-3 group/composer-row";
  outer.innerHTML = `<div contenteditable="true" role="textbox" aria-placeholder="Ask"></div>`;
  place.append(outer);
  const element = outer.firstElementChild as HTMLElement;
  const editor = createEditor({
    onError: (error) => {
      throw error;
    },
  });
  editor.setRootElement(element);
  registerPlainText(editor);
  registerHistory(editor, createEmptyHistoryState(), 400);
  editor.registerCommand(KEY_ENTER_COMMAND, send, COMMAND_PRIORITY_CRITICAL);
  editor.registerCommand(
    KEY_DOWN_COMMAND,
    (event) =>
      event.metaKey && event.key === "z" && editor.dispatchCommand(UNDO_COMMAND, undefined),
    COMMAND_PRIORITY_CRITICAL,
  );
  return { element, read: () => editor.getEditorState().read(() => $getRoot().getTextContent()) };
}

function field(attributes: Record<string, string>): Box {
  const element = document.createElement("textarea");
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  place.append(element);
  return { element, read: () => element.value };
}

const onClaude = location.host === "claude.ai";
const onGemini = location.host === "gemini.google.com";
const onPerplexity = location.host === "www.perplexity.ai";
const usual = () => {
  if (onGemini) return quill();
  if (onPerplexity) return lexical();
  return onClaude
    ? tiptap({ "data-testid": "chat-input", "aria-label": "Write your prompt to Claude" })
    : proseMirror({ id: "prompt-textarea" });
};
page.redraw = () => {
  (page.box?.element.closest("input-area-v2, .px-3") ?? page.box?.element)?.remove();
  page.box = usual();
};
/** A text field for something else. It names the website where only the known label may count. */
const topic = onClaude ? "Claude" : onGemini || onPerplexity ? "the assistant" : "ChatGPT";
function other(html: string): void {
  form.insertAdjacentHTML("afterbegin", html);
  const element = form.firstElementChild?.querySelector("textarea, input, div") as HTMLElement;
  const read = () => ("value" in element ? String(element.value) : (element.textContent ?? ""));
  page.box = { element, read };
}
const settings = `<label>Instructions <textarea name="instructions"
  aria-label="What should ${topic} know about you?"></textarea></label>`;
const search = `<label>Search <input type="text" aria-label="Search your chats with ${topic}"></label>`;
const feedback = `<fieldset><div class="ProseMirror" contenteditable="true" role="textbox"
  aria-label="Tell us what ${topic} did wrong"></div></fieldset>`;
/** The website takes a paste before its editor does, and gives the editor only the beginning. */
function takePaste(length: number): void {
  const mine = new WeakSet<Event>();
  const take = (event: ClipboardEvent) => {
    if (mine.has(event)) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (length === 0) return;
    const clipboardData = new DataTransfer();
    clipboardData.setData(
      "text/plain",
      event.clipboardData?.getData("text").slice(0, length) ?? "",
    );
    const part = new ClipboardEvent("paste", { clipboardData, bubbles: true, cancelable: true });
    mine.add(part);
    event.target?.dispatchEvent(part);
  };
  document.addEventListener("paste", take, true);
}

/** Old messages, one of them being edited, and a search: never the message box. */
function conversation(): void {
  if (onGemini || onPerplexity) {
    const edit = `<div class="ql-editor" contenteditable="true" role="textbox" aria-placeholder="Edit"
      data-lexical-editor="true" aria-label="Edit for Gemini">PRIVATE edit</div>`;
    const old = onGemini
      ? `<user-query><rich-textarea>${edit}</rich-textarea></user-query><model-response>PRIVATE</model-response>`
      : `<article class="composer">PRIVATE old message ${edit}</article>`;
    document.body.insertAdjacentHTML(
      "afterbegin",
      `<nav><textarea>Search chats</textarea></nav><main>${old}</main>`,
    );
    return;
  }
  const message = onClaude ? `data-testid="user-message"` : `data-message-author-role="user"`;
  document.body.insertAdjacentHTML(
    "afterbegin",
    `<nav><textarea>Search chats</textarea></nav>
     <main><div ${message}>PRIVATE old message <textarea>PRIVATE edit</textarea></div>
     <div ${message}><div contenteditable="true">PRIVATE second edit</div></div></main>`,
  );
}

/** A plain text field that is known as the message box. */
const known: Record<string, string> = onPerplexity
  ? { id: "ask-input" }
  : { "data-mobile-composer-prompt": "", "aria-label": "Chat with ChatGPT" };

document.body.append(form);
const kinds: Record<string, () => void> = {
  "/": () => {
    // The known names, with the hidden field that some versions have beside the editor.
    form.insertAdjacentHTML("afterbegin", `<textarea name="prompt-textarea" hidden></textarea>`);
    page.box = usual();
  },
  "/signed-out": () => {
    page.box = field(known);
  },
  "/conversation": () => {
    conversation();
    page.box = usual();
  },
  // A Gem or a project: its instructions are the only text field, and it is not the message box.
  "/instructions": () => {
    place.innerHTML = onGemini
      ? `<rich-textarea><div class="ql-editor" contenteditable="true" role="textbox"></div></rich-textarea>`
      : `<textarea placeholder="Instructions"></textarea>`;
    const element = place.querySelector("[role], textarea") as HTMLElement;
    page.box = { element, read: () => element.textContent ?? "" };
  },
  "/lists": () => {
    page.box = quill(true);
  },
  "/cut": () => {
    takePaste(300);
    page.box = usual();
  },
  "/late": () => void setTimeout(() => (page.box = usual()), 1500),
  "/renamed": () => {
    conversation();
    form.replaceWith(place); // no form, no name, no label
    page.box = onClaude ? tiptap({}) : proseMirror({});
  },
  "/plain": () => {
    place.innerHTML = `<div contenteditable="true"></div>`;
    const element = place.firstElementChild as HTMLElement;
    page.box = { element, read: () => element.textContent ?? "" };
  },
  "/two": () => {
    usual();
    page.box = usual();
  },
  "/settings": () => other(settings),
  "/search": () => other(search),
  "/feedback": () => other(feedback),
  "/unrelated": () => {
    other(settings);
    form.insertAdjacentHTML("beforeend", search + feedback);
  },
  // The first known name is gone, the label is still there.
  "/label": () => {
    const label = onClaude ? "Write your prompt to Claude" : "Chat with ChatGPT";
    page.box = (onClaude ? tiptap : proseMirror)({ "aria-label": label });
  },
  "/none": () => {
    conversation();
    form.remove();
  },
  "/locked": () => {
    page.box = field({ readonly: "", ...known });
    if (!onClaude) return;
    place.innerHTML = `<div data-testid="chat-input" contenteditable="false"></div>`;
    page.box = { element: place.firstElementChild as HTMLElement, read: () => "" };
  },
  "/limit": () => {
    page.box = field({ maxlength: "300", ...known });
  },
  "/attach": () => {
    // Some websites turn a long paste into a file.
    takePaste(0);
    page.box = usual();
  },
};
kinds[location.pathname]?.();
