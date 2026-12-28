/** Import, search, organize, transfer: four scenes with what TokenLess really stored and found. */

import type { ComponentChildren } from "preact";
import { demo, Hits } from "./demo.tsx";
import { Mark, Shot } from "./parts.tsx";

const found = demo.searches[0]?.messages.slice(0, 3) ?? [];
const decision = demo.entries.find((one) => one.id === "e5")?.text;

const STORED = [
  ["Storage for the offline app", "ChatGPT"],
  ["Two people edit the same form", "ChatGPT"],
  ["Release notes for Fieldbook 0.8", "Claude"],
];

type StepProps = { id: string; name: string; text: string; children: ComponentChildren };

const Step = ({ id, name, text, children }: StepProps) => (
  <li id={id}>
    <div class="step-text">
      <h2>
        <a href={`#${id}`}>{name}</a>
      </h2>
      <p>{text}</p>
    </div>
    <div class={`scene ${id}`}>{children}</div>
  </li>
);

export function Flow() {
  return (
    <ol class="flow-steps">
      <Step id="import" name="Import" text="An export of ChatGPT or Claude.">
        <ul class="files">
          <li>chatgpt-export.zip</li>
          <li>claude-export.zip</li>
        </ul>
        <ul class="stored">
          {STORED.map(([title, tool]) => (
            <li key={title}>
              <strong>{title}</strong> <span>{tool}</span>
            </li>
          ))}
        </ul>
      </Step>
      <Step id="search" name="Search" text="In your own words.">
        <p class="asked">
          <span>{demo.question}</span>
        </p>
        <Hits question={demo.question} messages={found} />
      </Step>
      <Step id="organize" name="Organize" text="Into a pack, with its source.">
        <blockquote>
          <p>{found[0]?.excerpt}</p>
          <footer>ChatGPT, message 6</footer>
        </blockquote>
        <div class="made">
          <Mark size={40} />
          <p>
            <span class="kind">Decision</span> {decision}
          </p>
          <p>
            <span class="kind">Quoted evidence</span> Storage for the offline app
          </p>
        </div>
      </Step>
      <Step id="transfer" name="Transfer" text="You read it. You press send.">
        <Shot
          name="panel-preview"
          alt="Side panel with the exact text of a pack and the button “Insert into Chat”."
        />
        <Shot
          name="panel-inserted"
          alt="The same panel after the click: “Inserted. Review it in Claude and send it yourself.”"
        />
      </Step>
    </ol>
  );
}
