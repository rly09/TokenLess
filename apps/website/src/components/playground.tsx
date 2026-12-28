/** The Context Playground: eight parts of a real pack, to be collected, put in order and handed over.
 *
 *  The pack has the geometry of the mark: a square of three by three cells, eight used and one left
 *  open, in the middle of the right side. The context leaves through it. src/client/playground.ts
 *  adds the movement. Without it, the finished pack is shown. */

import { demo, KINDS } from "./demo.tsx";

const PIECES = demo.entries
  .filter((one) => one.status === "active")
  .map(({ id, kind, text }) => ({
    id,
    kind: KINDS[kind] ?? kind,
    text: kind === "code" ? "sync/merge.py" : text,
  }));
const TOOLS = ["Claude", "ChatGPT", "Gemini", "Perplexity", "Claude Code"];

/** The pack again, small: one cell for each part that has arrived. */
const Copy = ({ full }: { full: boolean }) => (
  <svg class="copy-of-pack" viewBox="0 0 40 40" width="40" height="40" aria-hidden="true">
    {[0, 1, 2, 3, 4, 6, 7, 8].map((cell) => (
      <rect
        key={cell}
        class={full ? "in" : undefined}
        x={(cell % 3) * 14}
        y={Math.floor(cell / 3) * 14}
        width="12"
        height="12"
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
      <ul class="cells">
        {PIECES.map((piece) => (
          <li key={piece.id}>
            <button type="button" class="piece in" aria-pressed="true">
              <strong>{piece.kind}</strong> <span>{piece.text}</span>
            </button>
          </li>
        ))}
      </ul>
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
