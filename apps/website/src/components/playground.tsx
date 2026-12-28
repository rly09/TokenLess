/** The Context Playground: eight parts of a real pack, to be collected, put in order and handed over.
 *
 *  The pack is the mark, large: a yellow bag that hangs on a rack. A strap leads from it to the
 *  chosen tool. src/client/playground.ts adds the movement. Without it, the full bag is shown. */

import { demo, KINDS } from "./demo.tsx";

const PIECES = demo.entries
  .filter((one) => one.status === "active")
  .map(({ id, kind, text }) => ({
    id,
    kind: KINDS[kind] ?? kind,
    text: kind === "code" ? "sync/merge.py" : text,
  }));
const TOOLS = ["Claude", "ChatGPT", "Gemini", "Perplexity", "Claude Code"];

/** The bag again, small: one field for each part that has arrived. */
const Copy = ({ full }: { full: boolean }) => (
  <svg class="copy-of-pack" viewBox="0 0 40 40" width="44" height="44" aria-hidden="true">
    {PIECES.map((piece, n) => (
      <rect
        key={piece.id}
        class={full ? "in" : undefined}
        x={(n % 2) * 20}
        y={Math.floor(n / 2) * 10}
        width="20.2"
        height="10.2"
      />
    ))}
  </svg>
);

export function Playground() {
  return (
    <figure class="play">
      <svg class="lines" aria-hidden="true">
        <path class="reach" />
        <path class="route" />
      </svg>
      <div class="field">
        <p role="status">Eight parts, one pack.</p>
        <button type="button" class="again" hidden>
          Scatter
        </button>
      </div>
      <div class="rack">
        <ul class="cells">
          {PIECES.map((piece) => (
            <li key={piece.id}>
              <button type="button" class="piece in" aria-pressed="true">
                <strong>{piece.kind}</strong> <span>{piece.text}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
      <fieldset class="tools">
        <legend>Continue in</legend>
        {TOOLS.map((name, number) => (
          <label key={name}>
            <input type="radio" name="tool" value={name} checked={number === 0} />
            <Copy full={number === 0} />
            <span>{name}</span>
          </label>
        ))}
      </fieldset>
    </figure>
  );
}
