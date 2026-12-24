# Unified Product Roadmap

Written on 2026-12-24 at commit `138179a`, after an audit of the code, the documents and the official documentation of the platforms.
Section 2 and the reasons in section 9 describe the state at that commit, before M1. What M1 changed is in section 5.
Status: **proposed**. Once the owner approves it, it replaces the order of phases 3 to 6 in `DEVELOPMENT_ROADMAP.md`. That file stays as the
record of what was done.

## 1. Direction

TokenLess prepares context for any AI tool, on the user's computer. It handles two kinds of context:

1. **Documents:** passages from PDFs with page numbers, within a token budget. This works today.
2. **Working context:** the goal, decisions, requirements, code and next steps of a conversation, carried from one AI tool to another.
   Nothing exists for this yet.

The engine is the product. The browser extension, agent plugins, SDK, command line and desktop application are ways to reach it.

Existing rules still apply: local by default, no paid API, originals unchanged, page references kept, and no claim without a
measurement.

## 2. Audit

At this commit, all 613 tests, lint and type checks pass on macOS arm64. CI passed all 15 jobs on Linux, Windows and macOS.

### Core engine

| Capability | State | Detail |
|---|---|---|
| PDF parsing in a limited worker process | **Done** | ADR-013. Limited, not sandboxed |
| Reading order, paragraphs, captions, footnotes | **Done**, ADR-014 not accepted | On new pages, 3 of 5 conditions were missed. Two causes were fixed afterwards, which needs unseen pages to judge |
| Tables | **Partial** | Ruled tables are read as cells. Others stay aligned text |
| Chunking, BM25, semantic, hybrid, token budget, page citations | **Done**, ADR-015 to 017 proposed | Hybrid kept 98.9 % of the evidence on 92 questions. English only |
| Search across several documents | **Partial** | Exists only in the desktop package (`services/corpus.py`) |
| OCR | **Missing** | Scanned pages are detected and reported. There is no OCR interface, although the architecture shows one |
| Limit on simultaneous parsers | **Partial** | In the MCP server and desktop application, not in the core (`issues/0002`) |
| Quality of answers | **Not measured** | Needs paid calls, which are excluded, or a local model |

### Browser extension

| Capability | State | Detail |
|---|---|---|
| Extension, adapters, local bridge | **Missing** | Specification only (`BROWSER_EXTENSION.md`) |
| Relevant PDF context for a question | **Engine done**, delivery missing | |
| Token estimates | **Partial** | Exact for OpenAI tokenizers. Labelled estimate for the rest: no offline tokenizer is documented for Claude (ADR-011) |
| Conversation capture, summary, transfer, storage | **Missing** | No data model, storage or specification. `BROWSER_EXTENSION.md` forbids collecting conversations, so this needs a decision |
| Replacing an upload without the user noticing | **Blocked** | No documented interface on any of the four sites (ADR-006) |

### Agents

| Host | State | Detail |
|---|---|---|
| MCP server, stdio, 5 tools | **Done** | ADR-022 proposed |
| Codex | **Partial** | Tested with a real model on one paper. No plugin or hook |
| Claude Code | **Partial** | Connects and calls the tools. Never tested with a real model. The skill is copied by hand |
| Antigravity | **Partial** | Accepts the configuration. Connection not tested |
| Claude Desktop, Cursor, VS Code | **Not tested** | Instructions only |

### Developers and distribution

| Capability | State | Detail |
|---|---|---|
| Python interface | **Partial** | It works, but the MCP and desktop packages import from 13 internal modules. What is stable is not defined |
| Command line | **Partial** | `index`, `ask`, `delete`. `optimize`, promised in Phase 1, is missing |
| Installation without a checkout | **Blocked by our own packaging** | See below |
| PyPI | **Missing** | No license, and the packages are marked `Private :: Do Not Upload` |
| Desktop application | **Done** as a checkout | Interface used on macOS only. Kept, not extended |

### What someone who installs only the package meets

Checked with an empty data folder and freshly built wheels:

1. `tokenless ask` fails with `TOKENIZER_UNAVAILABLE … Run scripts/fetch_tokenizer.py`. **That script is not in the package.** The same is true of the
   script for semantic search.
2. The skill is not in the package either.
3. The MCP wheel is not built or installed in CI. Only the core and desktop wheels are.
4. Every dependency is pinned exactly in the package itself. Beside another project that needs a different version of one of them, `pip` refuses
   to install.
5. The name `tokenless` belongs to an unrelated project on PyPI. `tokenless-core`, `tokenless-mcp` and `tokenless-desktop` were free
   on 2026-12-24.

### Documents that disagree with the code

- `README.md` in `docs/` still says "Pre-MVP / Phase 0".
- `MCP_SPECIFICATION.md` lists tools and parameters that were deliberately not built, such as `delete_original_copy`.
- `ARCHITECTURE.md` shows an OCR adapter that does not exist.
- 11 of 24 decisions (ADR-014 to ADR-024) are still "Proposed", although the code already follows them.

## 3. What the platforms allow

Read on 2026-12-24. Check again before building each adapter.

### Agents

| | Claude Code | Codex | Antigravity |
|---|---|---|---|
| Plugin can contain skill, MCP server and hooks | Yes | Yes. Hooks only in manually installed desktop plugins | Yes |
| Manifest | `.claude-plugin/plugin.json` | `plugin.json`, or the older `.codex-plugin/plugin.json` | `plugin.json` |
| Hook before a tool: block, change the input | Yes | Yes | Yes, by a summary of the page |
| Hook on the user's prompt | Can add context, **cannot replace the prompt** | Can add context | Only in the portable format, by the same summary |
| Conditions | Added text is limited to 10,000 characters | The user must review and trust each hook | A failing hook is ignored |

So a hook can notice that an agent is about to read a PDF and point it to TokenLess. It cannot replace an attached file. In
Codex, files are mostly read through shell commands, so recognising a PDF there is less certain. Hooks can
fail or be switched off, so correct results must never depend on them.

### Websites

| | What the terms say about automation | Official export |
|---|---|---|
| ChatGPT | Forbid extracting data or output "automatically or programmatically" | Yes, JSON |
| Claude | Forbid scraping, and access by bots or scripts except with an API key or permission | Yes |
| Gemini | Forbid automated access against robots.txt or similar instructions. The Gemini-specific terms were not read | Google Takeout. User reports about its completeness differ |
| Perplexity | The version valid from 2027-01-01 forbids scripts and scrapers that extract data, and most copying | Account data, and single answers |

None of these terms mentions browser extensions. Many extensions that export chats exist, which does not show that they are allowed.
**Automatic capture of conversations is therefore a legal question for the owner, not only a technical one.** This is not legal advice.

The Chrome Web Store also wants one narrow purpose for each extension, and disclosure of all data use, even if data stays on the device. "Prepare
and carry context between AI tools" has to be presented as that one purpose.

## 4. Architecture

```text
 Claude Code   Codex   Antigravity   other MCP clients      ChatGPT  Claude  Gemini  Perplexity
      |          |          |               |                   |       |       |        |
      +---- plugins: skill, hooks ----------+                   +-- site adapters (small) --+
                       |                                                    |
                       |                                       extension: side panel, worker
                       |                                                    |  native messaging
                 tokenless-mcp                                       tokenless-browser        desktop, scripts
                       |                                                    |                      |
                       +------------------------ public Python API ---------+----------------------+
                                                       |
                         documents (exists)            |        working context (new)
              parse > layout > chunk > search > budget |  import > context pack > render for a target
                                                       |
                            token counting, limits, errors, local storage
```

Dependencies point down only. New parts:

| Part | Purpose | Depends on |
|---|---|---|
| Public API of `tokenless_core` | The names that adapters and other people may rely on | Exists; to be defined |
| `packages/context` | Context packs: model, importers, storage, rendering. No website or agent knowledge | Public API |
| `packages/browser-host` | Small program that the browser starts. Same limits and access rules as the MCP server | Public API, `packages/context` |
| `apps/extension` | TypeScript, Manifest V3 | `browser-host` through a versioned message format |
| `integrations/plugins` | Plugins for three hosts, built from one skill and one hook program | `tokenless-mcp` |

### Main choices

**Native messaging, not a local web server, for the browser.** The browser starts the program, only our extension may talk to it, and no port is
open. This agrees with `TECH_STACK.md`. Cost: registration differs by system (a registry key on Windows), and replies are limited to 1 MB. A file can be
sent in one message of up to 64 MiB, so larger ones must be divided. The planned HTTP service is not needed for this and stays postponed.

**A side panel, not changes to the page.** The user drops a PDF into the panel, asks, checks the passages and inserts them. If a site changes its design, the
panel still works and "insert" becomes "copy". A site adapter does only three things: recognise the site, insert text, and, if approved, read the
visible conversation.

**Context packs are structured, and their origin is visible.** A pack has a goal, requirements, decisions with reasons, code, open questions, next steps
and sources. Each entry is marked `quoted`, `written by a model` or `written by the user`. No summary is presented as fact.

**No local language model is needed for summaries.** TokenLess provides a fixed form, and the AI that the user already has open fills it in. The user copies the
reply, and TokenLess checks, stores and renders it for the next tool. In coding agents the same happens through MCP tools. This costs
no API key, reads no website, and the text is marked `written by a model`. A local model can be added later.

**Context packs get their own database.** The document index deletes its tables when its format changes, because a PDF can be read again. A saved
conversation cannot, so it needs real migrations, export and deletion.

## 5. Phases

Size is relative: S, M or L. Each phase ends with something a person can use.

```text
M1 installable, stable API ──> M2 agent plugins ──> M3 context packs ──> M4 extension, one site ──> M5 more sites
          └──────────────── E engine quality: small independent steps alongside ────────────────────────┘
```

### M1. Installable foundation (M)

State on 2026-12-24: implemented on `feature/installable-foundation`. The tests and the clean
installation pass on Linux, Windows and macOS with Python 3.11 and 3.15 ([CI run](https://github.com/rly09/TokenLess/actions/runs/51584934037)). The release workflow is left out until
the license is chosen.

- Public API: a documented list of names, a test that fails when it changes, and rules for deprecation. MCP and desktop use only these names.
- `tokenless setup`: downloads the tokenizer and, if wanted, the search model. It shows source and size first and checks hashes. Replaces the two scripts.
- `tokenless doctor`: shows what is installed, what is missing and how to fix it.
- `tokenless optimize FILE --out FILE.md --report FILE.json`, which never overwrites the source.
- Without a tokenizer, `ask` names the `setup` command and the `--estimate` option.
- Version ranges in the packages, exact versions only in the lock files.
- Wheels of core and MCP installed and used in CI, outside the checkout. Notices for all shipped dependencies.
- A release workflow that is ready but has never published anything.

*Accepted when:* on clean Linux, Windows and macOS machines with Python 3.11 and 3.15, a person installs the wheels, runs `setup`, asks a question, and connects the MCP
server, without the repository. No message names a file that is not installed. All existing tests pass, and golden files and retrieval results are unchanged.

### M2. Agent plugins (M)

- One plugin each for Claude Code, Codex and Antigravity: skill, MCP server, and a hook that points to TokenLess when a PDF is about to be read.
- Multi-document search moved from the desktop package to the core, then `search_documents` and `read_pages` in the MCP server.
- Tests with real models in Claude Code and Antigravity, as done for Codex.

*Accepted when:* each plugin installs with the documented command. In each host, a real model answers at least five questions on two documents with correct
pages. With the hook off or failing, everything else still works. Versions and gaps are in the compatibility table. A host that was not tested is not called supported.

### M3. Context packs (L)

- Format with a version, storage, search, export and deletion.
- MCP tools to save, list, load and delete a pack. An agent saves its work in one host and continues in another.
- The form for chat websites, and importers for the official exports of ChatGPT and Claude.
- Rendering within a token budget. Requirements and decisions are kept first, and everything left out is listed.
- Check for likely secrets before saving and before handing over. It warns and does not promise to find all.

*Accepted when:* a task is continued from Claude Code in Codex and back, with every requirement and decision of a written checklist present. Code is identical
to the original. Imported text is treated as data. Damaged and huge exports give clear errors. Deleted packs are not found in the files.

### M4. Extension for one site (L)

- Bridge program with registration for Chrome and Edge on three systems, and removal.
- Side panel: PDF to passages, token budget, context packs, insert or copy.
- One site first. Suggestion: **ChatGPT**, because its token counts can be exact.
- Reading the visible conversation on a click only if the owner has approved it after legal advice. Until then: form, paste and official export.

*Accepted when:* PDF to inserted passages works on three systems, also with the bridge missing, the engine busy and the site changed. The extension asks for access to
that one site only and sends nothing to a server. Nothing is submitted without the user. A daily test on saved pages and a manual check on the live site are recorded.

### M5. More sites (S for each)

Claude, Gemini and Perplexity, one at a time, each with its own review of terms and its own row in the compatibility table. An offer to prepare a PDF when
the user attaches one is tried here as an experiment. It never blocks the original upload.

### E. Engine quality, alongside

In this order. None of it blocks M1 to M3.

1. Limit on parallel parsers and their memory in the core (`issues/0002`). **Needed before M4**, because the browser is one more caller.
2. OCR interface and one engine as a separate package. Tesseract first (Apache-2.0), with its own accuracy measurement.
3. Judge ADR-014 on unseen pages.
4. Tables without rules.
5. Sandbox for the parser. **Needed before any PDF is processed without a user's action.**
6. Languages other than English.

### Desktop

Kept working and tested in CI. It gets fixes and may show context packs after M3. The installer and the choice of a local model for answers move behind M4.

## 6. Risks

| Risk | Effect | Answer |
|---|---|---|
| Terms forbid reading conversations | Extension removed, or users' accounts at risk | Form, paste and official exports come first. Capture needs an explicit decision |
| Websites change | Adapters break often | Small adapters, copy as fallback, daily test, a visible "not supported at the moment" |
| A handover loses a requirement | The next AI works on wrong facts | Structured entries, a list of omissions, the user checks before insertion |
| Harmful instructions in a PDF or an imported chat | They reach a new tool with the user's trust | Marked as data with an unknown delimiter, origin shown. Reduces the risk, does not remove it |
| Secrets in conversations | Handed to another provider | Warning before saving and handover, own database, complete deletion |
| Saved conversations on disk | More sensitive than the present index | Readable by the owner only. Decide on encryption before M3 ships |
| Bridge to the browser | A website reaches local files | Only our extension's ID, no paths from pages, only files that the user picked |
| Plugin formats change | Installation breaks | One source, generated plugins, tested versions listed |
| Installing a Python program is hard for extension users | Few get past the first step | M1 for developers. Decide on a packaged program during M4 |
| Fewer tokens do not mean lower cost | Wrong promises | Report tokens only. Prompt caching can make the full document cheaper |
| Too many parts for a small team | Everything half finished | One phase at a time. Desktop frozen except for fixes |

## 7. Testing

| Level | What | Where |
|---|---|---|
| Unit and golden | As today. Existing golden files change only with a reviewed reason | CI, every change |
| Contract | Public API, message format of the bridge, format of context packs, plugin manifests | CI |
| Clean installation | Wheels in an empty environment, first use as in the documentation | CI, three systems |
| Extension | Adapters against saved pages without personal data; panel in Chromium with a stand-in and the real bridge | CI |
| Live sites and agents | Written procedure with version, date and result | By hand, before each release |
| Handover | Fixed set of public sample tasks with a checklist of facts | CI for what is rendered; by hand with real models |
| Security | Paths, forged messages, wrong extension, huge and damaged input, instructions inside documents, deletion | CI |

**Frozen, not to be changed:** `research/retrieval/questions.jsonl`, the reference answers and their versions, page sets and transcriptions in
`research/layout`, and published results. Corrections go in separate files (ADR-021). New work gets new sets.

## 8. Platforms

| | Linux | Windows | macOS |
|---|---|---|---|
| Core, command line, MCP | CI today | CI today | CI today |
| Clean installation (M1) | CI | CI | CI |
| Real documents | One run in M1 | One run in M1 | Done |
| Plugins (M2) | One host by hand | One host by hand | All three by hand |
| Bridge registration (M4) | Folder in the user's profile | Registry key of the user | Folder in the user's profile |
| Extension (M4) | Chrome | Chrome and Edge | Chrome |

Firefox and Safari come after M5. macOS on Intel and Windows on ARM have never been tested and are not claimed.

## 9. Next milestone: M1

**Why this one**

1. **Everything else needs it.** A plugin has to start `tokenless-mcp`, and a browser has to start the bridge. Today both exist only inside a checkout,
   next to scripts that a package does not contain.
2. **It is what stops users now.** The engine and the MCP server work and are tested. Nobody but the owner can easily install them.
3. **It makes later work cheaper.** Two adapters already depend on internal modules. With three more, every change in the engine would break five programs.
4. **It has little risk.** It changes no algorithm, no evaluation data and no website, and can be tested completely in CI.

**Why not the extension first?** It needs an installed program to talk to, a data format for conversations, and an answer to the legal question. Starting there would mean
building all three at once, on websites that change. M2 and M3 also deliver transfer between AI tools sooner, through MCP and without reading websites.

**First steps**

1. Merge the open work into `main`, in this order:
   1. [Pull request 2](https://github.com/rly09/TokenLess/pull/2), `feature/mcp-server` into `main`. It contains all of `feature/layout-intelligence`, which needs no pull
      request of its own. Use a merge commit: a squash or rebase would give its commits new identities, and pull request 3 would conflict.
   2. [Pull request 3](https://github.com/rly09/TokenLess/pull/3), `feature/installable-foundation`, which is M1. It builds on pull request 2 and has `feature/mcp-server` as its
      base until that is merged. Then its base becomes `main`, and CI has to pass again.
2. List the names that MCP and desktop use, decide which become public, and add the test.
3. `setup`, `doctor` and `optimize`.
4. Version ranges, notices, wheels in CI.
5. Correct the outdated documents of section 2.

**The rule against network code** in the core stays as it was, with its test. The downloads of `setup` are in a separate module that only this command loads (ADR-025).

## 10. Decisions for the owner

| # | Decision | Suggestion | Needed for |
|---|---|---|---|
| 1 | License of TokenLess | **Apache-2.0**: open source with a patent grant, and it still allows a commercial product. Others may then use the code commercially too. Publishing cannot be undone for the versions published | Publishing, not for building M1 |
| 2 | Merge the open work into `main` (section 9, step 1) | Yes | Publishing |
| 3 | Names on PyPI | Keep `tokenless-core` and `tokenless-mcp`, or choose a new name after a trademark check | Publishing |
| 4 | Accept the decisions that the code already follows (ADR-015 to 017, 022 to 024) | Yes. Keep ADR-014 open | M1 |
| 5 | Allow TokenLess to store conversations, on the user's request | Yes, as in section 4. This changes `BROWSER_EXTENSION.md`, sections 6 and 7 | M3 |
| 6 | Read visible conversations from websites | Not before legal advice | M4 |
| 7 | First website | ChatGPT | M4 |

## 11. Sources

Platform documentation:
[Chrome native messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging),
[Chrome Web Store policies](https://developer.chrome.com/docs/webstore/program-policies/policies) and [changes in 2026](https://developer.chrome.com/blog/cws-policy-updates-2026),
[Claude Code hooks](https://code.claude.com/docs/en/hooks) and [plugins](https://code.claude.com/docs/en/plugins-reference),
[Codex hooks](https://developers.openai.com/codex/hooks) and [plugins](https://developers.openai.com/plugins/build/plugins),
[Antigravity plugins](https://antigravity.google/docs/build-plugins/).

Terms: [OpenAI](https://openai.com/policies/row-terms-of-use/), [Anthropic](https://www.anthropic.com/legal/consumer-terms),
[Google](https://policies.google.com/terms), [Perplexity](https://www.perplexity.ai/hub/legal/terms-of-service).

Exports: [ChatGPT](https://help.openai.com/articles/7260999), [Claude](https://support.claude.com/en/articles/9450526-export-your-claude-data),
[Perplexity](https://www.perplexity.ai/en-GB/hub/legal/self-serve-data-options), [Gemini, user reports](https://support.google.com/gemini/thread/418243882/how-to-export-entire-gemini-conversation?hl=en).

The Chrome policies and the export pages were read as search extracts, parts of the Antigravity and Perplexity pages as summaries. Read them in full before building on them.
