/** Three features, one thing in each. The numbers and texts come from src/data/demo.json. */

import type { ComponentChildren } from "preact";
import { demo } from "./demo.tsx";

const QUOTE = demo.evidence.find((one) => one.id === "v1")?.text ?? "";

/** What a budget has room for. The style sheet shows the chosen one, without a script. */
const Budget = () => (
  <div class="tile budget">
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
          <svg viewBox={`0 0 ${one.budget} 12`} preserveAspectRatio="none" aria-hidden="true">
            <rect class="room" width={one.budget} height="12" />
            <rect class="used" width={one.tokens} height="12" />
          </svg>
          <p class="under">
            {one.tokens
              ? `${one.tokens} of ${one.budget} tokens, estimated`
              : `Too small: the rules need ${one.needed}`}
          </p>
        </div>
      ))}
    </div>
  </div>
);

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
      <blockquote class="tile">
        <p>{QUOTE}</p>
        <footer>
          sync-protocol.pdf, <mark>page 2</mark>
        </footer>
      </blockquote>
    </Highlight>
    <Highlight title="Works with coding agents" line="Through a local MCP server.">
      <div class="tile">
        <ul class="agents">
          <li>Claude Code</li>
          <li>Codex</li>
        </ul>
        <p class="under">Only the folders and packs you allow</p>
      </div>
    </Highlight>
  </ul>
);
