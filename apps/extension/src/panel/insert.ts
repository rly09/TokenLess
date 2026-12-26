/** "Insert into Chat" below the preview. It shows what is known about the tab beside the panel, and
 *  puts exactly the previewed text into the message box, only after a click. */

import type { Mode, PageAnswer } from "../sites/page.ts";
import type { Site } from "../sites/site.ts";
import { allow, forget, insert, look, type Seen, SITES, see, watch } from "../sites/tab.ts";
import { h } from "./dom.ts";

const TRIES = 10; // a website may draw its message box some seconds after it was opened
const PAUSE = 500; // milliseconds

const either = (sites: readonly Site[]) =>
  new Intl.ListFormat("en-GB", { type: "disjunction" }).format(sites.map((site) => site.name));

type Tone = "idle" | "ready" | "done" | "failed";

export function insertion(text: string) {
  const dot = h("i", { class: "dot", "aria-hidden": "true" });
  const label = h("strong", {});
  const detail = h("span", {});
  const status = h("p", { class: "site", role: "status" }, dot, h("span", {}, label, " ", detail));
  const button = h("button", { type: "button", class: "button primary" }, "Insert into Chat");
  const choices = h("div", { class: "actions choices" });
  const access = h("p", { class: "access" });
  let seen: Seen = { kind: "other" };
  let place = ""; // tab and address that the shown state is about
  let settled = false; // a result or a question stays until the user goes elsewhere
  let busy = false;
  let turn = 0;

  const show = (tone: Tone, title: string, more: string, usable = false) => {
    dot.className = `dot ${tone}`;
    label.textContent = `${title}.`;
    detail.textContent = more;
    button.disabled = !usable || text === "";
    choices.replaceChildren();
  };
  const settle = (...state: Parameters<typeof show>) => {
    show(...state);
    settled = true;
  };
  const choose = (...options: [string, () => void][]) =>
    choices.replaceChildren(
      ...options.map(([name, click]) =>
        h("button", { type: "button", class: "button", click }, name),
      ),
    );
  const showAccess = () => {
    access.replaceChildren();
    if (seen.kind !== "site") return;
    const { site } = seen;
    const click = () =>
      void forget(site).catch(() => {
        access.textContent = `The browser kept the access to ${site.name}. Remove it on its page for extensions.`;
      });
    access.append(
      `TokenLess may use ${site.name}. `,
      h("button", { type: "button", class: "link", click }, "Remove access"),
    );
  };

  /** Looks at the tab again. A page is only asked if there is a permission for it already. */
  async function refresh(force = false): Promise<void> {
    if (busy) return;
    const mine = ++turn;
    const found = await see();
    if (mine !== turn || busy) return;
    const now = found.kind === "site" ? `${found.tab} ${found.address}` : JSON.stringify(found);
    if (settled && now === place && !force) return;
    seen = found;
    place = now;
    settled = false;
    showAccess();
    if (found.kind === "other") {
      show("idle", "Website not supported", `Open ${either(SITES)} in this tab, or copy the text.`);
      return;
    }
    if (found.kind === "unknown") {
      show(
        "idle",
        "Permission required",
        `If this tab shows ${either(found.possible)}, click Insert and allow access.`,
        true,
      );
      return;
    }
    const { site, tab } = found;
    show("idle", `${site.name} detected`, "Looking for the message box…");
    for (let tries = 0; tries < TRIES; tries++) {
      if (tries > 0) await new Promise((done) => setTimeout(done, PAUSE));
      if (mine !== turn || busy) return;
      const answer = await look(site, tab).catch((): PageAnswer => "unavailable");
      if (mine !== turn || busy) return;
      if (answer === "ready") {
        show("ready", "Ready to insert", `The message box of ${site.name} was found.`, true);
        return;
      }
      if (tries === 0) unavailable(site);
    }
  }

  function unavailable(site: Site): void {
    show(
      "failed",
      "Composer unavailable",
      `No message box can be used on ${site.name}. Open a chat and close any dialog, or copy the text.`,
    );
    choose(["Check again", () => void refresh(true)]);
  }

  /** The permission must be asked for before anything else happens in the click. */
  async function ask(site: Site): Promise<void> {
    if (busy) return;
    busy = true;
    show("idle", "Permission required", `Answer the question of the browser about ${site.name}.`);
    let allowed = false;
    try {
      allowed = await allow(site);
    } catch {
      // The same as a no.
    }
    busy = false;
    if (!allowed) {
      settle(
        "failed",
        "Permission not given",
        "Nothing was inserted. You can copy the text.",
        true,
      );
      return;
    }
    seen = await see();
    if (seen.kind !== "site" || seen.site !== site) {
      place = "";
      await refresh(true);
      if (seen.kind === "unknown") {
        settle("failed", "Website not supported", `This tab does not show ${site.name}.`, true);
      }
      return;
    }
    place = `${seen.tab} ${seen.address}`;
    showAccess();
    await put("empty");
  }

  async function put(mode: Mode): Promise<void> {
    if (busy || seen.kind !== "site") return;
    const { site, tab } = seen;
    busy = true;
    show("idle", `${site.name} detected`, "Inserting…");
    let answer: PageAnswer | null = null;
    try {
      answer = await insert(site, tab, text, mode);
    } catch {
      // The page was closed or left, or the permission was removed.
    }
    busy = false;
    result(site, answer);
  }

  function result(site: Site, answer: PageAnswer | null): void {
    const again = `Look at ${site.name} before you try again, or copy the text.`;
    if (answer === "inserted") {
      settle("done", "Inserted", `Review it in ${site.name} and send it yourself.`, true);
    } else if (answer === "changed") {
      const more = `${site.name} changed its form. Compare it with the preview, then send it yourself.`;
      settle("done", "Inserted, with differences", more, true);
    } else if (answer === "cut") {
      const more = `${site.name} cut the end off. Undo it or delete it there, then lower the budget.`;
      settle("failed", "Only a part was inserted", more, true);
    } else if (answer === "has_text" || answer === "repeated") {
      const more = "Nothing was changed yet. What should happen?";
      const twice = answer === "repeated";
      settle("idle", twice ? "This context is already there" : "The message box has text", more);
      choose(
        [twice ? "Add again" : "Add below", () => void put("append")],
        ["Replace all", () => void put("replace")],
        ["Cancel", () => void refresh(true)],
      );
      choices.querySelector("button")?.focus();
    } else if (answer === "too_long") {
      const more = `The text is longer than ${site.name} allows. Nothing was inserted. Lower the budget.`;
      settle("failed", "Insertion failed", more);
    } else if (answer === "unavailable") {
      unavailable(site);
      settled = true;
    } else if (answer === "not_taken") {
      const more = `The text is not in the message box. It may be attached as a file. ${again}`;
      settle("failed", "Insertion failed", more, true);
    } else {
      settle("failed", "Insertion failed", `The page has changed. ${again}`, true);
    }
  }

  button.addEventListener("click", () => {
    if (seen.kind === "site") void put("empty");
    else if (seen.kind === "unknown" && seen.possible.length === 1) {
      void ask(seen.possible[0] as Site);
    } else if (seen.kind === "unknown") {
      const { possible } = seen;
      const more = "The browser asks for a permission for this website only.";
      settle("idle", "Which chat does this tab show?", more);
      label.textContent = "Which chat does this tab show?";
      choose(...possible.map((site): [string, () => void] => [site.name, () => void ask(site)]), [
        "Cancel",
        () => void refresh(true),
      ]);
      choices.querySelector("button")?.focus();
    }
  });

  let stop = () => {};
  return {
    button,
    nodes: [status, choices, access],
    start(): void {
      stop = watch((loading) => {
        const isHere = seen.kind === "site" && seen.tab === loading;
        void refresh(isHere);
      });
      void refresh();
    },
    stop(): void {
      turn++;
      stop();
    },
  };
}
