import { Flow } from "../components/flow.tsx";
import { Highlights } from "../components/highlights.tsx";
import { Layout } from "../components/layout.tsx";
import { Command } from "../components/parts.tsx";
import { Playground } from "../components/playground.tsx";
import { Showcase } from "../components/showcase.tsx";
import { LICENSE, REPOSITORY, source } from "../site.ts";

const words = (text: string) => text.split(" ").map((word) => <span key={word}>{word} </span>);

export function Home() {
  return (
    <Layout
      path="/"
      description="TokenLess is a local-first context layer for AI tools. It keeps goals, decisions and sources on your computer and carries them from one AI tool to the next."
    >
      <section class="wide hero">
        <div class="opening">
          <h1>
            <span>Your context.</span> <span>Across every AI.</span>
          </h1>
          <div class="intro">
            <p class="lead">One pack on your computer, for every AI tool you use.</p>
          </div>
        </div>
        <Playground />
      </section>

      <section class="wide statement">
        <h2 data-ink>{words("ChatGPT knows why you chose SQLite. Claude does not.")}</h2>
      </section>

      <section class="flow" aria-label="From an old chat to a new one">
        <div class="wide">
          <Flow />
        </div>
      </section>

      <section class="wide" id="features">
        <div class="heading" data-reveal>
          <h2>Features</h2>
        </div>
        <Showcase />
        <Highlights />
        <p class="note tested">
          The desktop app and the extension were used on macOS only.{" "}
          <a href={source("docs/PLATFORM_SUPPORT.md")}>What was tested</a>
        </p>
      </section>

      <section class="wide local">
        <div class="heading" data-reveal>
          <h2>It stays on your computer</h2>
          <p>No account. No API key. No telemetry.</p>
        </div>
        <div class="house">
          <div class="walls">
            <i class="top-wall" aria-hidden="true" />
            <i class="left-wall" aria-hidden="true" />
            <i class="bottom-wall" aria-hidden="true" />
            <i class="right-wall" aria-hidden="true" />
            <i class="right-wall low" aria-hidden="true" />
            <ul>
              <li>Conversations</li>
              <li>Context packs</li>
              <li>PDFs</li>
              <li>Search</li>
            </ul>
          </div>
          <p class="door">
            <strong>What you hand over</strong> is all that leaves.
          </p>
        </div>
        <p class="note">
          Only <code>tokenless setup</code> goes online, and it asks first. Files are not encrypted.
        </p>
      </section>

      <section class="band solid source">
        <div class="wide">
          <div class="heading" data-reveal>
            <h2>Open source</h2>
            <p>{LICENSE} license, early version</p>
          </div>
          <Command run={`git clone ${REPOSITORY}.git`} />
        </div>
      </section>
    </Layout>
  );
}
