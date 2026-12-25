# Implementation Assessment

Audit of the repository against the original vision, on 2026-12-24 at commit `ddc6269` (`feature/installable-foundation`).
The plan that follows from it is `PRODUCT_ROADMAP.md`. No code, branch, benchmark data or pull request was changed by the audit.

**Update, same day: milestone M2 (context packs) is built and merged into `main`.** Section 9 has the results. Sections 1 to 8 show the state before it, except where they say otherwise.

## 1. Result

- **The document half of the vision is built and tested.** Extraction, search, budget, citations, MCP server and Python package work.
- **The half that connects AI tools does not exist.** There is no extension, no context pack, no conversation model and no importer: no code, only a specification of the extension.
- **Most of what is missing can use the engine as it is.** Ranking works on chat messages without a change. Four additive changes in the core are needed (section 4).
- **The hardest problems are not in the engine:** installing the program for people without Python, what the websites' terms allow, and export formats without documentation.

| Vision | State | Share that exists |
|---|---|---|
| 1. Browser extension for four sites | **Missing** | Specification, engine behind it |
| 2. Portable packs, transfer | Was missing. **Now built and merged**. One transfer from ChatGPT to Claude on the live websites (section 9) | Section 9 |
| 3. Conversation import, management | **Missing** | Nothing. The desktop "conversations" are saved questions about PDFs |
| 4. Compression, token counts, retrieval | **Done for PDFs**, missing for other text | Most |
| 5. Agents: plugins, skills, hooks | **Partial** | MCP server and one skill. No plugin, no hook |
| 6. Distribution | **Partial** | Installable wheels on three systems. Nothing published, no license |

## 2. How it was checked

| Check | Result |
|---|---|
| All tests, macOS arm64, Python 3.15 | 703 passed |
| Lint and types | Clean, 195 files |
| CI of pull request 3 | All 15 jobs passed. Draft, can be merged |
| Search in `packages` for extension, native messaging, packs, handoff, importers | No such code |
| Four chat messages given to the engine as passages, in a script outside the repository | Ranked correctly. The output called them pages (section 4) |
| Platform rules | Official pages read on 2026-12-24; list in the roadmap, section 12 |

Not checked: the four websites themselves, a real export file, native messaging in practice, any AI model.

## 3. Inventory

**Done** means that it works and has tests. **Partial** names what is missing.

### Engine (`packages/core`)

| Capability | State | Use for the remaining product |
|---|---|---|
| PDF parsing in a limited process | Done. Limited, not sandboxed | Extension |
| Layout, notes, captions | Done; ADR-014 not accepted | Extension |
| Tables | Partial: only with rules | |
| OCR | Missing; scanned pages are reported | |
| Chunks, BM25, semantic, hybrid | Done, English only | Conversations and packs too |
| Selection within a budget, omissions listed | Done, wording fixed to PDFs | Packs, after change C1 |
| Exact repeats left out | Done within one context | Packs |
| Token counts | Exact for OpenAI tokenizers, estimate for others | All |
| Several documents in one ranking | Partial: only in the desktop package | Change C3 |
| Limit on parallel parsers | Partial: in the MCP and desktop packages, each for itself | Change C4 |
| Public API with contract test | Done (pull request 3) | Base of the new layer |
| Quality of answers | **Not measured.** Evidence retention was: 98.9 % on 92 questions with hybrid search | No claim about answers |

### Integrations

| Part | State | Missing |
|---|---|---|
| MCP server, 5 tools, stdio | Done | Several documents, `read_pages`, packs |
| Codex | Partial | Tested with a real model on one paper. No plugin |
| Claude Code | Partial | Connects; not tested with a real model. Skill copied by hand |
| Antigravity | Partial | Configuration accepted, connection not tested |
| Claude Desktop, Cursor, VS Code | Not tested | |
| Plugins, hooks | Missing | |
| Extension, host, site adapters | Missing | |
| Command line | Done for PDFs | Packs, browser registration |
| Desktop application | Done as a checkout; window tested on macOS only | Frozen |

### Reusable, but in the wrong place

| Code | Where | Needed by | Move to |
|---|---|---|---|
| Document service, partial passages, replies that fit a budget | `tokenless_mcp`: `service.py`, `partial.py`, part of `render.py` | Browser host | `packages/context` |
| Background jobs with bounded queue | `tokenless_mcp/jobs.py`; imports nothing from MCP | Browser host, importers | `packages/context` |
| Joined index of several documents | `tokenless_desktop/services/corpus.py`; the function `join` is nearly independent | Packs, conversations, MCP | Core |

Without these moves the browser host would be a third copy of the same logic.

## 4. Technical blockers

| # | Blocker | Evidence | Solution | Blocks |
|---|---|---|---|---|
| B1 | Selection always writes page marks and "document excerpts" | Test with chat messages: `[p. 2] Decision: use SQLite…` | C1: renderer as a parameter, present one as default | M2 |
| B2 | Two rules made for documents bring irrelevant messages along: neighbours of the same section are added (messages have no sections), and everything is returned if the question's words are poorly covered and the budget allows it | Same test: 1 message matched, all 4 were returned. With `neighbors=0` and `min_confidence=0` only the right one | Own selection settings for messages, or grouping of question and answer. Decide by a test on sample conversations | M2 |
| B3 | The index store drops its tables when the format changes | `indexing/store.py`, `_prepare` | Own database with migrations | M2 |
| B4 | The engine takes a path and stores a hash of it. Bytes from a browser would need a temporary file and leave a useless entry each time | `ContextEngine.index` | C2: `index_source(SourceFile)`; the type is public already | M3 |
| B5 | Parsers are limited for each program, not together | `issues/0002` | C4. It covers one process only: MCP server and browser host still do not know of each other. Low default limits, stated openly | M3 |
| B6 | `tokenless` is a command of the core, which must not know the new package | `cli.py` | Subcommands found through a Python entry point group | M2 |
| B7 | The host must be registered per user and browser; on Windows in the registry | Chrome documentation | `tokenless browser install`, tested in CI | M3 |
| B8 | Messages to the browser are limited to 1 MB | Chrome documentation | Divided answers | M3 |
| B9 | The browser stops an idle service worker after 30 s; an open native port keeps it alive | Chrome documentation | Port open only during work; work continues in the host and can be joined again | M3 |
| B10 | `[semantic]` and the parser make a packaged program large and need testing when frozen | `ARCHITECTURE.md`, section 4: frozen Windows program not tested | Trial 3.0 | M7 |

## 5. External blockers

| # | Blocker | Who | Effect |
|---|---|---|---|
| X1 | Terms of ChatGPT, Claude and Perplexity forbid automated extraction or access. Extensions are not mentioned | Owner, with legal advice | No reading of conversations. The design does not need it. Insertion on a click seems a smaller risk but is not confirmed as allowed |
| X2 | No license. The repository is private and the packages refuse upload | Owner | No publication |
| X3 | Export formats of ChatGPT and Claude have no public schema. Third-party guides describe a message tree and, for large accounts, several numbered files | Owner: one export of an own account for each, kept outside the repository. A ChatGPT export can take 7 days, so **ask for it early** | M4 cannot be verified without them |
| X4 | Perplexity does not document its export format. For Gemini, third-party guides disagree about the file layout | Same | Not promised |
| X5 | Accounts for the stores, signing for macOS and Windows | Owner | M7; some have fees |
| X6 | Websites accept local MCP servers only through internet-facing addresses or tunnels | None | Extension is needed |

## 6. Options considered

| Question | Chosen | Others, and why not |
|---|---|---|
| How the browser reaches the engine | Native messaging | *Local HTTP service*: open port, own authentication, and a program that must already run. *Engine inside the extension* through WebAssembly: no installation, but large, the PDF worker has no process there, and untested. Worth a look in trial 3.0 for packs alone |
| Rewrite packs in TypeScript | No | No installation needed, but two implementations of ranking, budget and counting |
| Pack format | Own, small, JSON | *PAM 1.0*: about lasting memories, no decision or requirement type. *OMP 2.0*: whole conversations, draft. No adoption found for either. *Markdown only*: origin and status get lost |
| Who condenses a chat | The user's own AI, with a form | *Local model*: large download, unmeasured quality. *Paid API*: excluded. *Rules*: cannot find decisions reliably |
| First version of the extension | Panel with copy on four sites, insertion on two | *One site complete*: cannot show a transfer. *Four adapters at once*: most effort in the part that breaks most |
| Order of packs and extension | Packs first | The panel would have nothing to carry. Packs are useful at once through MCP and the terminal |
| Where the shared layer lives | One new package | *In the core*: mixes conversations into the engine. *In the MCP package*: the browser would depend on MCP |

## 7. Documents that disagree

To correct with the milestone that touches them:

- `BROWSER_EXTENSION.md`: sections 6 and 7 forbid collecting conversations; sections 3 to 5 centre on replacing uploads, which no site documents.
- `PROJECT_VISION.md`, section 6 and `docs/README.md`: "document optimization layer" only.
- `API_SPECIFICATION.md`: an HTTP service that is not planned any more.
- `MCP_SPECIFICATION.md`: tools and parameters that were deliberately not built.
- `DEVELOPMENT_ROADMAP.md`: phases 3 to 6 in the old order.
- `PLATFORM_SUPPORT.md`: 690 tests at an older commit; it is 703 now on the developer computer.
- `AGENTS.md`, section 2: names documents in the root folder; they are in `docs/`.
- `DECISIONS.md`: ADR-014 to ADR-026 are "Proposed", although the code follows them.

## 8. Confidence

| Statement | Confidence | What would settle it |
|---|---|---|
| Packs and their transfer can be built on the present engine | High | Step 2.1 |
| Native messaging works on three systems | High; documented, not tried here | Trial 3.0 |
| Text can be inserted into all four sites | Medium; not tried | Trial 3.0 |
| The form gives complete packs | Medium; depends on the model | Sample tasks of M2 |
| ChatGPT and Claude exports can be read | Medium | A real export |
| People without Python will install it | Low | Trial 3.0, then testers |
| Fewer tokens lower a user's bill | Not claimed | Usage reported by a provider |

## 9. Results of M2

Built on 2026-12-24 on top of `ddc6269`. Commit `cfadd47`, merged the same day with [pull request 5](https://github.com/rly09/TokenLess/pull/5). Format, commands and limits: `CONTEXT_PACKS.md`. Decisions: ADR-027, ADR-028.

| Part | Where |
|---|---|
| Format 1.0, JSON Schema, digest, checks | `packages/context`: `model.py`, `codec.py`, `schema/` |
| Storage, files, warnings | `store.py`, `files.py`, `caution.py` |
| Text within a budget, Markdown | `render.py` |
| Quotes from PDFs, and checking them | `evidence.py` |
| Form for the user's own AI | `form.py` |
| `tokenless pack` with ten commands | `cli.py`; hook in the core's `cli.py` |
| Three MCP tools, off by default | `packages/mcp`: `packs.py`, `server.py` |

| Check | Result |
|---|---|
| All tests, macOS arm64, Python 3.15, when built | 845 passed (703 before) |
| The same on `main` at `51d2da8`, with later changes | 869 passed |
| Lint, formatting, types | Clean, 214 files |
| Built wheels in a new environment | Passed: create, export, import, verify, render, load through MCP |
| Digest computed by JavaScript (Node.js) | Equal |
| [Full CI run](https://github.com/rly09/TokenLess/actions/runs/51619037712) on `main` at `8b94c67`, Python 3.11 and 3.15 | Passed. Linux x64, Linux arm64 and macOS: 833 tests, 25 skipped. Windows: 825, 33 skipped. Built wheels in a new environment: Linux x64, Windows, macOS |
| CI of [pull request 6](https://github.com/rly09/TokenLess/pull/6) (`51d2da8` has the same files) | Tests on the four systems, clean installation on Linux and Windows, lint and types passed, each with one Python version. No full run |
| One transfer from ChatGPT to Claude on the live websites, by copy and paste | **Done once**, on 2026-12-24. It found that headings lose their markers (below) |
| Real models in two coding agents | No result recorded here |
| After the fix of the handoff form, macOS arm64, Python 3.15 | 907 passed, 38 of them new. Lint, formatting and types clean, 218 files. CI: see the pull request of the fix |

**What became of the blockers of section 4**

| # | |
|---|---|
| B1, B2 | Did not block packs. They use the ranking only, with a text of their own. Both stay open for conversations (M4) |
| B3 | Solved for packs: own database, never dropped |
| B6 | Solved: entry points, tested. Another package cannot replace a command of the core |
| B4, B5, B7 to B10 | Unchanged |

**Mistakes in the plan.** It expected two changes in the core and the move of the document service before packs. Neither was needed. The estimate "four additive changes in
the core are needed" is still right for the whole product, not for M2.

**Found while building**

- Searching for identifiers (`_identifier_parts` in `retrieval/analysis.py`) takes time that grows with the square of the length of a word: 6 s for 20,000 characters,
  23 s for 40,000. Packs split such words. **PDFs are not protected.** Not changed, because benchmarks depend on this code: change C5 in the roadmap.
- The form cannot be checked against the chat, so a forgotten requirement stays unnoticed unless the user sees it. Only a trial with real models shows how often it happens.
- A word with thousands of the letter "y" and certain endings made the word stemmer fail with `RecursionError`, so a hostile PDF could stop indexing or a question. It was found while
  working on the slow search. **Fixed** in [pull request 6](https://github.com/rly09/TokenLess/pull/6). The new code gives the same stems on the test documents and on generated words.
- **Headings without markers.** The reply that was copied from ChatGPT's website had lost the `#` of every heading. All 25 entries became notes, some with the name of the next section at their end, and the pack got no title from the reply.
  Claude still named every statement in its answer, but notes may be left out when the budget is small, while requirements and decisions may not.
  **Fixed** (`form.py`). The same reply now gives 1 goal, 4 requirements, 4 decisions with reasons, 3 open questions, 5 next steps, 4 facts, 1 code entry with its path
  and 3 notes: 25 entries, the same as with the headings restored by hand. The reply is a test fixture. The corrected text was not pasted into Claude's website again.
- **Subheadings of a section** (`Requirements`, then `For Windows`) cannot be placed safely: under `Decisions`, "Rejected alternatives" would turn a rejected option into a decision.
  Decided: what stands below becomes notes, with or without markers, and `create` and `add` name such headings in a warning. A wrong section is worse than none.
- State of the slow search on 2026-12-24: a fix is written, but not committed or merged, and waits for approval.
