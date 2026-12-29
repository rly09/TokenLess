import type { ComponentChildren } from "preact";
import { asset } from "../site.ts";

const PANEL = { width: 380, height: 720 };
const WINDOW = { width: 1280, height: 800 };
export const SHOTS = {
  "panel-packs": PANEL,
  "panel-search": PANEL,
  "panel-pack": PANEL,
  "panel-preview": PANEL,
  "panel-inserted": PANEL,
  "desktop-library": WINDOW,
  "desktop-search": WINDOW,
  "desktop-workspace": WINDOW,
};

type ShotProps = { name: keyof typeof SHOTS; alt: string };

/** A picture of the real application, in the theme of the reader. `npm run capture` makes them. */
export function Shot({ name, alt }: ShotProps) {
  const size = SHOTS[name];
  return (
    <figure class={`shot ${name.split("-")[0]}`}>
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset={asset(`${name}-dark.webp`)} />
        <img
          src={asset(`${name}-light.webp`)}
          alt={alt}
          width={size.width}
          height={size.height}
          loading="lazy"
          decoding="async"
        />
      </picture>
    </figure>
  );
}

/** A command, with what it prints. The script adds a button that copies the command. */
export function Command({ run, output }: { run: string; output?: string }) {
  return (
    <div class="command">
      <div class="run" data-copy={run}>
        <pre>
          <code>
            {/* The name of an option must not break after its hyphens. */}
            {run
              .split(/( --[\w-]+)/)
              .map((part) =>
                part.startsWith(" --") ? [" ", <span key={part}>{part.trim()}</span>] : part,
              )}
          </code>
        </pre>
      </div>
      {output ? (
        <div class="output">
          <pre>
            <samp>{output}</samp>
          </pre>
        </div>
      ) : null}
    </div>
  );
}

type SectionProps = {
  id?: string;
  title: string;
  /** One short sentence. What needs more words belongs into the documentation. */
  line?: string;
  /** The content is below the title and not beside it. */
  wide?: boolean;
  children: ComponentChildren;
};

/** A title on the left, and what it is about on the right. */
export const Section = ({ id, title, line, wide, children }: SectionProps) => (
  <section class={`wide part${wide ? " below" : ""}`} id={id}>
    <div class="heading">
      <h2>{title}</h2>
      {line ? <p>{line}</p> : null}
    </div>
    <div class="body">{children}</div>
  </section>
);

export function PageHead({ title, children }: { title: string; children?: ComponentChildren }) {
  return (
    <header class="wide page-head">
      <h1>{title}</h1>
      {children ? <div class="lead">{children}</div> : null}
    </header>
  );
}
