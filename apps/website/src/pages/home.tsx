import { demo, Hits } from "../components/demo.tsx";
import { Layout } from "../components/layout.tsx";
import { Example, Pack } from "../components/pack.tsx";
import { Section, Shot } from "../components/parts.tsx";
import { PURPOSE } from "../site.ts";

export function Home() {
  return (
    <Layout
      path="/"
      description="Pannier keeps the goals, decisions and sources of a project on your computer and puts them into the next chat when you change AI tools. Free and open source."
    >
      <section class="wide hero">
        <h1>{PURPOSE}</h1>
        <div class="opening">
          <p class="lead">
            Pannier keeps your decisions, and the messages behind them, on your computer.
          </p>
          <a class="button" href="/docs#install">
            Install Pannier
          </a>
          <p class="small">Free. The apps run on macOS.</p>
        </div>
        <Example />
      </section>

      <Section
        title="Choose what goes along"
        line="Untick what the next tool does not need. Try it with this made-up project."
      >
        <Pack />
      </Section>

      <Section title="Search your old chats" line="Import them from ChatGPT or Claude.">
        <p class="asked">{demo.question}</p>
        <Hits question={demo.question} messages={demo.searches[0]?.messages.slice(0, 2) ?? []} />
      </Section>

      <Section title="Insert it with one click" line="You read it first, and you press send.">
        <Shot
          name="panel-inserted"
          alt="The side panel after the click: “Inserted. Review it in Claude and send it yourself.”"
        />
      </Section>

      <Section title="Ask your PDFs" line="Every passage opens at its page." wide>
        <Shot
          name="desktop-workspace"
          alt="Desktop application: a question, numbered passages from two PDFs, and the page of the second passage with the passage marked."
        />
      </Section>
    </Layout>
  );
}
