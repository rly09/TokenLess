/** Message boxes for the tests, made with the real editors ProseMirror and Tiptap. The pages are built
 *  from what is known about ChatGPT and Claude, and are not copies of them. The path chooses one.
 *  `sent` counts everything that would send a message. */

import { Editor, Extension } from "@tiptap/core";
import { baseKeymap } from "@tiptap/pm/commands";
import { history, undo } from "@tiptap/pm/history";
import { keymap } from "@tiptap/pm/keymap";
import { Schema } from "@tiptap/pm/model";
import { EditorState } from "@tiptap/pm/state";
import { EditorView } from "@tiptap/pm/view";
import StarterKit from "@tiptap/starter-kit";

type Box = { element: HTMLElement; read: () => string };
const page = globalThis as unknown as { sent: string[]; box: Box | null; keys: number };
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
function proseMirror(attributes: Record<string, string>, attach = false): Box {
  const view = new EditorView(place, {
    state: EditorState.create({
      schema,
      plugins: [history(), keymap({ Enter: send, "Mod-z": undo }), keymap(baseKeymap)],
    }),
    attributes,
    // Some websites turn a long paste into a file.
    ...(attach && { handlePaste: () => true }),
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

function field(attributes: Record<string, string>): Box {
  const element = document.createElement("textarea");
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  place.append(element);
  return { element, read: () => element.value };
}

const onClaude = location.host === "claude.ai";
const usual = () =>
  onClaude
    ? tiptap({ "data-testid": "chat-input", "aria-label": "Write your prompt to Claude" })
    : proseMirror({ id: "prompt-textarea" });

/** Old messages, one of them being edited, and a search: never the message box. */
function conversation(): void {
  const message = onClaude ? `data-testid="user-message"` : `data-message-author-role="user"`;
  document.body.insertAdjacentHTML(
    "afterbegin",
    `<nav><textarea>Search chats</textarea></nav>
     <main><div ${message}>PRIVATE old message <textarea>PRIVATE edit</textarea></div>
     <div ${message}><div contenteditable="true">PRIVATE second edit</div></div></main>`,
  );
}

document.body.append(form);
const kinds: Record<string, () => void> = {
  "/": () => {
    // The known names, with the hidden field that some versions have beside the editor.
    form.insertAdjacentHTML("afterbegin", `<textarea name="prompt-textarea" hidden></textarea>`);
    page.box = usual();
  },
  "/signed-out": () => {
    page.box = field({ "data-mobile-composer-prompt": "", "aria-label": "Chat with ChatGPT" });
  },
  "/conversation": () => {
    conversation();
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
    form.replaceWith(place);
    field({});
    page.box = field({});
  },
  "/none": () => {
    conversation();
    form.remove();
  },
  "/locked": () => {
    page.box = field({ readonly: "" });
  },
  "/limit": () => {
    page.box = field({ maxlength: "300" });
  },
  "/attach": () => {
    page.box = proseMirror({}, true);
  },
};
kinds[location.pathname]?.();
