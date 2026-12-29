/** Everything works without this script. It adds buttons that copy commands, and closes the menu. */

export {};

/** Shows another word on a button. The first one leaves before the next one arrives. */
function say(word: HTMLElement, text: string): void {
  word.className = "leaves";
  setTimeout(() => {
    word.textContent = text;
    word.className = "";
  }, 150);
}

for (const block of document.querySelectorAll<HTMLElement>("[data-copy]")) {
  const button = document.createElement("button");
  const word = document.createElement("span");
  let back: ReturnType<typeof setTimeout>;
  button.type = "button";
  button.className = "copy";
  button.setAttribute("aria-label", "Copy command");
  word.textContent = "Copy";
  button.append(word);
  button.addEventListener("click", async () => {
    clearTimeout(back);
    const done = await navigator.clipboard.writeText(block.dataset.copy ?? "").then(
      () => "Copied",
      () => "Not copied",
    );
    say(word, done);
    button.setAttribute("aria-label", done);
    back = setTimeout(() => {
      say(word, "Copy");
      button.setAttribute("aria-label", "Copy command");
    }, 1600);
  });
  block.append(button);
}

const menu = document.querySelector<HTMLDetailsElement>(".menu");
const closeMenu = (event: Event) => {
  if (!menu?.open) return;
  if (event instanceof KeyboardEvent) {
    if (event.key !== "Escape") return;
    menu.querySelector("summary")?.focus();
  } else if (menu.contains(event.target as Node)) return;
  menu.open = false;
};
document.addEventListener("keydown", closeMenu);
document.addEventListener("click", closeMenu);
