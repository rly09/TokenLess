/** Three small pictures of what a pack does. The numbers and texts come from src/data/demo.json. */

import type { ComponentChildren } from "preact";
import { demo, KINDS } from "./demo.tsx";

const PARTS = [
  ...demo.entries
    .filter((entry) => entry.status === "active")
    .map(({ id, kind }) => ({ id, kind: KINDS[kind] ?? kind })),
  ...demo.evidence.map(({ id }) => ({ id, kind: "Quote" })),
];
const LARGEST = Math.max(...demo.renders.map((one) => one.budget));
const text = (id: string) =>
  [...demo.entries, ...demo.evidence].find((one) => one.id === id)?.text ?? "";

/** What a budget has room for. The style sheet shows the chosen one, without a script. */
function Budget() {
  const outside = (id: string) =>
    demo.renders
      .filter((one) => one.left_out.some((item) => item.id === id))
      .map((one) => `out-${one.budget}`)
      .join(" ");
  return (
    <div class="budget choice">
      <fieldset>
        <legend>Token budget</legend>
        {demo.renders.map(({ budget }) => (
          <label key={budget}>
            <input type="radio" name="budget" value={budget} checked={budget === 450} />
            <span>{budget}</span>
          </label>
        ))}
      </fieldset>
      <div class="results" role="status">
        {demo.renders.map((one) => (
          <div class="result" data-budget={one.budget} key={one.budget}>
            <svg viewBox={`0 0 ${LARGEST} 12`} preserveAspectRatio="none" aria-hidden="true">
              <rect class="room" width={one.budget} height="12" />
              <rect class="used" width={one.tokens} height="12" />
            </svg>
            <p>
              {one.tokens
                ? `${one.tokens} of ${one.budget} tokens, estimated`
                : `Too small: the rules need ${one.needed}`}
            </p>
          </div>
        ))}
      </div>
      <ul class="parts">
        {PARTS.map((part) => (
          <li key={part.id} class={outside(part.id)}>
            {part.kind}
          </li>
        ))}
      </ul>
    </div>
  );
}

type Props = { title: string; line: string; children: ComponentChildren };

const Highlight = ({ title, line, children }: Props) => (
  <li>
    <h3>{title}</h3>
    <p>{line}</p>
    {children}
  </li>
);

export const Highlights = () => (
  <ul class="highlights">
    <Highlight title="Fits your token budget" line="Goals, rules and decisions always stay.">
      <Budget />
    </Highlight>
    <Highlight title="Keeps the source" line="Every quote names its page or message.">
      <div class="trace">
        <p class="claim">{text("e6")}</p>
        <i aria-hidden="true" />
        <blockquote>
          <p>{text("v1")}</p>
          <footer>sync-protocol.pdf, page 2</footer>
        </blockquote>
      </div>
    </Highlight>
    <Highlight title="Works with coding agents" line="Through a local MCP server.">
      <div class="trace">
        <p class="claim">Only the folders and packs you allow</p>
        <i aria-hidden="true" />
        <p class="ends">
          <span>Claude Code</span> <span>Codex</span>
        </p>
      </div>
    </Highlight>
  </ul>
);
