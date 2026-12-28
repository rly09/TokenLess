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

/** The lower half of these is empty, and is cut off on a phone. */
const SHORT = new Set(["panel-packs", "panel-search"]);

/** The mark in the colour of the text around it. brand/README.md: in multiples of 8 px. */
export const Mark = ({ size }: { size: number }) => (
  <svg class="mark" width={size} height={size} viewBox="0 0 16 16" aria-hidden="true">
    <path d="M0 0L16 0L16 4L10 4L10 10L6 10L6 4L0 4zM0 6L4 6L4 12L16 12L16 16L0 16z" />
  </svg>
);

type ShotProps = {
  name: keyof typeof SHOTS;
  alt: string;
  /** Visible without scrolling, so it is loaded at once. */
  first?: boolean;
};

/** A picture of the real application, in the theme of the reader. `npm run capture` makes them. */
export function Shot({ name, alt, first }: ShotProps) {
  const size = SHOTS[name];
  return (
    <figure class={`shot ${name.split("-")[0]}${SHORT.has(name) ? " short" : ""}`}>
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset={asset(`${name}-dark.webp`)} />
        <img
          src={asset(`${name}-light.webp`)}
          alt={alt}
          width={size.width}
          height={size.height}
          loading={first ? "eager" : "lazy"}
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

export function PageHead({ title, children }: { title: string; children: ComponentChildren }) {
  return (
    <header class="wide page-head">
      <h1>{title}</h1>
      <div class="lead">{children}</div>
    </header>
  );
}
