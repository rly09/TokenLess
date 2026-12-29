/** The Context Playground: a real pack, written out like the document it is.
 *
 *  The parts that Pannier always hands over are plain text. The others have a check box, as in the
 *  side panel. It works without a script: the style sheet strikes out what stays behind, counts the
 *  rest, and shows the sentence for the chosen tool. */

import type { ComponentChildren } from "preact";
import { demo } from "./demo.tsx";

const text = (id: string) => demo.entries.find((one) => one.id === id)?.text ?? "";
const quote = (id: string) => demo.evidence.find((one) => one.id === id)?.text ?? "";

/** A text with the marker over the words that connect a decision with its source. */
function Marked({ whole, over }: { whole: string; over: string }) {
  const [before, after] = whole.split(over);
  if (after === undefined) throw new Error(`"${over}" is not in "${whole}"`);
  return (
    <>
      {before}
      <mark>{over}</mark>
      {after}
    </>
  );
}

/** The sentence of the chat that a decision rests on, taken word for word. */
const because = quote("v3").match(/A transaction.*?\./)?.[0] ?? "";

/** The opening: a message of an old chat, and the decision in the pack that rests on it. */
export const Example = () => (
  <figure class="example">
    <blockquote>
      <p>
        <Marked whole={because} over="a crash during a write cannot damage earlier records" />
      </p>
    </blockquote>
    <p class="from">ChatGPT, message 6</p>
    <div class="kept">
      <p>
        <Marked whole={text("e5")} over="SQLite, not in JSON files" />
      </p>
      <p class="from">Your decision</p>
    </div>
  </figure>
);

type PartProps = { from?: string; choice?: string; children: ComponentChildren };

/** One part of the pack, and in the margin where it comes from. */
const Part = ({ from, choice, children }: PartProps) => (
  <li>
    {choice ? (
      <label>
        <input type="checkbox" name="part" value={choice} checked />
        <span>{children}</span>
      </label>
    ) : (
      <p>{children}</p>
    )}
    {from ? <small>{from}</small> : null}
  </li>
);

const Group = ({ name, children }: { name: string; children: ComponentChildren }) => (
  <div class="group">
    <h4>{name}</h4>
    <ul>{children}</ul>
  </div>
);

const CHATS = ["Claude", "ChatGPT", "Gemini", "Perplexity"];
const CHAT = "ChatGPT, message 6";
const PDF = "sync-protocol.pdf, page 2";

export const Pack = () => (
  <figure class="pack">
    <h3 class="title">Offline sync for Fieldbook</h3>
    <Group name="Goal">
      <Part>{text("e1")}</Part>
    </Group>
    <Group name="Decisions">
      <Part from={CHAT}>
        <Marked whole={text("e5")} over="SQLite, not in JSON files" />
      </Part>
      <Part from={PDF}>
        <Marked whole={text("e6")} over="a counter on each device" />
      </Part>
    </Group>
    <Group name="Next step">
      <Part choice="step">{text("e8")}</Part>
    </Group>
    <Group name="Code">
      <Part choice="code">
        <code>sync/merge.py</code>, {text("e9").split("\n").length} lines
      </Part>
    </Group>
    <Group name="Quotes">
      <Part choice="chat" from={CHAT}>
        <q>
          <Marked whole={because} over="a crash during a write cannot damage earlier records" />
        </q>
      </Part>
      <Part choice="clocks" from={PDF}>
        <q>
          <Marked whole={quote("v1")} over="clocks in the field have differed" />
        </q>
      </Part>
    </Group>
    <figcaption>
      <p class="count">
        <span>of 7 parts go along</span>
      </p>
      <fieldset>
        <legend>Continue in</legend>
        {[...CHATS, "Claude Code"].map((name, number) => (
          <label key={name}>
            <input type="radio" name="tool" value={name} checked={number === 0} />
            {name}
          </label>
        ))}
      </fieldset>
      <div class="ways">
        {CHATS.map((name) => (
          <p key={name}>The side panel puts it into the message box of {name}.</p>
        ))}
        <p>Claude Code loads it through the local MCP server.</p>
      </div>
    </figcaption>
  </figure>
);
