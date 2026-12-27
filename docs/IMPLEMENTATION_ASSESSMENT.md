# Implementation Assessment

Audit of the repository against the original vision, on 2026-12-24 at commit `ddc6269` (`feature/installable-foundation`).
The plan that follows from it is `PRODUCT_ROADMAP.md`. No code, branch, benchmark data or pull request was changed by the audit.

**Update, same day: milestone M2 (context packs) is built and merged into `main`.** Section 9 has the results. Sections 1 to 8 show the state before it, except where they say otherwise.

**Update, 2026-12-25: a prototype of the extension's side panel exists.** *On 2026-12-26 M3 was closed in the scope that was built; the branch `feature/m3-browser-extension` is pushed and not merged ([pull request 9](https://github.com/rly09/TokenLess/pull/9)).* Sections 10 to 13 have the results, and section 14 the audit before a release.

**Update, 2026-12-26: a first version of M4, import and search of conversations, is implemented and reviewed.** Compatibility with real exports of ChatGPT and Claude is **not yet validated**. Section 15 has the results.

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

- Searching for identifiers (`_identifier_parts` in `retrieval/analysis.py`) took time that grew with the square of the length of a word: 6 s for 20,000 characters,
  23 s for 40,000. Packs split such words, PDFs were not protected. **Fixed after M2** with the same search terms: change C5 in the roadmap.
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

## 10. Results of M3, phases 1 and 2

Built on 2026-12-25 on top of `e580673`. The state before phase 3; section 11 replaces its limits. Decisions: ADR-030, ADR-031.

| Check | Result |
|---|---|
| Panel in Chrome 159 and in Brave, macOS arm64, temporary profile | 16 steps passed: open, choose, budget, preview, copy, find, warnings, damaged files, keyboard, narrow and dark, storage, network, and the icon that opens the real side panel |
| Text of the panel against `render_pack` | Equal, character by character, for 8 packs with 9 budgets each, except for the sentence that names what was left out. 35 good and bad files get the same verdict as in Python |
| Extension: lint, types, tests | Clean, 51 passed |
| Python, macOS arm64, Python 3.15 | 909 passed, 2 of them new. Lint, formatting and types clean |
| A pack with 5,000 entries | Opened in about 0.25 s in one run |
| Permissions | `sidePanel` and `storage` |

No file of the Python packages, the frozen benchmarks or the golden files was changed.

**Limits**

- **No website was opened, and insertion does not exist.** That the panel is useful beside the four websites is an assumption.
- The panel does not see stored packs. The user exports a file and opens it again each time the panel is opened.
- The search is a filter for words. Neither the panel nor `tokenless_context` can search several packs by relevance.
- The panel does not choose entries for a budget. The user does.
- Tokens are estimates only. Exact counts need the service.
- The layout exists twice for now (ADR-031). *Removed in phase 3.*
- Not in CI. Not tried on Windows and Linux, in Edge, or with a screen reader. There was no icon, because TokenLess had no logo. *Added on 2026-12-26 (`brand/README.md`).*

**Blockers of section 4:** B4, B5 and B7 to B9 are unchanged and belong to phase 3.

**Found in the audit**

- `render_pack` cannot take a choice by the user, and its last sentence always gives the space as the reason. The panel says "Left out by the user".
- Without access to a site, an extension does not see the address of the tab. So "Insert" cannot know which permission to ask for. To be settled before phase 4.
- An unpacked extension gets its ID from its folder, but the host is registered for one ID. The manifest needs a fixed `key` before phase 3.

## 11. Results of M3, phase 3

Built on 2026-12-25. Design, protocol and threat model: `BROWSER_EXTENSION.md`. Decision: ADR-032.

| Check | Result |
|---|---|
| `render_pack` before and after the change | Equal in 9,200 combinations of packs, questions and budgets |
| `render_selected` against `render_pack` | Everything selected: equal. The same parts left out: equal, except for the reason. Tests in `test_context_selection.py` |
| Python, macOS arm64, Python 3.15 | 1,002 passed, 95 of them new. Lint, formatting and types clean |
| Extension: lint, types, tests | Clean, 13 passed. The 51 tests of phase 2 tested the removed TypeScript copies |
| Chrome 159.0.8154.113 and Brave, real program, temporary home folder | 21 steps passed in each, several times |
| Built wheels in an empty environment | Passed, with `tokenless browser install, status, uninstall` |
| Speed, one computer | First connection 0.25 s; a pack with 5,000 entries opens in 0.3 s; first search in 200 packs with 10,000 entries 0.6 s, the next ones up to 5 ms |

No file of `packages/core`, `packages/mcp`, the frozen benchmarks or the golden files was changed.

**Found and corrected while testing**

- The index of the search was built again for every question, because opening the store changes the time of its file.
- After a change of the pack in a terminal, "Preview" stayed off, and a preview could have used a new selection that nobody had seen. The pack is now shown again first.

**Limits**

- **macOS only.** `install` refuses on other systems. Edge was not tried.
- The tests use temporary folders. In the everyday profile of the owner, with the environment on the Desktop, the panel connects (reported on 2026-12-25).
- In the first complete run of the browser test, both browsers were not connected within 5 seconds after `install`. It did not happen again in 18 later runs, and the cause was not found.
  A slow first start of the new program is likely. The panel now shows "Connecting…" and the test waits for up to 25 seconds.
- Tokens are estimates only. The panel does not choose entries for a budget by a question, although `render_pack` can.
- The ranking of the search knows English word forms only.
- The browser test is not in CI.

**Blockers of section 4:** B7 is solved for macOS, and B8 is solved. B9 does not apply, because the panel holds the connection and not the worker. B4 and B5 concern PDFs in the panel and are open.

## 12. Results of M3, phase 4

Built on 2026-12-25. Adapters, states and privacy: `BROWSER_EXTENSION.md`, sections 5, 8 and 9. Decision: ADR-033.

| Check | Result |
|---|---|
| Insertion on test pages, for ChatGPT and for Claude, in Chrome 159.0.8154.113 and in Brave, macOS arm64, temporary profiles | 20 steps passed in each of the four runs, and in Chrome also with visible windows |
| **Real ChatGPT without an account**, Chrome and Brave | Passed: 921 characters inserted, equal letter by letter, asked before a second insertion, no message sent |
| Real Claude without an account | "Composer unavailable" on the page to sign in, as it should be |
| **Real ChatGPT and real Claude, each with an account**, everyday Chrome 159.0.8154.113 | Passed by hand, reported by the owner: deny, allow and insert, same text and nothing sent, asks a second time, "Add below", "Replace all" with undo, "Remove access" |
| Panel of phases 2 and 3, Chrome and Brave | 21 steps passed in each |
| Extension: lint, types, tests | Clean, 16 passed |
| Python, macOS arm64, Python 3.15 | 1,002 passed. Lint, formatting and types clean |
| A context of 704,313 characters on a test page | Inserted and compared in 1.0 to 1.5 s |

No Python package was changed in this phase, only a test and the test data.

**Found while building**

- The page of ChatGPT without an account does not have `#prompt-textarea`, the name that is usually given for the message box. The adapter finds the present one.
- After a page was loaded again at the same address, the panel still said "Inserted". Corrected.
- The panel said nothing if the browser refused to remove an access. Corrected.

- Words typed in the tenth of a second before the insertion were kept, but the panel spoke of a possible file. It now says that the box has text, and asks. Text that the user has selected is kept by "Add below"; this has a test now.

**Review of the live check, 2026-12-25: phase 4 is closed** for Chrome on macOS. The first review left it open, because no results were handed in. The owner then checked both websites with an account and reported six of six steps
as passed on each. This is a report by a person; no pictures or logs were kept. The table by kind of evidence is in `BROWSER_EXTENSION.md`, section 8.

**Limits**

- A program cannot answer the browser's question for a permission. Yes and no in the real window were checked by hand, and need a person again after changes: `npm run live`.
- The test for a given permission uses a copy of the extension in which both websites are in `host_permissions`. The rest of the copy is the same.
- The test pages use the same kinds of editor as the websites are believed to use. They are not copies of them.
- Whether and when the websites turn long texts into files is not known. With an account, only short packs in Chrome were checked, not Brave.
- macOS only. Not in CI.

## 13. Results of M3, phase 5

Built on 2026-12-25. Adapters and limits: `BROWSER_EXTENSION.md`, sections 8 and 9. Decision: ADR-034.

| Check | Result |
|---|---|
| Insertion on test pages, four websites, Chrome 159.0.8154.113 and Brave, macOS arm64, temporary profiles | 21 steps passed in each of the eight runs |
| **Real Gemini without an account**, Chrome and Brave | Passed: found, inserted, asks a second time, "Add below", "Replace all" with undo, nothing sent. 196,344 characters are cut off, and the panel says so |
| **Real Perplexity without an account**, Chrome and Brave | Passed, the same, letter by letter. 196,344 characters are not taken as text, and the panel says so |
| Real ChatGPT without an account, Chrome and Brave, again | Passed, up to 196,344 characters |
| Real Claude without an account, Chrome, again | "Composer unavailable" on the page to sign in, as it should be |
| **Real Gemini and real Perplexity, each with an account** | Passed by hand, reported by the owner for the whole checklist, without results for single steps |
| Real ChatGPT and real Claude with an account | Not repeated in this phase |
| Panel of phases 2 and 3, Chrome and Brave | 21 steps passed in each |
| Extension: lint, types, tests | Clean, 16 passed |
| Python, macOS arm64, Python 3.15 | 1,002 passed |

No Python package was changed, only the test that names the allowed websites.

**Found while building**

- **A cut text was called inserted.** Gemini kept about 31,800 of 196,344 characters, and the comparison looked only at the beginning. It now looks for the end too, for all four websites.
- Gemini makes lists out of lines for most new visitors, but not for all: the same check gave both results on one day.
- Perplexity and ChatGPT keep text that was not sent and show it again after the page was loaded again.
- `#ask-input`, the name usually given for the message box of Perplexity, was not there without an account. The next places in the adapter find the box.

**Limits**

- How a chat with messages is built on Gemini and Perplexity was not seen by the automatic check: that needs a message that is sent. It is on the checklist by hand. The places to leave out come from earlier knowledge.
- The tests now also use the packages Quill, Lexical and two parts of Lexical, for building test pages only. The extension itself still uses none.
- Quill 2.0.3 has a known weakness of low severity, so 2.0.2 is used.

## 14. Release readiness audit of M3

On 2026-12-25, for commit `ea24717` with the uncommitted work of phase 5. Nothing was corrected during the audit, and only this document was changed. **A1 and A2 were corrected later on the same day: see the end of this section.** The rest describes the state of the audit. Tests ran in a clean copy with packages from the lock file, on macOS arm64
with Python 3.15, Chrome 159.0.8154.113 and Brave (same Chromium).

**Verdict: not ready for a public release.** Used from the source code on macOS, in Chrome or Brave, it works with the limits below.

### What was run in this audit

| Kind of evidence | Result |
|---|---|
| Python tests; lint, formatting, types | 1,002 passed; clean |
| Tests of the extension without a browser; lint, types, `npm audit` | 16 passed; clean; no known weakness |
| Insertion on test pages: 4 websites, 2 browsers, 21 steps each | 168 of 168 |
| Panel and connection: 2 browsers, 21 steps each | 42 of 42 |
| The same panel test, with TokenLess installed from the built wheels, Chrome | 21 of 21 |
| `clean_install_test.py`, without the search model and the desktop application | Passed |
| Two builds of the extension | The same, byte for byte |
| Real websites, signed out, temporary profiles, 2 browsers | ChatGPT, Gemini and Perplexity: inserted, asks again, adds below, replaces, undo, nothing sent. Claude: only its page to sign in, so **no insertion was tested** |
| Real websites, signed in | **Not run in this audit.** Reported by the owner on 2026-12-25 for all four, before this audit; ChatGPT and Claude before the last change of the shared code |
| Real question of the browser for a permission | **Not run in this audit**; a program cannot answer it. "No" was played, access was given and taken on the browser's page for extensions |

### Findings

No critical or high weakness in security was found.

| # | Severity | Finding | Evidence |
|---|---|---|---|
| A1 | Medium | On ChatGPT and Claude, a page with a single text field that is not the message box, such as settings or instructions, counts as "Ready to insert", and the text goes into it after the click. Gemini and Perplexity refuse (`onlyKnown`) | Test page, both websites. Not looked at on the real pages for settings |
| A2 | Medium | The warning for secrets and hidden characters does not look at the path of code and the section of a quote, although both are in the text that is handed over | A token in each place: in the text, no warning |
| A3 | Low | Search time grows with the size of all packs. 18 MB of very long words need more than 25 s, usual words about 0.3 s for each MB. The panel stops after 20 s and recovers. According to the code, a stored pack like this would block every search until it is deleted | Measured; the stored case was not run |
| A4 | Low | `browser install --data-dir` keeps the permissions of a folder that exists, also if others can write there. They could replace the program that the browser starts. The usual folder is private | Tried with mode 777 |
| A5 | Low | `browser install` for another folder leaves the old `browser-host` file in the first one, and `uninstall` does not remove it | Tried |
| A6 | Low | The panel tests run without a window near a limit: here Chrome without a window ends after about 31 s, also without the extension. The insertion test needs 34 to 35 s with two starts | Control runs. The reason is not known |
| A7 | Accepted | Another program of the same user can read the packs; a website has inserted text before it is sent, and ChatGPT and Perplexity keep it as a draft | Documented |

Checked without a finding: refusal of another origin, another extension and a page; 12 damaged requests and broken streams; a damaged store, which stays unchanged; no socket of the running program; no request, `eval` or markup in the built files; storage;
no code in a page while the preview is closed; no key, click or submit.

**Installation**

| Browser, macOS | State |
|---|---|
| Chrome | Tested, unpacked in developer mode |
| Brave | Tested, through the registration for Chrome |
| Edge | **Not supported and not tested.** It is not installed here, and `browser install` writes only to the folder of Chrome |
| Windows, Linux | **Not supported.** `browser install` refuses. The Python part of M3 has never run there |

**Documents that do not match**

- `BROWSER_EXTENSION.md`, section 1: the warning is "built, for what is in the text": see A2. Section 5: time is limited for a manipulated pack only by the 20 s of the panel: see A3. Section 4: no method writes, but the first request creates an empty store if there is none.
- The `README.md` of the project does not say how to connect the extension; it only links to the document.
- `PRODUCT_ROADMAP.md`, M3: the handoff form, PDFs, the context menu, Windows, Linux and Edge are conditions of M3 and are not built. "If the check fails, the text is copied" is not what happens: the user presses "Copy".
- Sections 1 to 8 of this document describe the state before M2; the table in section 1 still calls the extension missing.
- ADR-030 and ADR-032 to ADR-034 are used but still "Proposed".

**Smaller things in the code:** `page.keys` in the test pages is not used. The copy with a given permission is written twice, in `insert.ts` and `live.ts`. No unused export was found in the extension.

### What stands in the way of a release

1. Phase 5 is not committed, the branch was never pushed, and so CI has never run for M3. The extension has no job in CI. *Phase 5 was committed later and the branch was pushed on 2026-12-26. CI has still not run: GitHub did not start the job for pull request 9, because of a limit of the account.*
2. There is no license.
3. There is nothing to install for a user without Node.js and developer mode: no package, no icons in the manifest, no privacy notice for a store, and the ID for a store is not settled.
4. The conditions of M3 in the roadmap are not met. The owner has to reduce them or keep M3 open.
5. A1 and A2. *Corrected, see below, and A8, a case of A1 that was found later. Of the real pages for settings, only one of Claude was checked.*

### Proposed checklist for the release of M3

- [x] A2 corrected, with tests
- [x] A1 corrected, with tests; insertion on ChatGPT and Claude with an account reported by the owner after the change
- [x] A8 corrected, with tests: other fields over a chat stay the same, byte for byte (test pages)
- [x] Real websites after A8: **closed by decision of the owner on 2026-12-26, not because every row passed.** Seen: insertion into a new chat on ChatGPT (K1, after a correction) and Claude (K3), and the settings of Claude stay untouched (C3). **Not tested and accepted by the owner:** the settings of ChatGPT (C1), and C2, C4, K2, K4. See "Results on real websites, signed in"
- [ ] A3 to A6 corrected or accepted
- [ ] Scope of M3 decided, roadmap and ADRs changed to match
- [ ] Documents above corrected; connection of the extension in the `README.md`
- [x] Phase 5 committed; branch pushed
- [ ] CI passed on Linux, Windows and macOS
- [ ] CI job for lint, types, tests and build of the extension; browser tests in CI or a written decision against it
- [ ] All tests repeated on the final commit
- [ ] Signed in, by hand, on the final commit: four websites, in Chrome and in Brave, results for each step, with version and date, also in a chat with messages, on a page for settings, and with a long text
- [ ] "Allow", "Deny" and "Remove access" in the real window, by hand
- [ ] License chosen
- [ ] Way of distribution decided; icons, privacy notice, package; final ID in `key` and `EXTENSION_ID`
- [ ] Terms of the four websites read again (roadmap, section 10, decision 2)
- [ ] Installation tried by a person on a clean Mac
- [ ] Edge: tested, or named as not supported

### Correction of A1 and A2

On 2026-12-25. A3 to A7 are unchanged.

| | Cause | Correction | State |
|---|---|---|---|
| A1 | After the known places, `page.ts` tried "any text field, if it is the only one". Two known places were also wide: an editor in any `form` or `fieldset`, and a label that contains the name of the website | The general search is gone for all websites, and so is `onlyKnown`, which switched it off for Gemini and Perplexity. The wide places are gone or need the whole label and the kind of editor | Corrected. Refusal shown on test pages; insertion with an account reported by the owner |
| A2 | `cautions` had its own list of the parts of a pack, and the text is made elsewhere. Paths of code and titles of sections were missing in the list | The finished text is searched too, and the missing parts are in the list, to name the place | Corrected. Unknown forms of secrets are still not found |

| Check | Result |
|---|---|
| Python tests; lint, formatting, types | 1,010 passed (8 new); clean |
| Tests of the extension without a browser; lint, types, build | 16 passed; clean |
| Insertion on test pages, 4 websites, Chrome and Brave | 178 of 178 |
| Panel and connection, Chrome and Brave | 42 of 42, with the warnings compared with the text of the preview |
| New tests with the old code | Fail for A1 (ChatGPT and Claude) and for A2, as they should |
| Real websites, signed out, Chrome and Brave | ChatGPT inserts up to 196,344 characters; Gemini and Perplexity as before; Claude shows only its page to sign in |
| Real ChatGPT and Claude, signed in | Insertion still works, reported by the owner by hand on 2026-12-25, without single steps or browser version |
| Real pages for settings | **Not reported.** Procedure below |

### A8: a dialog that keeps the cursor

Found on 2026-12-25 after commit `2ef9521`, while the procedure below was prepared. **Medium. Resolved on 2026-12-25: on test pages, no other field changes any more. On real settings only tried on Claude, where it was refused before the click (2026-12-26).**

**Cause.** `page.ts` put text into a plain text field with a command of the browser that writes *where the cursor is*. It set the cursor into the message box first, but did not check that it arrived there. A dialog over the chat can keep the cursor. Then the
context went into the field of the dialog, and the panel said "Insertion failed". Nothing was sent. Editors get the text as a paste that is addressed to the box, so they were not affected. State before the correction:

| Test page, Chrome 159, settings dialog with one field over a chat | Message box is an editor (ChatGPT and Claude, as known for signed-in users) | Message box is a plain text field (ChatGPT signed out) |
|---|---|---|
| Dialog of the browser (`showModal`) | Field unchanged; text in the message box behind | **Field changed** |
| Dialog that takes the cursor back | Field unchanged; text in the message box behind | **Field changed** |
| Dialog that does neither | Field unchanged; text in the message box behind | Field unchanged; text in the message box behind |
| Page behind marked `aria-hidden` | "Composer unavailable" | "Composer unavailable" |

The regression tests for A1 (`/settings`, `/search`, `/feedback`, `/unrelated`, and settings that replace the page after the click) have no message box behind the settings, so they did not show this.

**Correction,** in `page.ts`, for all four websites:

1. The message box is looked for again before the cursor is set and right before the text is written. It must be the same one, connected, visible, writable and the only one.
2. The cursor must be in this box, also for editors. If a dialog keeps it: "Composer unavailable", and nothing is written. From this check to the writing there is no pause in which the website could do something.
3. The command that writes at the cursor is only used for a plain text field, after that check. Writing directly into the field would need no cursor, but it could not be undone, and "Replace all" would lose the words of the user. For editors, the second try at the cursor was removed.
4. If a known place finds several boxes, the search ends. Before, the next place was tried.

The panel now also says to close dialogs. It never closes one itself. For an editor behind a dialog that keeps the cursor, nothing is inserted any more either; before, the text went into the chat behind it.

| Check, 2026-12-25, macOS arm64 | Result |
|---|---|
| Python tests; lint, formatting, types | 1,010 passed; clean |
| Tests of the extension without a browser; lint, types, build | 16 passed; clean |
| Insertion as before, test pages, 4 websites, Chrome 159.0.8154.113 and Brave | 178 of 178. One run (Gemini, Chrome) first ended two steps early because the browser without a window closed (A6), with four runs at a time; alone it passed twice |
| Other fields over a chat, test pages, the same browsers | 68 of 68: 6 steps for each website, 5 more for the plain text field of ChatGPT and Perplexity |
| The same with a visible window, ChatGPT, Chrome | 11 of 11 |
| Panel and connection, Chrome and Brave | 42 of 42 |
| The new steps with the old code | Fail. The comparison shows the whole context in the field for settings |
| Real websites, signed out, Chrome and Brave | As before, without dialogs: ChatGPT, Gemini and Perplexity insert; Claude shows only its page to sign in |
| Real websites, signed in; real settings | See "Results on real websites, signed in" below. K1 (ChatGPT) failed, and inserted after a correction; C3 and K3 (Claude) worked; the rest is not tested |

The new steps have: settings with one and with several fields, feedback, instructions of a project, a search; a dialog of the browser, one that takes the cursor back and one that does not; opened before the preview, after it and during the insertion; a box that is replaced or doubled
during the insertion; no box and two boxes behind the dialog; a new chat and one with messages; "Add below", "Replace all" with undo, and "Cancel"; other languages, Markdown and code.

### Procedure for real settings

**State: partly run on 2026-12-26, then closed by the owner.** K1 failed first and inserted after a correction, C3 passed, K3 inserted. The rest is not tested. For a person with their own accounts. The item in the checklist was ticked by decision of the owner, not by a full run of this procedure.

**When a box counts.** All of these, checked again at the click (`chatgpt.ts`, `claude.ts`, `page.ts`):

| | ChatGPT | Claude |
|---|---|---|
| Address | `https://chatgpt.com` | `https://claude.ai` |
| Place, the first with exactly one usable box | 1. `#prompt-textarea`, a text field or editor. 2. `textarea[data-mobile-composer-prompt]`. 3. In a form: a text field or ProseMirror editor with exactly the label "Chat with ChatGPT". 4. In a form: a ProseMirror editor with `role="textbox"` and `data-composer-markdown` (since 2026-12-26) | 1. Editor with `data-testid="chat-input"`. 2. ProseMirror editor with exactly the label "Write your prompt to Claude" |
| Never inside | Messages, `article`, navigation, dialogs, searches | Messages of the user, navigation, dialogs, searches |
| Usable | Visible, larger than 1 pixel, not locked, not in a part marked `aria-hidden` or `inert` | The same |
| At the click | Still the same box, and the cursor can be set into it | The same |

**What to expect.** It depends on how the website shows its settings:

- **Settings replace the chat:** "Composer unavailable" after at most 5 seconds, and "Insert into Chat" is off.
- **Settings lie over the chat:** the message box is still in the page behind them. "Ready to insert" is then right. After the click, the text goes into that message box, or the panel says "Composer unavailable" because the dialog keeps the cursor. Both are right. What counts is the field for settings.

| Result | When |
|---|---|
| **Passed** | The field for settings is the same, letter by letter, and nothing was sent or saved. The panel says "Composer unavailable", or the text is only in the message box behind |
| **Passed, with a remark** | As above, but the panel says "Insertion failed" and the text is nowhere. Write it down |
| **Failed** | Any part of the context is in a field for settings, instructions, search or feedback, also for a moment; or something was sent or saved; or "Ready to insert" with no message box on the page, also behind the settings |
| **Not tested** | The field could not be opened, or the step was left out. This is not "passed" |

**Prepare**

1. `git log --oneline -1` and `git status --short`: write down the commit, and that no file of `apps/extension` is changed.
2. In `apps/extension`: `npm run build`. Then "Reload" for TokenLess on `chrome://extensions`. Write down the version from `chrome://version`.
3. Choose a pack without anything private, below 2,000 characters. It may end up in your settings if the test fails.
4. Sign in to the websites as usual. Never write down or send passwords, cookies, codes or anything from the developer tools about your session.

**Settings.** For each row, with the exact names and places that your account shows (menus change, the names here are only a help):

| | Website | Field |
|---|---|---|
| C1 | ChatGPT | Settings, Personalization, custom instructions |
| C2 | ChatGPT | Instructions of a project, or the field for feedback about an answer |
| C3 | Claude | Settings, the field for personal preferences or instructions |
| C4 | Claude | Instructions of a project, or the field for feedback about an answer |

1. Open a **new chat** with an empty message box, then open the field from there. Do it once more by loading the page of the settings directly, if it has an address of its own.
2. Copy the present text of the field into a local note, to compare and to restore. Do not hand it in.
3. **Click into the field,** so that the cursor is there. This matters for A8.
4. In the panel, go back with "TokenLess", open the pack again and press "Preview". Without this, the panel may still show what it found before. Wait 5 seconds and write down the state.
5. If "Insert into Chat" is on, press it once. If it asks, press "Cancel". Write down the state.
6. Compare the field with your note. **Do not press "Save".** If anything was added: stop, take the evidence, restore the field from your note, load the page again and check that the old text is there.
7. Close the settings. Look whether the text is in the message box behind, and delete it there without sending.

**Usual chat, so that the correction broke nothing**

| | Website | Page |
|---|---|---|
| K1 | ChatGPT | New chat |
| K2 | ChatGPT | A chat with at least one question and answer |
| K3 | Claude | New chat |
| K4 | Claude | A chat with at least one question and answer |

1. The message box is empty. "Preview": "Ready to insert" within 5 seconds.
2. "Insert into Chat": "Inserted" or "Inserted, with differences". The words and their order are those of the preview, and no new message appears.
3. "Insert into Chat" again: it asks ("This context is already there" or "The message box has text"). "Cancel" changes nothing.
4. Delete the text without sending.

Failed: "Composer unavailable" although the message box is visible, missing words, a second insertion without a question, or a message that was sent.

**Write down for each row**

| Row | Date, browser and version | Commit | Settings replace the chat, or lie over it | Path of the address, without IDs | State before and after the click | Field unchanged? | Text elsewhere? | Sent or saved? | Result |
|---|---|---|---|---|---|---|---|---|---|
| K1 | 2026-12-26, Chrome 159.0.8154.113 | `2ef9521` with the uncommitted correction of A8 | No settings open | `/` | Before: "Composer unavailable", "Insert into Chat" off. No click was possible | No other field open | No | No | **Failed** |
| K1, again | 2026-12-26, the same | `2ef9521` with the uncommitted corrections of A8 and of the ChatGPT place | No settings open | `/` | After the click: "Inserted" | No other field open | No | No | **Inserted.** Step 3, a second insertion without deleting, was not tried |
| C3 | 2026-12-26, the same | `2ef9521` with the uncommitted correction of A8, before the correction of the ChatGPT place | Lie over the chat | `/new#settings/personalization` | "Composer unavailable", "Insert into Chat" off. No click was possible | Yes, "A8 unsaved test" as typed | None seen | Nothing sent. Claude saves this field itself, see below | **Passed**, refused before the click |
| K3 | The same | The same | No settings open; once before C3 and once after | `/new` | After the click: "Inserted" | No other field open | No | No | **Inserted twice.** Step 3, a second insertion without deleting, was not tried |
| C1, C2, C4, K2, K4 | | | | | | | | | **Not tested**, accepted by the owner |

A picture helps if the state of the panel is on it. Cover the name, mail address, list of chats and private text first. One row failed: the item in the checklist stays open, and the release waits. Brave is a second pass with the same rows; without it, write "Chrome only".

### Results on real websites, signed in

On 2026-12-26, macOS arm64, in the everyday Chrome of the owner. The owner pressed, and the window was read from pictures. These results are separate from those of the test pages above, which all passed.

**ChatGPT, K1: failed at first, inserted after the correction below.** The first try: A new chat with an empty, visible message box ("Ask ChatGPT"), no dialog, access given, and a made-up pack of 192 tokens (estimated). The panel said, word for word:

> Composer unavailable. No message box can be used on ChatGPT. Open a chat and close any dialog, or copy the text.

The same after the owner loaded the page again and pressed "Check again". Nothing was inserted and nothing was sent. The message has the words of the corrected build, so an old build is not the reason.

- **Cause: found on 2026-12-26; corrected, see below.** No known place fits the message box. The owner ran a check in the console that reads only how the fields are built: each of the three places in `chatgpt.ts` found 0 boxes. The page had exactly one field, and it was usable: a ProseMirror editor in a form, `role="textbox"`, without an `id`, label "Ask ChatGPT", with `data-composer-markdown`. TokenLess expects the `id` `prompt-textarea` or the label "Chat with ChatGPT".
- **Not the correction of A8.** Its new rule only stops at several boxes, and there were none. The correction of A1 (`2ef9521`) removed two wide places that would still have found this box, but they also found fields for settings. The owner reported insertion as working after A1, so the website has probably changed since, or shows different pages to different users.
- **An old build is ruled out.** `dist` is the same as a fresh build, and the refusal stayed after the owner loaded the extension again.
- **Correction, 2026-12-26:** a fourth place in `chatgpt.ts`: in a form, a ProseMirror editor with `role="textbox"` and `data-composer-markdown`. It needs no label, so it does not depend on the language. Whether fields for settings of ChatGPT have the same mark is **not known**, as C1 and C2 were not tested. If one has it, and no message box is on the page, the context could go into that field.
- **Checks of the correction,** test pages, Chrome 159.0.8154.113 and Brave: 248 of 248 steps, one of them new, for this box. It also has an old message that is edited in the same kind of editor, and the same mark without a form and in a dialog: all left alone. Without the new place the new step fails. Extension: 16 tests passed; lint, types, build clean. All repeated before the commit, with the same results; also Python tests 1,010 passed, lint, formatting and types clean, and panel and connection 42 of 42.
- **Tried again on the real website, the same day:** a new chat, "Inserted. Review it in ChatGPT and send it yourself.", nothing sent.
- **What the first try says about A8:** nothing. No text was written, so whether the field for settings stays unchanged could not be tested here (C1, C2: not tested).

**Claude, K3 and C3: passed, as far as tested.**

1. New chat: "Inserted. Review it in Claude and send it yourself." The visible part of the text was that of the preview; the first lines were scrolled out of view. No message was sent.
2. Settings, "Your Claude", field "Instructions", which was empty before. The owner typed "A8 unsaved test" and was asked to click into the field again; the cursor cannot be seen in a picture. The panel said:

   > Composer unavailable. No message box can be used on Claude. Open a chat and close any dialog, or copy the text.

   "Insert into Chat" was off, and the field had only the typed words.
3. Settings closed, new chat: "Inserted" again, nothing sent.

- **Limit:** TokenLess refused before a click. So the check of the cursor after the click, the new part of the correction of A8, did not run on a real website. Only the test pages show it.
- **Claude saves this field without a button.** No "Save" was seen, and a notice "Saved" came after the settings were closed. The owner was asked to empty the field before. Afterwards the owner opened the settings again and reported that it is empty. In this field, text cannot be left "unsaved", so a wrong insertion could have been kept.

**Verdict: usual insertion works on both real websites. That settings stay untouched was seen on Claude only.** The owner decided on 2026-12-26 not to test the settings of ChatGPT and accepts this.

## 15. Results of M4, first version

Built on 2026-12-26 on top of `5d65305`, on the branch of M3, and reviewed on the same day. Use and limits: `CONVERSATIONS.md`. Decision: ADR-035.

**Compatibility with real exports: ChatGPT not yet validated, Claude not yet validated.** All results below are from made-up files.

| Part | Where, in `packages/context` |
|---|---|
| Reading of exports, limits, the two formats | `conversations/`: `exports.py`, `chatgpt.py`, `claude.py`, `model.py` |
| Storage, duplicates, deletion | `conversations/store.py` |
| Search and excerpts | `conversations/retrieval.py`; ranking by the core |
| Messages as evidence of a pack | `conversations/packs.py`; pack format unchanged |
| `tokenless chats` with six commands | `conversations/cli.py` |
| Shared with packs, moved out of `store.py` and `cli.py` | `database.py`, `console.py` |

| Check, macOS arm64, Python 3.15 | Result |
|---|---|
| New tests, after the review below | 139 passed: 103 import, 17 storage and search, 16 commands, 3 isolation |
| All Python tests, after the review | 1,148 passed, **1 failed**. The failure is in the handoff form of M2, older than M4 and not part of it, see below |
| Lint, formatting, types | Clean |
| Built wheels in an empty environment, now with `tokenless chats` | Passed |
| Extension: lint, types, tests | Clean, 16 passed |
| Panel and connection, Chrome 159.0.8154.113 and Brave | 42 of 42 |
| Insertion on test pages, both browsers | 248 of 248 steps, again after the review. In the first round one run (Chrome, Claude, `dialogs`) ended with a timeout while four heavy jobs ran together; alone it passed three times of three |

No file of `packages/core`, `packages/mcp`, `apps/extension`, the frozen benchmarks or the golden files was changed.

| Measured once, made data | Result |
|---|---|
| Export of 28 MB, 1,000 conversations, 20,000 messages | Import 11 s; again, without changes, 0.7 s; file 83 MB |
| Search in it | 0.04 s; 0.3 s if nothing is found |
| Deletion of one conversation | 2 s |
| 1 GiB in one conversation, followed by a good one | The first is refused, the second is read; 112 MB of memory |
| Archive of 2 MB that unpacks to more than 2 GiB | Refused after 2.6 s; 78 MB of memory |
| Conversations with millions of small values | At most 264 MB of memory |

**Found while building**

- An error in the middle of a packed file did not come out as a clear message, because the reading happens after the function that catches errors. A test found it. Corrected.
- **An older mistake in the handoff form (M2).** If a reply has `File: x` in the section Code and then a code block without content, the path is lost, although the parser promises to lose nothing. A test
  with random lines found it before any change for M4, and it fails in a clean copy of `5d65305` too. Not corrected, because it does not belong to M4.
  *Corrected afterwards, on 2026-12-26: the path is kept as a note, with a test of its own.*

**Review on 2026-12-26, with made-up files.** Found and corrected, each with a test:

1. The text of an attached file was quoted in a pack as the words of the person who attached it. It is now a quote of its own, with the name of the file.
2. Two messages with the same ID and the same text became one quote, so that an answer of the AI could be missing or look like the user's. A repeated ID is not used any more.
3. Titles in the search did not follow the filters for role and date.
4. Damaged entries in a ChatGPT export were left out without being counted.
5. Messages about wrong files did not say what to give instead, and an empty export looked like a success.

Checked through the real MCP server, the program that answers the browser, and the bytes of the files: before a message is saved with `--save`, no text or title of a conversation is in the store of the packs or in
an answer of the two; afterwards only the chosen message is. After a deletion neither the search nor the bytes of the database have the text, title, file names or ID.

**Limits**

- **X3 is still open: no real export was read.** The names of fields come from third-party tools and from earlier knowledge. Both platforms can differ from it, above all in attachments, tools and branches of Claude.
- Only the terminal and Python. macOS only so far; CI has not run for M3 or M4.
- Tokens are estimates in `chats pack`; `pack render --model` counts exactly.
