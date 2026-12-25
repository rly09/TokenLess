# Implementation Assessment

Audit of the repository against the original vision, on 2026-12-24 at commit `ddc6269` (`feature/installable-foundation`).
The plan that follows from it is `PRODUCT_ROADMAP.md`. No code, branch, benchmark data or pull request was changed by the audit.

**Update, same day: milestone M2 (context packs) is built and merged into `main`.** Section 9 has the results. Sections 1 to 8 show the state before it, except where they say otherwise.

**Update, 2026-12-25: a prototype of the extension's side panel exists**, on the local branch `feature/m3-browser-extension`, not pushed or merged. Sections 10 to 13 have the results, and section 14 the audit before a release.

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
- Not in CI. Not tried on Windows and Linux, in Edge, or with a screen reader. There is no icon, because TokenLess has no logo.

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

1. Phase 5 is not committed, the branch was never pushed, and so CI has never run for M3. The extension has no job in CI. *Phase 5 was committed later, without a push.*
2. There is no license.
3. There is nothing to install for a user without Node.js and developer mode: no package, no icons in the manifest, no privacy notice for a store, and the ID for a store is not settled.
4. The conditions of M3 in the roadmap are not met. The owner has to reduce them or keep M3 open.
5. A1 and A2. *Corrected, see below; real pages for settings were not checked.*

### Proposed checklist for the release of M3

- [x] A2 corrected, with tests
- [x] A1 corrected, with tests; insertion on ChatGPT and Claude with an account reported by the owner after the change
- [ ] Real pages for settings of ChatGPT and Claude are refused
- [ ] A3 to A6 corrected or accepted
- [ ] Scope of M3 decided, roadmap and ADRs changed to match
- [ ] Documents above corrected; connection of the extension in the `README.md`
- [ ] Phase 5 reviewed and committed; branch pushed; CI passed on Linux, Windows and macOS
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
| Real pages for settings | **Not reported** |
