<h1>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../brand/logo-on-dark.svg">
  <img src="../brand/logo-on-light.svg" alt="Pannier" width="260">
</picture>
</h1>

**Name:** Pannier, until December 2026 TokenLess (ADR-037)  
**Product category:** Local-first AI document optimization infrastructure  
**Status:** the engine, command line, MCP server and desktop application work and are tested. The packages can be installed and are not
published. Next steps: `PRODUCT_ROADMAP.md`

Pannier is a local-first optimization layer that prepares documents—starting with PDFs—for use with AI assistants and coding agents. Its purpose is to reduce unnecessary model input while preserving the information required to answer the user's question correctly.

Pannier is not merely a PDF-to-Markdown converter. It combines document extraction, structural cleanup, deduplication, indexing, query-aware retrieval, token measurement, and platform-specific integrations.

## Core promise

> Help AI systems do useful work with less unnecessary document context, without silently sacrificing correctness or privacy.

## Product principles

1. **Local-first:** document contents remain on the user's device by default.
2. **Accuracy before compression:** never optimize for a token percentage at the expense of material meaning.
3. **Measured savings:** report measured or clearly labelled estimated token counts; never invent savings.
4. **One engine, many integrations:** browser extensions, MCP, skills, plugins and APIs call the same core.
5. **Platform-aware:** integrations must respect each host's documented capabilities and constraints.
6. **Transparent fallback:** if safe replacement is impossible, preserve the original workflow and offer a compatible fallback.
7. **Source traceability:** retain page and location references so users and agents can inspect original content.
8. **No hidden cloud processing:** disclose any network access and require explicit consent for optional cloud services.

## Repository documentation

- `AGENTS.md` — mandatory instructions for AI coding agents.
- `PROJECT_VISION.md` — vision, users, value proposition and positioning.
- `PRD.md` — product requirements and MVP scope.
- `ARCHITECTURE.md` — system boundaries and data flow.
- `TECH_STACK.md` — proposed stack and decision rationale.
- `CORE_ENGINE.md` — engine responsibilities and interfaces.
- `PYTHON_API.md` — the public interface, the command line and the rules for changes.
- `PRODUCT_ROADMAP.md` — current plan.
- `OPTIMIZATION_STRATEGY.md` — lossless and lossy/query-aware techniques.
- `MCP_SPECIFICATION.md` — MCP server tools and behavior.
- `BROWSER_EXTENSION.md` — browser extension requirements.
- `AGENT_INTEGRATIONS.md` — coding-agent integration strategy.
- `API_SPECIFICATION.md` — local API contracts.
- `DATA_MODELS.md` — canonical data structures.
- `SECURITY_PRIVACY.md` — privacy and threat model.
- `TOKEN_BENCHMARKING.md` — token and answer-quality evaluation.
- `TESTING_STRATEGY.md` — testing levels and release gates.
- `UI_UX_SPECIFICATION.md` — interface principles and screens.
- `DEVELOPMENT_ROADMAP.md` — staged implementation plan.
- `DECISIONS.md` — architecture decisions and unresolved questions.
- `CONTRIBUTING.md` — engineering workflow and conventions.

## Repository layout

Current:

```text
tokenless/
├── AGENTS.md
├── README.md                  # setup and commands
├── pyproject.toml             # lint, type-check and test settings
├── requirements-dev.lock      # exact development environment
├── docs/
├── apps/extension/            # side panel for Chrome, a prototype in TypeScript
├── apps/website/              # the website, static pages made with TypeScript
├── packages/core/             # the installable engine (tokenless_core) and its downloads (tokenless_setup)
├── integrations/skills/       # instructions for AI agents
├── packages/mcp/              # the MCP server (tokenless_mcp), an adapter for the engine
├── packages/desktop/          # the desktop application (tokenless_desktop), another adapter
├── research/phase0/           # fixture generator, scorer, benchmark, results
├── scripts/                   # notices, smoke tests, downloads for development
└── tests/                     # unit, integration, fixtures, golden
```

Added only when its phase starts: `services/` (local API). The core stays one package with internal
module boundaries; see ADR-009.

## MVP definition

The first useful MVP is a local document-processing engine and a simple interface that can:

1. Accept a text-based PDF.
2. Extract text and page-level structure locally.
3. remove repeated headers, footers and obvious extraction noise conservatively.
4. Export clean Markdown with page references.
5. Estimate token counts using a selected tokenizer.
6. Compare original extracted text with cleaned Markdown.
7. Retrieve relevant chunks for a question under a token budget.
8. Show the selected source pages and disclose omitted content.
9. Preserve the original file unchanged.

The MVP does **not** need transparent interception of every AI platform. That is a later integration milestone.

## Important terminology

- **File size:** bytes on disk. Not the same as tokens.
- **Extracted text tokens:** tokenizer count of text extracted from a PDF.
- **Prompt input tokens:** tokens actually sent to a model, including instructions and other context.
- **PDF visual tokens:** image/vision processing cost that may apply on some platforms.
- **Embedding tokens:** text processed by an embedding model.
- **Optimization savings:** difference between comparable before/after measurements.
- **Answer quality:** correctness and completeness of answers after optimization.

These measurements must not be conflated.

## Getting started

1. Read `AGENTS.md`.
2. Read `PROJECT_VISION.md`, `PRD.md`, and `ARCHITECTURE.md`.
3. Read `DECISIONS.md` before changing architectural choices.
4. Implement the first milestone in `DEVELOPMENT_ROADMAP.md`.
5. Add tests and benchmark results for every optimization rule.

## Naming

Pannier is a working name only. Check trademarks, domains and package availability before public launch.
