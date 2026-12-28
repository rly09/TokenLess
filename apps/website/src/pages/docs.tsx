import { Layout } from "../components/layout.tsx";
import { Command, PageHead } from "../components/parts.tsx";
import { source } from "../site.ts";

type Entry = [file: string, name: string, about: string];
const GROUPS: { name: string; entries: Entry[] }[] = [
  {
    name: "Use it",
    entries: [
      ["docs/CONTEXT_PACKS.md", "Context packs", "Create, check, shorten and hand over a pack"],
      ["docs/CONVERSATIONS.md", "Imported conversations", "Exports of ChatGPT and Claude"],
      ["docs/BROWSER_EXTENSION.md", "Browser extension", "Installation, protocol and threat model"],
      ["docs/DESKTOP_APP.md", "Desktop application", "Library, reader, search and workspace"],
      ["docs/MCP_SERVER.md", "MCP server", "Claude Code, Codex and other clients"],
      ["docs/PLATFORM_SUPPORT.md", "Platform support", "What was tested on which system"],
    ],
  },
  {
    name: "Build on it",
    entries: [
      ["docs/PYTHON_API.md", "Python API", "The public names of the engine, with examples"],
      [
        "packages/context/src/tokenless_context/schema/context-pack-1.json",
        "Schema of a context pack",
        "JSON Schema of version 1.0",
      ],
      ["docs/DATA_MODELS.md", "Data models", "Documents, blocks, passages and sources"],
      [
        "integrations/skills/tokenless/SKILL.md",
        "Skill for agents",
        "When and how to use the tools",
      ],
    ],
  },
  {
    name: "Understand it",
    entries: [
      ["docs/ARCHITECTURE.md", "Architecture", "Layers, stages and process boundaries"],
      ["docs/CORE_ENGINE.md", "Core engine", "From a PDF to clean text with pages"],
      ["docs/CONTEXT_ENGINE.md", "Context engine", "Index, search and selection within a budget"],
      ["docs/SECURITY_PRIVACY.md", "Security and privacy", "Threat model, storage and deletion"],
      ["docs/DECISIONS.md", "Decisions", "Every architecture decision with its reasons"],
      ["docs/GLOSSARY.md", "Glossary", "The words that the documentation uses"],
    ],
  },
  {
    name: "Check it",
    entries: [
      ["docs/RETRIEVAL_EVALUATION.md", "Retrieval", "How often the right passage is found"],
      ["docs/PARSER_VALIDATION.md", "PDF parser", "Results on 54 real documents"],
      ["docs/LAYOUT_VALIDATION.md", "Page layout", "Reading order and tables"],
      ["docs/TOKEN_BENCHMARKING.md", "Token counts", "What is measured and what is estimated"],
      ["docs/TESTING_STRATEGY.md", "Testing", "Levels of tests and release gates"],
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
      <PageHead title="Documentation">
        <p>Install it here. Everything else is in the repository.</p>
      </PageHead>

      <section class="wide split" id="install">
        <div>
          <h2>Install</h2>
          <p class="after">
            From the source code, with Git and Python 3.11 or newer. It is not on PyPI yet.
          </p>
        </div>
        <ol class="install">
          <li>
            <h3>Get the code and build the packages</h3>
            <Command run="git clone https://github.com/rly09/TokenLess.git && cd TokenLess" />
            <Command run="python3 -m pip wheel --no-deps -w dist packages/core packages/context packages/mcp" />
          </li>
          <li>
            <h3>Install them in an environment of their own</h3>
            <Command run="python3 -m venv pannier-env && source pannier-env/bin/activate" />
            <Command run={'python -m pip install --find-links dist "tokenless-mcp[semantic]"'} />
            <p class="note">
              On Windows, activate it with <code>pannier-env\Scripts\activate</code>. The packages
              and the repository still have the former name, TokenLess.
            </p>
          </li>
          <li>
            <h3>Download the tokenizer and the search model</h3>
            <Command run="pannier setup" />
            <p>
              It asks first. Without it, search works by keywords and token counts are estimates.
            </p>
          </li>
          <li>
            <h3>Check the installation</h3>
            <Command run="pannier doctor" />
          </li>
          <li>
            <h3>Add the parts that you want</h3>
            <p>
              The <a href={source("docs/BROWSER_EXTENSION.md")}>browser extension</a> is built with
              Node.js and loaded in Chrome or Brave on macOS. The{" "}
              <a href={source("docs/DESKTOP_APP.md")}>desktop application</a> is one more Python
              package. The <a href={source("docs/MCP_SERVER.md")}>MCP server</a> is already
              installed.
            </p>
          </li>
        </ol>
      </section>

      {GROUPS.map((group) => (
        <section class="wide split" key={group.name}>
          <div>
            <h2>{group.name}</h2>
          </div>
          <ul class="index">
            {group.entries.map(([file, name, about]) => (
              <li key={file}>
                <a href={source(file)}>{name}</a>
                <span>{about}</span>
              </li>
            ))}
          </ul>
        </section>
      ))}

      <section class="wide">
        <p>
          <a href={source("docs/INDEX.md")}>List of all documents</a>
        </p>
      </section>
    </Layout>
  );
}
