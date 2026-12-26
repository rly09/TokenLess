import type { ServiceError } from "../service.ts";
import type { App, View } from "./app.ts";
import { h } from "./dom.ts";

export function showConnection(app: App, error: ServiceError): View {
  const missing = error.code === "NOT_INSTALLED";
  const again = h("button", { type: "button", class: "button primary" }, "Try again");
  again.addEventListener("click", () => {
    again.disabled = true; // the first start of a program can take some seconds
    again.textContent = "Connecting…";
    void app.library();
  });
  return {
    view: [
      h(
        "section",
        { class: "welcome", role: "alert" },
        h("h1", {}, missing ? "Connect TokenLess" : "No connection to TokenLess"),
        h("p", {}, error.message),
        h("h2", {}, missing ? "Connect it once, in a terminal" : "Check it in a terminal"),
        h("pre", {}, missing ? "tokenless browser install" : "tokenless browser status"),
        h(
          "p",
          { class: "faint" },
          missing
            ? "The panel then starts TokenLess by itself. Everything stays on this computer."
            : "Your stored packs are not affected. Files that were open must be opened again.",
        ),
        again,
      ),
    ],
    foot: [],
  };
}
