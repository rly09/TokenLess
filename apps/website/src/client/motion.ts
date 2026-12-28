/** All movement. The page is complete without it, so nothing here may add information. */

import { animate, inView, scroll } from "motion";

const EASE = [0.2, 0.75, 0.15, 1] as const;
const all = (query: string, inside: ParentNode = document) => [
  ...inside.querySelectorAll<HTMLElement>(query),
];
const one = <T extends HTMLElement>(query: string, inside: ParentNode = document) =>
  inside.querySelector<T>(query);

/* The four scenes: pinned where there is room, one after the other elsewhere. */

function flow(section: HTMLElement): void {
  const list = one(".flow-steps", section);
  if (!list) return;
  const steps = [...list.children] as HTMLElement[];
  const roomy = matchMedia("(min-width: 1001px) and (min-height: 700px)");
  let stop: (() => void)[] = [];

  const arrange = () => {
    for (const each of stop) each();
    stop = [];
    section.classList.toggle("pinned", roomy.matches);
    list.classList.add("live");
    if (roomy.matches) {
      const follow = scroll(
        (progress: number) => {
          list.style.setProperty("--done", String(progress));
          const now = Math.min(steps.length - 1, Math.floor(progress * steps.length));
          steps.forEach((step, n) => {
            step.classList.toggle("on", n === now);
          });
        },
        { target: section, offset: ["start start", "end end"] },
      );
      stop.push(follow);
    } else {
      for (const step of steps) step.classList.remove("on");
      stop.push(
        ...steps.map((step) => inView(step, () => step.classList.add("on"), { amount: 0.35 })),
      );
    }
  };
  roomy.addEventListener("change", arrange);
  arrange();

  list.addEventListener("click", (event) => {
    const link = (event.target as Element).closest("h2 a");
    if (!link || !roomy.matches) return;
    event.preventDefault();
    const step = steps.findIndex((each) => each.contains(link));
    const start = section.getBoundingClientRect().top + scrollY;
    const length = section.offsetHeight - innerHeight;
    scrollTo({ top: start + ((step + 0.5) / steps.length) * length, behavior: "smooth" });
  });
}

/* The budget: the line grows from the old number to the new one. */

function budget(root: HTMLElement): void {
  const bar = () =>
    root.querySelector(
      `[data-budget="${one<HTMLInputElement>("input:checked", root)?.value}"] .used`,
    );
  const sizes = new Map(
    [...root.querySelectorAll(".used")].map((each) => [each, Number(each.getAttribute("width"))]),
  );
  let before = bar();
  root.addEventListener("change", () => {
    const now = bar();
    if (!now) return;
    animate(sizes.get(before as Element) ?? 0, sizes.get(now) ?? 0, {
      duration: 0.8,
      ease: EASE,
      onUpdate: (value) => now.setAttribute("width", String(value)),
    });
    before = now;
  });
}

/* Reveals. Only what is below the window when the page opens is hidden first. */

const below = (element: Element) => element.getBoundingClientRect().top > innerHeight * 0.92;

function reveal(
  elements: HTMLElement[],
  from: Record<string, unknown>,
  to: Record<string, unknown>,
) {
  elements.filter(below).forEach((element) => {
    const nth = [...(element.parentElement?.children ?? [])].indexOf(element);
    animate(element, from as never, { duration: 0 });
    inView(
      element,
      () => {
        animate(element, to as never, { duration: 0.8, delay: (nth % 5) * 0.07, ease: EASE });
      },
      { amount: 0.2 },
    );
  });
}

const RISE = [
  { opacity: 0, y: 22 },
  { opacity: 1, y: 0 },
] as const; // prettier-ignore
reveal(all("[data-reveal], .install li, .rules li, .index li, .highlights > li"), ...RISE);
/** Bags are hung up one after the other. */
reveal(all(".hooks li, .hooks p"), { opacity: 0, y: -26 }, { opacity: 1, y: 0 });

/** Lines draw themselves when their figure comes into view. */
function lines(figure: HTMLElement, parts: HTMLElement[], step: number): void {
  if (!below(figure)) return;
  const flat = parts.map((part) => part.offsetWidth > part.offsetHeight);
  parts.forEach((part, n) => {
    animate(part, flat[n] ? { scaleX: 0 } : { scaleY: 0 }, { duration: 0 });
  });
  inView(
    figure,
    () => {
      parts.forEach((part, n) => {
        const to = flat[n] ? { scaleX: 1 } : { scaleY: 1 };
        animate(part, to, { duration: 0.5, delay: n * step, ease: "easeInOut" });
      });
    },
    { amount: 0.35 },
  );
}
for (const hooks of all(".hooks")) lines(hooks, all(".bar", hooks), 0);
for (const row of all(".trace")) lines(row, all("i", row), 0);

/** A sentence that fills with ink, word by word, as it moves up. */
for (const text of all("[data-ink]")) {
  const words = [...text.children];
  text.classList.add("dry");
  scroll(
    (progress: number) => {
      words.forEach((word, n) => {
        word.classList.toggle("wet", progress > n / words.length);
      });
    },
    { target: text, offset: ["start 0.85", "end 0.72"] },
  );
}

/** Windows in the showcase lie at different depths. */
for (const deck of all(".deck")) {
  const depth = [14, -18, -44];
  const shots = all(".shot", deck);
  scroll(
    (progress: number) => {
      const wide = innerWidth > 760;
      shots.forEach((shot, n) => {
        shot.style.translate = wide ? `0 ${(0.5 - progress) * -(depth[n] ?? 0) * 2}px` : "";
      });
    },
    { target: deck, offset: ["start end", "end start"] },
  );
}

for (const root of all(".flow")) flow(root);
for (const root of all(".budget")) budget(root);
