import { demo } from "../components/demo.tsx";
import { Layout } from "../components/layout.tsx";
import { Command, PageHead, Section, Shot } from "../components/parts.tsx";

const { by_hand: hand } = demo;
const text = hand.render.slice(hand.render.indexOf("# Offline")).split("\n").slice(0, 8).join("\n");

export function HowItWorks() {
  return (
    <Layout
      path="/how-it-works"
      title="How it works"
      description="The complete Pannier workflow with real commands and their output: import a conversation export, search it, build a context pack, and hand it to the next AI tool."
    >
      <PageHead title="From an old chat to the next one">
        <p>
          <a href="/docs#install">Install Pannier</a>, then follow four steps.
        </p>
      </PageHead>

      <Section
        id="import"
        title="1. Import"
        line="Pannier reads the data export of ChatGPT or Claude."
      >
        <Command
          run="pannier chats import chatgpt-export.zip"
          output={demo.import.split("\n")[0] ?? ""}
        />
        <p class="small">
          How to get it from <a href="https://help.openai.com/en/articles/7260999">ChatGPT</a> and{" "}
          <a href="https://support.claude.com/en/articles/9450526">Claude</a>. Tested with made-up
          exports only.
        </p>
      </Section>

      <Section id="search" title="2. Search" line="Type a question in your own words.">
        <Command
          run={`pannier chats search "${demo.question}"`}
          output={demo.search.split("\n").slice(0, 3).join("\n")}
        />
      </Section>

      <Section
        id="organize"
        title="3. Make a pack"
        line="Start with a message, then add a decision and a PDF."
      >
        <Command
          run={`pannier chats pack ${hand.reference} --save --title "Offline sync"`}
          output={hand.save.slice(hand.save.indexOf("Saved")).split("\n")[0] ?? ""}
        />
        <Command
          run={`pannier pack add ${hand.id} --decision "Keep the records in SQLite, not in JSON files"`}
        />
        <Command
          run={`pannier pack add ${hand.id} --pdf sync-protocol.pdf --question "device offline more than 30 days" --evidence-budget 420`}
        />
      </Section>

      <Section
        id="transfer"
        title="4. Hand it over"
        line="In the browser, you choose the parts and read the text before you insert it."
      >
        <div class="row">
          <Shot
            name="panel-pack"
            alt="A pack in the side panel, with check boxes for the parts that can be left out."
          />
          <Shot
            name="panel-preview"
            alt="The next view: the exact text of the pack, its size, and the button “Insert into Chat”."
          />
        </div>
        <h3>In a coding agent</h3>
        <Command
          run={
            'claude mcp add pannier -- "$(command -v pannier-mcp)" --allow "$HOME/Documents" --packs default'
          }
        />
        <h3>Everywhere else</h3>
        <Command run={`pannier pack render ${hand.id} --budget 4000`} output={text} />
      </Section>
    </Layout>
  );
}
