import type { ComponentChildren } from "preact";
import { demo } from "../components/demo.tsx";
import { Layout } from "../components/layout.tsx";
import { Command, PageHead, Shot } from "../components/parts.tsx";

const { by_hand: hand } = demo;

function Step({ id, name, children }: { id: string; name: string; children: ComponentChildren }) {
  return (
    <li id={id} class="step">
      <h2>{name}</h2>
      <div class="step-body">{children}</div>
    </li>
  );
}

export function HowItWorks() {
  return (
    <Layout
      path="/how-it-works"
      title="How it works"
      description="The complete TokenLess workflow with real commands and their output: import a conversation export, search it, build a context pack, and hand it to the next AI tool."
    >
      <PageHead title="From an old chat to the next AI tool">
        <p>
          A made-up project, with real output, shortened.{" "}
          <a href="/docs#install">Install TokenLess</a> to follow along.
        </p>
      </PageHead>

      <ol class="wide walk">
        <Step id="import" name="Import">
          <p>
            Ask <a href="https://help.openai.com/en/articles/7260999">ChatGPT</a> or{" "}
            <a href="https://support.claude.com/en/articles/9450526">Claude</a> for your export.
            Keep the ZIP as it is.
          </p>
          <Command
            run="tokenless chats import chatgpt-export.zip"
            output={demo.import.split("\n")[0] ?? ""}
          />
          <p class="note">Tested with made-up files, not with real exports. Compare the counts.</p>
        </Step>

        <Step id="search" name="Search">
          <p>Each result starts with its reference: conversation and message.</p>
          <Command
            run={`tokenless chats search "${demo.question}"`}
            output={demo.search.split("\n").slice(0, 6).join("\n")}
          />
        </Step>

        <Step id="organize" name="Organize">
          <p>Save the message as a quote.</p>
          <Command
            run={`tokenless chats pack ${hand.reference} --save --title "Offline sync"`}
            output={hand.save.slice(hand.save.indexOf("Saved")).split("\n")[0] ?? ""}
          />
          <p>Add what you decided.</p>
          <Command
            run={`tokenless pack add ${hand.id} --decision "Keep the records in SQLite, not in JSON files"`}
            output={hand.add}
          />
          <p>Quote a PDF, with its pages.</p>
          <Command
            run={`tokenless pack add ${hand.id} --pdf sync-protocol.pdf --question "device offline more than 30 days" --evidence-budget 420`}
          />
          <h3>Without an export</h3>
          <p>
            <code>tokenless pack form</code> prints a request for the AI. Save its answer, make a
            pack from it, and check it: an AI can forget something.
          </p>
          <Command run="tokenless pack create --form reply.md --platform chatgpt" />
        </Step>

        <Step id="transfer" name="Transfer">
          <h3>In the browser</h3>
          <p>Choose the pack, read the preview, click “Insert into Chat”. You send it.</p>
          <div class="pair">
            <Shot
              name="panel-packs"
              alt="Side panel with a list of three context packs and a search field."
            />
            <Shot
              name="panel-inserted"
              alt="Side panel after inserting: “Inserted. Review it in Claude and send it yourself.”"
            />
          </div>
          <h3>In a coding agent</h3>
          <p>Allow the packs, then ask the agent to load one.</p>
          <Command
            run={
              'claude mcp add tokenless -- "$(command -v tokenless-mcp)" --allow "$HOME/Documents" --packs default'
            }
          />
          <h3>Everywhere else</h3>
          <p>Print the text and paste it.</p>
          <Command run={`tokenless pack render ${hand.id} --budget 4000`} output={hand.render} />
        </Step>
      </ol>

      <section class="wide split">
        <h2>What TokenLess never does</h2>
        <ul class="rules">
          <li>Summarise your text</li>
          <li>Drop a goal, a requirement or a decision to fit a budget</li>
          <li>Turn the answer of an AI into a fact</li>
          <li>Change your files</li>
          <li>Send a message for you</li>
        </ul>
      </section>
    </Layout>
  );
}
