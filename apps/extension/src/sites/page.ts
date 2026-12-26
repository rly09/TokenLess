/** The only code that runs in a website. The browser runs it once, after a request of the panel, and
 *  nothing of it stays. It looks for the message box and nothing else, tells the panel one word, and
 *  never the content of the page. It never presses a key or a button.
 *
 *  The function is sent as text, so it must not use anything from outside. */

export interface PageRequest {
  origin: string;
  composers: string[];
  ignore: string;
  /** Without it, the page is only asked whether there is a message box. */
  insert?: { text: string; mode: Mode };
}

/** "empty" only inserts into an empty box. The user chooses the others. */
export type Mode = "empty" | "append" | "replace";

export type PageAnswer =
  | "ready"
  | "unavailable"
  | "elsewhere" // another website was opened in the meantime
  | "has_text" // nothing was changed
  | "repeated" // the same text is there already, nothing was changed
  | "too_long" // more than the box allows, nothing was changed
  | "inserted" // compared, letter by letter
  | "changed" // it is there, but not letter by letter
  | "cut" // it begins there, but the end is missing
  | "not_taken";

export async function inPage(request: PageRequest): Promise<PageAnswer> {
  const wait = (time: number) => new Promise((done) => setTimeout(done, time));
  const usable = (element: Element): element is HTMLElement =>
    element instanceof HTMLElement &&
    (element instanceof HTMLTextAreaElement
      ? !element.disabled && !element.readOnly
      : element.isContentEditable) &&
    element.checkVisibility({ opacityProperty: true, visibilityProperty: true }) &&
    element.getBoundingClientRect().width > 1 &&
    element.getBoundingClientRect().height > 1 &&
    !element.closest(`[aria-hidden="true"], [inert], ${request.ignore}`);

  const find = (): HTMLElement | null => {
    for (const selector of request.composers) {
      const found = [...document.querySelectorAll(selector)].filter(usable);
      if (found.length === 1) return found[0] as HTMLElement;
      if (found.length > 1) return null; // better no text than text in the wrong place
    }
    return null;
  };
  const read = (box: HTMLElement) =>
    box instanceof HTMLTextAreaElement ? box.value : (box.textContent ?? "");
  // Editors make paragraphs out of lines, so spaces and line ends cannot be compared.
  const letters = (text: string) => text.replace(/[\s\u200b]+/g, "");

  if (location.origin !== request.origin) return "elsewhere";
  let box = find();
  if (!box) return "unavailable";
  if (!request.insert) return "ready";

  const { text, mode } = request.insert;
  const before = read(box);
  if (mode === "empty" && letters(before)) {
    return letters(before).includes(letters(text)) ? "repeated" : "has_text";
  }
  const kept = mode === "append" ? before : "";
  const added = letters(kept) ? `${kept.endsWith("\n") ? "\n" : "\n\n"}${text}` : text;
  if (box instanceof HTMLTextAreaElement && box.maxLength >= 0) {
    if (kept.length + added.length > box.maxLength) return "too_long";
  }

  // An editor notices the cursor with a delay.
  box.focus();
  await wait(50);
  if (find() !== box) return "unavailable";
  if (box instanceof HTMLTextAreaElement) {
    box.setSelectionRange(mode === "replace" ? 0 : box.value.length, box.value.length);
  } else {
    const selection = getSelection();
    selection?.selectAllChildren(box);
    if (mode !== "replace") selection?.collapseToEnd();
  }
  await wait(50);
  // The website may have drawn a new box or opened a dialog, or the user may have typed. From here to
  // the insertion there is no pause, so nothing can change in between.
  if (find() !== box) return "unavailable";
  if (read(box) !== before) return "has_text";
  // A dialog can keep the cursor. Text must never follow it into a field of the dialog, and an editor
  // without the cursor does not know where to add the text.
  if (document.activeElement !== box) return "unavailable";

  if (box instanceof HTMLTextAreaElement) {
    // This writes at the cursor, which is in this box. Unlike `setRangeText` it can be undone.
    box.setSelectionRange(mode === "replace" ? 0 : box.value.length, box.value.length);
    if (!document.execCommand("insertText", false, added)) {
      box.setRangeText(added, box.selectionStart, box.selectionEnd, "end");
      box.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText" }));
    }
  } else {
    // As a paste: editors take it as one text. Lines that are typed could count as Enter, and Enter
    // sends the message. The event goes to the box itself. If the editor does not take it, nothing
    // else is tried.
    const data = new DataTransfer();
    data.setData("text/plain", added);
    const paste = new ClipboardEvent("paste", {
      clipboardData: data,
      bubbles: true,
      cancelable: true,
    });
    if (!box.contains(getSelection()?.anchorNode ?? null)) return "unavailable";
    box.dispatchEvent(paste);
  }

  const wanted = letters(kept + added);
  let after = "";
  for (let turn = 0; turn < 15; turn++) {
    await wait(100);
    if (!box?.isConnected) box = find();
    after = box ? letters(read(box)) : "";
    if (after === wanted) return "inserted";
  }
  // Only words are compared here: a website may turn "- " into a list or `x` into code.
  const words = (some: string) => some.replace(/[^\p{L}\p{N}]+/gu, "");
  const whole = words(letters(text));
  const found = words(after);
  const start = found.lastIndexOf(whole.slice(0, 60));
  if (after === letters(before) || start < 0) return "not_taken";
  // The mark at the end is also at the beginning, so its place counts. A list may lose some numbers.
  const end = found.indexOf(whole.slice(-16), start + Math.floor(whole.length * 0.9) - 16);
  return end < 0 ? "cut" : "changed";
}
