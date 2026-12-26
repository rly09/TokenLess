# Product Roadmap

Revised on 2026-12-24 at commit `ddc6269`. Status on 2026-12-24 at `51d2da8`: M1 and M2 are
**merged into `main`**. M2 is not closed: two trials with real AI tools are missing (section 6).
**Status on 2026-12-26: M3 is complete in the scope that was built, for Chrome and Brave on macOS.** The panel is connected to the installed TokenLess. The branch `feature/m3-browser-extension` is pushed and not merged ([pull request 9](https://github.com/rly09/TokenLess/pull/9)). What was planned and not built is in section 6; it is not ready for a public release. Text can be inserted into ChatGPT and Claude after a click; checked by hand on both real websites with an account. Gemini and Perplexity work in the same way, also checked by hand with an account.
**Status on 2026-12-26: M4 is implemented and reviewed** as a first version for the terminal: import, search, packs from messages and deletion (section 6), on the same branch. 139 tests pass, all with made-up files. **Compatibility with real exports of ChatGPT and Claude: not yet validated.**
The audit behind this plan, with evidence and blockers, is in `IMPLEMENTATION_ASSESSMENT.md`. This version replaces the one of the same day, which
put agent plugins before context packs and the extension. `DEVELOPMENT_ROADMAP.md` stays as the record of what was done.

## 1. Direction

TokenLess is a local context layer between the AI tools that a person already uses. It does three things:

1. **Collect** context: PDFs, parts of conversations, decisions, code.
2. **Reduce** it to what matters for the next task, within a token budget, with its origin visible.
3. **Hand it over** to another AI website, coding agent or program.

The engine for PDFs and the context packs exist. The MCP server and the desktop application are two ways to reach them, not the product. Missing are
everything about conversations, and the browser.

**Priority:** context packs, then the browser extension, then conversation import, then agent plugins. The desktop application gets fixes only.

Rules that do not change: local by default, no paid API, no account, no cloud service, originals unchanged, sources kept, no claim without a measurement.

## 2. What the user gets

| Moment | Today | After |
|---|---|---|
| Ask ChatGPT about a 60-page PDF | Upload all of it | Drop it in the side panel, insert the relevant passages with pages (M3) |
| Continue a ChatGPT discussion in Claude | Copy, paste, explain again | Save a context pack, check it, insert it there (M3) |
| Take a plan from a chat into Codex or Claude Code | Fill in the form once; the agent loads the pack through MCP (M2, built) | |
| Find an old decision | Scroll through chats | Search the imported export on this computer (M4) |

## 3. Constraints that shape the design

Read on 2026-12-24; sources in section 12. Check again before building each adapter.

| Fact | Consequence |
|---|---|
| ChatGPT and claude.ai on the web connect only to MCP servers that are reachable from the internet (or through their tunnels) | Our local MCP server cannot serve the websites. **The extension is the only local way** |
| Terms of ChatGPT, Claude and Perplexity forbid automated extraction or access. None mentions extensions or copying one's own chats | No automatic reading of conversations. The user selects, pastes or exports. Section 10, decision 2 |
| Official exports are slow: ChatGPT up to 7 days, links valid 24 hours | Exports are for history, not for handing over a task now. That needs the handoff form (section 5.3) |
| Gemini already imports whole ChatGPT and Claude exports (not in the EEA, Switzerland and the UK; Google uses imports for training). Claude imports memories from pasted text | Moving *everything* is not our advantage. Ours is a **small, checked pack for one task, with documents, to any tool, on this computer** |
| Two open formats exist, PAM 1.0 and OMP 2.0 (draft). No adoption was found, and neither has requirements or next steps | Own small format, with a documented mapping. Export to them later if they are used |
| Native messaging: 1 MB per message to the browser, 64 MiB to the program. Content scripts cannot use it | Messages are divided. The panel holds the connection, not a content script (ADR-032) |
| `activeTab` is granted by a click on the extension's icon, a menu item or a shortcut, not documented for a click in the side panel | "Insert" uses an optional permission for that one site, asked for on first use |
| Chrome Web Store: one narrow purpose; all data use disclosed, even if it stays on the device | One purpose: "prepare and carry context between AI tools" |
| Agent hooks can add context and block tools, but not replace a prompt or an attachment. Codex plugins with hooks are not eligible for its public directory | Hooks are an optional extra, never needed for correct results |

## 4. Architecture

```text
 ChatGPT  Claude  Gemini  Perplexity          Claude Code  Codex  Antigravity  other MCP clients     terminal
    |       |       |        |                      |        |         |              |                 |
    +-- insert adapters -----+                      +--- plugins: skill, optional hook +                 |
                |                                                    |                                  |
        apps/extension (TypeScript)                           tokenless-mcp                     tokenless pack ...
        side panel, service worker                                   |                                  |
                |  native messaging, protocol v1                     |                                  |
        tokenless-browser-host -------------------+------------------+----------------------------------+
                                                  |
                              packages/context   (the shared application layer)
              documents service | packs | conversations | handoff form | rendering | job limits | own database
                                                  |
                              packages/core      (exists: public API only)
              parse > layout > chunk > rank > select within a budget > count tokens
```

Dependencies point down only. Tests enforce it, as they do today.

| Part | Contains | Must not contain |
|---|---|---|
| `packages/core` | Everything that ranks, selects or counts | Conversations, websites, agents, network |
| `packages/context` | Packs, with storage and rendering. Later conversations, and the document service that is in the MCP package today | Protocol or website details, network |
| `packages/mcp` | Tool descriptions and translation | Its own search or selection |
| `tokenless-browser-host`, new command of `packages/context` | Message protocol, registration | Logic of its own |
| `apps/extension`, new | Panel, permissions, insertion | Parsing, ranking, token counting, pack rules |

**No duplicated logic:** the extension asks the host even for a token count. One rule in one place, at the cost of needing the installed program.

**No AI model in TokenLess.** Ranking works with keywords; the local search model stays optional. When a text must be condensed, the AI that the
user already has open does it by filling in a form, and the result is marked as written by a model.

### Changes in the core

All additive. Golden files and the 858 recorded evaluation prompts must stay byte-identical.

| # | Change | Why |
|---|---|---|
| C1 | Selection accepts a renderer. The present one stays the default. **Not needed for M2**: packs have their own text and use the ranking only. Decide in M4 | Ranking already works on chat messages, but every result says "[p. 1]" and "document excerpts" (tested) |
| C2 | `ContextEngine.index_source(SourceFile)` | The browser sends bytes. Today the engine only takes a path and remembers it |
| C3 | Ranking across several sources moves from the desktop package to the core. **Not needed for M2.** M4 | Conversations and MCP need the same |
| C4 | Limit for simultaneous parsers and their memory (`issues/0002`) | The browser host is one more caller |
| C5 | The search for identifiers takes time that grows with the square of the length of a word: 23 s for 40,000 characters. Found in M2. Packs are protected, PDFs are not | A hostile PDF can block a program |

## 5. Interfaces and formats

Drafts, except 5.1 to 5.3 and the pack commands, which are built, and 5.4, which `CONVERSATIONS.md` describes as built. Each is fixed by a JSON Schema and contract tests in its milestone.

### 5.1 Context pack, version 1.0

One UTF-8 JSON file, `NAME.tokenless.json`. It is readable without TokenLess and can also be written as Markdown.

**Built. The format is described in `CONTEXT_PACKS.md`, section 4.** Changes from the draft that stood here:

| Draft | Built | Why |
|---|---|---|
| ID, revision and title at the top | In `manifest` | Data about the pack is separate from its content |
| Quotes are entries of the kind `excerpt`, with `quote_check` | Own list `evidence`, with source, page and block; entries refer to it | A statement and a quote cannot be confused. The check is done by `verify --pdf`, not stored: a stored "exact" could be forged |
| `origin.by` can be `source` | Only `user` or `model` | Quotes are not statements any more |
| Digest covers `entries,sources` | Covers everything except itself | A changed title or an unknown field is noticed as well |
| Code with a hash | Without | The digest covers it |
| Commands `new`, `show` | `create`, `inspect`, and also `verify`, `form` | As requested by the owner |
| `render --for chatgpt` | One text for all | No difference between targets was needed |

### 5.2 Rendering for a target

`render(pack, target, budget, question=None) -> text + report`

1. Order: goal, active requirements, active decisions with reasons, open questions, next steps, code, excerpts, facts, notes.
2. Goal, requirements and decisions are **required**. If they do not fit, there is no result, only the budget that is needed.
3. The rest is ranked by the question, if there is one, and taken whole or left out. Everything left out is listed by kind and title.
4. The text goes between delimiters that its content cannot know, with the note that it is data, not instructions.
5. The report names the tokenizer, `exact` or `estimated`, the budget, and what was left out.

**Compression means:** repair of whitespace, removal of exact repeats, and selection. Shortening by a model happens only through the form, and is marked.
Token counts are exact for OpenAI tokenizers and estimates with a 15 % margin for all others, because no offline tokenizer is documented for Claude (ADR-011).

### 5.3 Handoff form

How a running chat becomes a pack without reading the website:

1. The panel offers a request to copy or insert: "Summarise this task in the following form…", with fixed headings for each `kind`.
2. The user sends it. The AI answers in one code block.
3. The user copies the answer back, or selects it and chooses "Save to TokenLess" from the context menu.
4. TokenLess parses it, also if the copy lost the `#` of the headings (`CONTEXT_PACKS.md`, section 1). What does not fit the form becomes a `note`; nothing is dropped silently.
5. The user sees every entry, corrects or removes it, and saves.

The request costs tokens in the user's own chat, and a model can forget something. The panel says both. Text can also be typed, pasted or selected without the form.

### 5.4 Conversations

Kept on this computer, not part of a pack:

`Conversation(id, platform, title, created_at, source_hash)` and `Message(id, parent_id, role, created_at, model, parts)`, with `parts` of type text, code or
`omitted` (images, tools), so gaps stay visible. ChatGPT exports are trees, because edits make branches: the current branch is shown and the others are counted.

### 5.5 Browser protocol, version 1

**Built:** `hello`, `pack.list`, `.get`, `.find`, `.render` and `.open`, as described in `BROWSER_EXTENSION.md`, section 4. The rest of this section is the plan.

JSON over native messaging. Request `{v, id, method, params}`; answers `{id, result}`, `{id, progress}` or `{id, error: {code, message, retryable}}`.

| Method | |
|---|---|
| `hello` | Versions and abilities. A mismatch tells the user which side to update |
| `document.begin`, `.chunk`, `.commit`, `.forget` | PDF bytes in parts of at most 8 MiB, checked by size and SHA-256 |
| `context.build` | Question, budget, target; returns passages, pages, status and counts |
| `pack.list`, `.get`, `.save`, `.render`, `.export`, `.delete` | |
| `handoff.request`, `.parse` | Form for a target; answer into a draft pack |
| `text.count`, `job.cancel` | |

No method takes a file path. Every message from the host stays below 1 MB; longer results are divided. The host accepts only the published extension ID, which the browser passes to it at the start.

### 5.6 Command line and MCP

```text
tokenless pack create | add | list | inspect | render | export | import | verify | form | delete      (built)
tokenless browser install | status | uninstall                                                       (built, macOS)
```

MCP tools, built: `save_context`, `list_contexts`, `load_context`. In M4: `search_conversations`. An agent sees packs only if the user starts the server with
`--packs`, and only those of the named spaces. Agents cannot delete packs.

### 5.7 Storage

A database of its own, `context.sqlite3`, for its owner only. The index of PDFs is thrown away when its format changes, because a PDF can be read again. A conversation
cannot, so this one is never dropped. Built: a version number, refusal of newer files, `secure_delete`. With the first change of its format come migrations with a copy
before each. Export and deletion of everything at once come with M4.

## 6. Milestones

Size is relative: S, M or L. Each milestone ends with something a person can use.

```text
M1 (merged) ─> M2 packs (merged) ─> M3 extension ──> M4 conversations ──> M5 more insert adapters
                    |                                                          |
                    +──────────────> M6 agent plugins                          v
 E  engine: C4 before M3, the rest alongside                      M7 public release (needs the license)
```

### M1. Installable foundation (done)

[Pull request 3](https://github.com/rly09/TokenLess/pull/3): public API, `setup`, `doctor`, `optimize`, clean installation in CI. All 15 jobs passed. Merged on 2026-12-24.

### M2. Portable context packs (M) - merged, one trial missing

[Pull request 5](https://github.com/rly09/TokenLess/pull/5), merged on 2026-12-24.

| Step | Content | Result |
|---|---|---|
| 2.1 | C1 and C3 in the core | **Not needed**, moved to M4. The core got only the hook for commands of other packages |
| 2.2 | `packages/context`: pack model, schema, storage | Done. No migration yet, because there is only one version |
| 2.3 | Rendering with a budget and the list of omissions | Done |
| 2.4 | Handoff form: request, tolerant parser, quote check | Done. The check compares quotes with the PDF. Statements from a chat cannot be checked, because the chat is not stored |
| 2.5 | Document service and job limits move from the MCP package | **Moved to M3.** Only the browser host needs it |
| 2.6 | `tokenless pack`, three MCP tools, warning for likely secrets, skill updated | Done |

| Accepted when | State on 2026-12-24 |
|---|---|
| Five sample tasks go Claude Code → Codex → Claude Code, with every requirement and decision, and identical code | **Partly.** Five tasks pass through three MCP sessions, and through terminal, file and a second data folder, with every listed statement and the code intact. A script played the agents. **No real model or agent was used** |
| One pack goes from a chat website to another by copy and paste only | **Done once**, ChatGPT to Claude, on 2026-12-24. It showed that a copied reply can lose its heading markers, so that every entry became a note. Fixed; the corrected text was not pasted into the website again |
| Too small a budget never drops a requirement or decision silently | Passed, property test |
| Export, deletion and import give an equal pack; damaged, huge and newer files give clear errors | Passed, also with random damage |
| Deleted text is not in the database file; a hostile pack stays inside its delimiters | Passed |
| All present tests, golden files and evaluation prompts are unchanged | All earlier tests pass. Golden files and benchmark data were not touched, and neither was the code for ranking and selection. The 858 prompts were not generated again |

M2 added 142 tests; 845 passed on the developer computer when it was built. The [full CI run](https://github.com/rly09/TokenLess/actions/runs/51619037712) on `main` at `8b94c67` passed: the tests on Linux, Windows and macOS
with Python 3.11 and 3.15; the built wheels in a new environment with packs, the MCP server and the desktop service, except on Linux arm64; lint, formatting and types.
Details: `PLATFORM_SUPPORT.md`.

**After M2:** words with thousands of the letter "y" made the search fail with an error. Fixed in [pull request 6](https://github.com/rly09/TokenLess/pull/6), with the same word stems as before. The slow search
for very long words (C5) is **still open**: a fix is written, but not committed or merged, and waits for approval.

**To close M2:** the five tasks with a real model in two agents.

### M3. Browser extension (L) - complete in reduced scope, pushed, not merged

**State on 2026-12-26.** The owner closed M3 with the five phases below, for Chrome and Brave on macOS. The rest of the original plan was not built and is listed after the table. The owner divided M3 into five phases and wanted the panel before the host and the trials of step 3.0.

| Phase | State |
|---|---|
| 1. Audit and architecture | Done: `BROWSER_EXTENSION.md`, ADR-030, ADR-031 |
| 2. Panel, pack browser, search | Built: choose, budget, preview, copy. Tested in Chrome 159 and Brave on macOS only |
| 3. Connection to the local service (3.0 in part, 3.1) | **Built for packs, on macOS.** Native messaging, fixed extension ID, search over all packs and text for chosen entries in `packages/context`, no pack rules in TypeScript (ADR-032) |
| 4. Insertion for ChatGPT, then Claude (3.5) | **Closed on 2026-12-25 for Chrome on macOS.** Test pages passed in Chrome and Brave; both real websites passed a check by hand with an account (ADR-033) |
| 5. Gemini and Perplexity (M5) | **Built on 2026-12-25.** Test pages and both real websites without an account passed in Chrome and Brave; with an account they passed a check by hand (ADR-034) |

Not built, from the steps below: the connection on Windows and Linux and in Edge, the trials of 3.0 on other systems and websites, C2, C4 and C5, the handoff form in the panel (3.2), PDFs (3.3), the context menu (3.4), and a CI job.
Of the conditions under "Accepted when", those about the network, the storage, page scripts, a second extension and `uninstall` are met in tests on macOS. The others are not.

The panel works beside **all four websites from the first version**, because copying needs no adapter and no access to the page. Insertion starts with ChatGPT and Claude, since a transfer needs two ends.

| Step | Content |
|---|---|
| 3.0 | **Trials before building**: a message to the host and back on three systems; inserting text into all four sites by hand; the packaging question of section 10. Results written down |
| 3.1 | C2, C4 and C5; document service moved from the MCP package (step 2.5). Host, protocol, `tokenless browser install` for Chrome and Edge |
| 3.2 | Panel: connection state, packs, handoff form, preview, budget, copy |
| 3.3 | Panel: PDF, question, passages with pages, add to a pack |
| 3.4 | "Save selection to TokenLess" in the context menu |
| 3.5 | Insert adapter for ChatGPT, then Claude |

Permissions: `sidePanel`, `nativeMessaging`, `contextMenus`, `storage` (settings only). `scripting` and access to a site only when the user first presses "Insert" there.
The extension never presses "Send", never reads a conversation, never touches an upload and contacts no server.

An adapter is one small file: `matches(url)`, `findComposer()`, `insert(text)`, `check()`. If the check fails, the text is copied and the panel says so.

*Accepted when*
- ChatGPT → Claude and Claude → ChatGPT work with a pack that contains entries and PDF passages, on Linux, Windows and macOS, in Chrome; on Windows also in Edge.
- On Gemini and Perplexity the same works by copying.
- Correct behaviour, tested: host missing, old or crashed; engine busy; permission refused; adapter broken; PDF scanned, encrypted or 100 MB; panel closed during work.
- A test shows no request to any network address, and no text of a pack in extension storage.
- A page script and a second extension cannot reach the host.
- `uninstall` leaves nothing behind except the user's data, and says where that is.

### M4. Conversation import and management (M) - first version implemented and reviewed

**State on 2026-12-26.** 139 tests pass, all with made-up files; results: `IMPLEMENTATION_ASSESSMENT.md`, section 15. Built: ChatGPT and Claude importers, own storage, `tokenless chats import, list, show, search, pack, delete`. Description: `CONVERSATIONS.md`; decision: ADR-035.
Changed from the plan: a database of its own instead of a table beside the packs, no worker process, and all branches are stored instead of only counted. C1 and C3 were not needed.

| Accepted when | State |
|---|---|
| Counts match for a real export of each platform | **Not yet validated**, for ChatGPT and for Claude. No real export was available (X3) |
| Edited and regenerated messages do not appear as one conversation | Passed on made files |
| Path tricks, archive bombs, damaged JSON, 1 GB of data | Passed on made files, within the limits |
| An unknown format is refused by name | Passed: the message names the formats that are read, not the one that was given |

Not built: the MCP tool `search_conversations`, conversations in the browser panel, export of everything at once. Gemini and Perplexity wait for real exports.

- Import of the official ChatGPT and Claude exports: ZIP or several ZIPs, read in a limited worker process, new messages only on a repeated import.
- List, search, filter and delete conversations. Search uses the engine's own ranking (C3).
- Pack from chosen messages, with links back to them.
- Gemini (Google Takeout) only if a real export contains usable conversations. Perplexity only if its export format turns out to be usable; it is not documented.

*Accepted when*
- For a real export of each supported platform, conversations and messages match a count made by an independent script; everything not imported is listed with a reason.
- Edited and regenerated messages do not appear as one conversation.
- Exports with path tricks, archive bombs, damaged JSON and 1 GB of data end in a clear error or a result, within the memory limit.
- An unknown export format is refused by name, not guessed.

### M5. Insert adapters for Gemini and Perplexity (S each) - built as phase 5 of M3

Each with its own reading of the terms, saved test page, live check and row in the compatibility table.
*Accepted when* insertion works on the live site on a recorded date, and a changed page falls back to copying.
**State:** both are met, 2026-12-25. Not done: a new reading of the terms (section 10, decision 2), and saved copies of the pages; the test pages are made with the same editors instead.

### M6. Agent plugins (M)

Can start after M2 and run beside M3.

- One source for skill, server entry and hook; generated plugins for Claude Code, Codex and Antigravity.
- Plugin without hooks as the standard. Optional hook: at the start of a session it names the pack of this project; before a PDF is read it mentions TokenLess. It never blocks.
- `search_documents` across several PDFs, and `read_pages`.
- Transcripts of agents are not read. Codex says that their format is not stable.

*Accepted when* each plugin installs with one documented command, a real model in each host answers five questions on two documents with correct pages and continues a pack, and everything works with the hook off or failing. A host that was not tested is not called supported.

### M7. Public release (M)

| Channel | Needs |
|---|---|
| PyPI: core, context, mcp | License, names, notices |
| Chrome Web Store, Edge Add-ons | Developer accounts, privacy page, the approved purpose text |
| Program for people without Python | Trial in 3.0, signing for macOS and Windows |
| Plugin directories | M6, their own review |

Until then, testers install wheels and load the extension unpacked.
*Accepted when* a person without a checkout or Python gets from the store page to a first transfer on each of the three systems, following only the public instructions.

### E. Engine, alongside

1. C4, before M3. 2. OCR interface and Tesseract as a separate package. 3. ADR-014 on unseen pages. 4. Tables without rules.
5. Sandbox for the parser, before any PDF is read without a user's action. 6. Languages other than English.

### Not planned

Desktop features, a hosted service or synchronisation, automatic reading of conversations, replacing uploads, a bundled language model, Firefox and Safari before M7, a local HTTP service.

## 7. Security and privacy

| Threat | Answer | Test |
|---|---|---|
| A website reaches local files through the extension | No content script talks to the host; the extension has no listener for messages; no method takes a path | Attempts from a page and from another extension |
| Harmful instructions in a pack or chat reach the next AI with the user's trust | Delimiters, visible origin, review before insertion, nothing sent automatically. **Reduces the risk, does not remove it** | Hostile packs in CI |
| Secrets handed to another provider | Warning before saving and before handing over, for known patterns. Says that it can miss some | Synthetic secrets; count of false alarms |
| Private chats on disk | Owner-only file, own database, complete deletion. Not encrypted (decision 5) | Search the file after deletion |
| Agent reads packs of another project | Off by default, spaces named by the user | Access tests |
| Archive bomb or damaged export | Limits on entries, size and ratio; no extraction to disk by name; worker process | Hostile archives |
| Changed or forged pack | Digest, schema check, "written by a model" stays visible | Property tests |
| Supply chain of the extension | No remote code, few and pinned packages, reproducible build | CI |

Documents that need a change with M2 and M3, because they forbid storing conversations or describe only PDFs: `BROWSER_EXTENSION.md` sections 6 and 7, `SECURITY_PRIVACY.md`, `PROJECT_VISION.md` section 6, `DATA_MODELS.md`, `ARCHITECTURE.md`.

## 8. Testing

| Level | What | Where |
|---|---|---|
| Unit, golden, property | As today, plus packs, rendering, form parser, importers | CI |
| Contract | JSON Schemas shared by Python and TypeScript; old packs stay readable forever | CI |
| Migration | A database of every released version opens | CI, from M2 |
| Host | Real process with framed messages on three systems | CI |
| Extension | Panel in Chromium with stand-in and real host; adapters on saved pages without personal data | CI |
| Clean installation | Wheels, host registration and removal | CI, three systems |
| Live sites and agents | Written procedure with version, date and result | By hand, before each release |
| Transfer quality | Public sample tasks with checklists: what is rendered in CI; continuation with a real model by hand | Both |

Exports of real people never enter the repository. Fixtures are generated from the structure alone.
**Frozen:** retrieval questions, reference answers, page sets, published results (ADR-021).

## 9. Risks

| Risk | Answer |
|---|---|
| Installing a Python program stops most extension users | Trial in 3.0, before the panel is built. This is the largest product risk |
| Websites change | Panel and copy never depend on the page |
| Terms are read as forbidding insertion as well | Decision 2. Without it the extension still copies |
| Platforms build transfer themselves | Neutral, local, task-sized, with documents and agents. Whole histories are not our goal |
| The model forgets a requirement in the form | Review step, quote check, wording that asks for gaps |
| Export formats change without notice | Formats recognised by structure, clear refusal, date of the last check shown |
| Too much at once | One milestone at a time, M6 only if there is capacity |

## 10. Decisions for the owner

| # | Decision | Suggestion | Needed for |
|---|---|---|---|
| 1 | Merge pull request 3 (**done**), and store packs (**done**) and conversations on the user's request | Yes | M4 |
| 2 | What the extension may do on a website | Insert into the message box on a click, and save text that the user selected. **No reading of conversations** without legal advice | M3 |
| 3 | First insert adapters | ChatGPT and Claude (**done**), then Gemini and Perplexity (built) | M3 |
| 4 | Program for people without Python | Decide after the trial in 3.0. Signing has yearly fees, which "no paid API" does not cover | M7 |
| 5 | Encryption of the database | Not in M2; rely on disk encryption and say so. Decide again before M7 | M7 |
| 6 | License | Apache-2.0: open, with a patent grant, and a commercial product stays possible. Cannot be undone for published versions | M7 |
| 7 | Accept ADR-015 to 017 and 022 to 028, which the code follows. Keep ADR-014 open | Yes | M2 |

## 11. First steps after approval

Steps 1 to 4 are done, with the differences listed in section 6. M3 and the first version of M4 are built. **Next:** M4 with a real export of ChatGPT and of Claude. Still open: the trials that close M2, and C5.

1. Merge pull request 3; new branch from `main`.
2. ADR for the context layer (section 4), pack format (5.1) and stored conversations, with the documents of section 7 corrected.
3. Step 2.1, as a pull request of its own that changes no output.
4. Steps 2.2 and 2.3, then 2.4: the first transfer that a person can try.
5. The trials of 3.0 at the same time as 2.5 and 2.6, so that their result is known before M3.

## 12. Sources

Chrome: [native messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging),
[side panel](https://developer.chrome.com/docs/extensions/reference/api/sidePanel),
[activeTab](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab),
[permissions](https://developer.chrome.com/docs/extensions/reference/api/permissions),
[store policy changes of 2026](https://developer.chrome.com/blog/cws-policy-updates-2026).

Terms: [OpenAI](https://openai.com/policies/row-terms-of-use/), [Anthropic](https://www.anthropic.com/legal/consumer-terms),
[Google](https://policies.google.com/terms), [Perplexity](https://www.perplexity.ai/hub/legal/terms-of-service). This is not legal advice.

Export and import: [ChatGPT](https://help.openai.com/en/articles/7260999-how-do-i-export-my-chatgpt-history-and-data),
[Claude export](https://support.claude.com/en/articles/9450526-export-your-claude-data),
[Claude memory](https://support.claude.com/en/articles/12123587-import-and-export-your-memory-from-claude),
[Gemini import](https://support.google.com/gemini/answer/16868299), [Gemini export](https://support.google.com/gemini/answer/16920332),
[Perplexity](https://www.perplexity.ai/en-GB/hub/legal/self-serve-data-options).

MCP on websites: [ChatGPT](https://help.openai.com/en/articles/12584461-developer-mode-apps-and-full-mcp-connectors-in-chatgpt-beta),
[Claude](https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp).

Agents: [Claude Code hooks](https://code.claude.com/docs/en/hooks), [Codex hooks](https://developers.openai.com/codex/hooks),
[Codex plugins](https://developers.openai.com/plugins/build/plugins), [Antigravity plugins](https://antigravity.google/docs/build-plugins/).

Formats: [PAM](https://portable-ai-memory.org/spec/v1.0/), [OMP](https://openmemoryprotocol.com/spec/).

Most pages were read through a tool that summarises, and some only in part. Read a page in full before building on it.
