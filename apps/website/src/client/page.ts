/** Everything works without this script. It adds buttons that copy commands, closes the menu, adds
 *  the playground, and loads the animations for those who want them. */

import { playground } from "./playground.ts";

for (const block of document.querySelectorAll<HTMLElement>("[data-copy]")) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "copy";
  button.textContent = "Copy";
  button.setAttribute("aria-label", "Copy command");
  button.addEventListener("click", async () => {
    const done = await navigator.clipboard.writeText(block.dataset.copy ?? "").then(
      () => "Copied",
      () => "Not copied",
    );
    button.textContent = done;
    button.setAttribute("aria-label", done);
    setTimeout(() => {
      button.textContent = "Copy";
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

// A window behind the others comes forward with a click. The same as the choice above it.
document.querySelector(".deck")?.addEventListener("click", (event) => {
  const name = (event.target as Element).closest<HTMLElement>("[data-front]")?.dataset.front;
  document.querySelector<HTMLInputElement>(`.showcase [value="${name}"]`)?.click();
});

const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const play = document.querySelector<HTMLElement>(".play");
if (play) playground(play, calm);
if (!calm) import("./motion.ts");
