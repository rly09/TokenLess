import { Layout } from "../components/layout.tsx";
import { Command, PageHead, Section } from "../components/parts.tsx";
import { source } from "../site.ts";

type Entry = [file: string, name: string];
const GROUPS: { name: string; entries: Entry[] }[] = [
  {
    name: "Using Pannier",
    entries: [
      ["docs/CONTEXT_PACKS.md", "Context packs"],
      ["docs/CONVERSATIONS.md", "Imported conversations"],
      ["docs/BROWSER_EXTENSION.md", "Browser extension"],
      ["docs/DESKTOP_APP.md", "Desktop application"],
      ["docs/MCP_SERVER.md", "MCP server"],
      ["docs/PLATFORM_SUPPORT.md", "Platform support"],
    ],
  },
  {
    name: "Building on it",
    entries: [
      ["docs/PYTHON_API.md", "Python API"],
      [
        "packages/context/src/tokenless_context/schema/context-pack-1.json",
        "Schema of a context pack",
      ],
      ["docs/DATA_MODELS.md", "Data models"],
      ["integrations/skills/tokenless/SKILL.md", "Skill for agents"],
    ],
  },
  {
    name: "How it is made",
    entries: [
      ["docs/ARCHITECTURE.md", "Architecture"],
      ["docs/CORE_ENGINE.md", "Core engine"],
      ["docs/CONTEXT_ENGINE.md", "Context engine"],
      ["docs/SECURITY_PRIVACY.md", "Security and privacy"],
      ["docs/DECISIONS.md", "Decisions"],
      ["docs/GLOSSARY.md", "Glossary"],
    ],
  },
  {
    name: "Measurements and tests",
    entries: [
      ["docs/RETRIEVAL_EVALUATION.md", "Retrieval"],
      ["docs/PARSER_VALIDATION.md", "PDF parser"],
      ["docs/LAYOUT_VALIDATION.md", "Page layout"],
      ["docs/TOKEN_BENCHMARKING.md", "Token counts"],
      ["docs/TESTING_STRATEGY.md", "Testing"],
    ],
  },
];

export function Docs() {
  return (
    <Layout
      path="/docs"
      title="Documentation"
      description="Install Pannier and find its documentation: context packs, conversation import, browser extension, desktop application, MCP server, Python API and architecture."
    >
      <PageHead title="Documentation" />

      <Section id="install" title="Install" line="You need Git and Python 3.11 or newer.">
        <ol class="install">
          <li>
            <h3>Get the code and build it</h3>
            <Command run="git clone https://github.com/rly09/TokenLess.git && cd TokenLess" />
            <Command run="python3 -m pip wheel --no-deps -w dist packages/core packages/context packages/mcp" />
          </li>
          <li>
            <h3>Install it</h3>
            <Command run="python3 -m venv pannier-env && source pannier-env/bin/activate" />
            <Command run={'python -m pip install --find-links dist "tokenless-mcp[semantic]"'} />
            <p class="small">
              On Windows, activate it with <code>pannier-env\Scripts\activate</code>.
            </p>
          </li>
          <li>
            <h3>Download the tokenizer and search model</h3>
            <Command run="pannier setup" />
          </li>
          <li>
            <h3>Check the installation</h3>
            <Command run="pannier doctor" />
          </li>
          <li>
            <h3>Add what you want</h3>
            <p>
              <a href={source("docs/BROWSER_EXTENSION.md")}>Browser extension</a>,{" "}
              <a href={source("docs/DESKTOP_APP.md")}>desktop app</a>,{" "}
              <a href={source("docs/MCP_SERVER.md")}>MCP server</a>
            </p>
          </li>
        </ol>
      </Section>

      <Section title="Read more" line="These pages are on GitHub.">
        <div class="index">
          {GROUPS.map((group) => (
            <div key={group.name}>
              <h3>{group.name}</h3>
              <ul>
                {group.entries.map(([file, name]) => (
                  <li key={file}>
                    <a href={source(file)}>{name}</a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </Section>
    </Layout>
  );
}
