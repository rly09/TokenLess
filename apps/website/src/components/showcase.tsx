/** The real applications. The pictures come from `npm run capture`. */

import { source } from "../site.ts";
import { Shot } from "./parts.tsx";

const FRONT = [
  {
    id: "desktop",
    name: "Desktop app",
    shot: "desktop-workspace",
    doc: "DESKTOP_APP",
    text: "Every passage opens at its page.",
    alt: "Desktop application: a question, numbered passages from two PDFs, and the page of the second passage with the passage marked.",
  },
  {
    id: "browser",
    name: "Browser extension",
    shot: "panel-inserted",
    doc: "BROWSER_EXTENSION",
    text: "Beside ChatGPT, Claude, Gemini and Perplexity.",
    alt: "Side panel after the click: “Inserted. Review it in Claude and send it yourself.”",
  },
  {
    id: "packs",
    name: "Context pack",
    shot: "panel-pack",
    doc: "CONTEXT_PACKS",
    text: "Decisions, with reasons and sources.",
    alt: "A pack in the side panel. Goal, requirements and decisions are marked as always included.",
  },
] as const;

/** Three windows on top of each other. The chosen one comes to the front. */
export function Showcase() {
  return (
    <div class="showcase choice">
      <fieldset>
        <legend>Look at the</legend>
        {FRONT.map((one, number) => (
          <label key={one.id}>
            <input type="radio" name="showcase" value={one.id} checked={number === 0} />
            <span>{one.name}</span>
          </label>
        ))}
      </fieldset>
      <div class="views captions">
        {FRONT.map((one) => (
          <p key={one.id}>
            {one.text} <a href={source(`docs/${one.doc}.md`)}>More</a>
          </p>
        ))}
      </div>
      <div class="deck">
        {FRONT.map((one) => (
          <div key={one.id} data-front={one.id}>
            <Shot name={one.shot} alt={one.alt} />
          </div>
        ))}
      </div>
    </div>
  );
}
