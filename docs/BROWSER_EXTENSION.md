# Browser Extension

A side panel in Chrome and Brave that carries context packs to AI websites. This document replaces the specification that centred on
replacing uploads, which no website documents. Plan and acceptance: `PRODUCT_ROADMAP.md`, M3. Decisions: ADR-030 to ADR-034.

**Status, 2026-12-25: the panel is connected to the installed Pannier, on macOS.** It shows the stored packs, copies text, and
inserts it into the message box of ChatGPT, Claude, Gemini and Perplexity after a click. **On the real websites it passed a check by hand with an account on ChatGPT and on Claude, in Chrome
on macOS (section 8).** **Gemini and Perplexity passed automatic checks on the real websites
without an account, and a check by hand with an account.** You always send the message yourself.

## 1. What works

| Wanted | State |
|---|---|
| Side panel | Built. The icon opens it |
| Locally stored packs | Built. All spaces. The panel reads them and cannot change them |
| Opened pack files | Built. They stay in the memory of the local program and are forgotten when the panel closes |
| Search in all packs | Built. The engine ranks by relevance (whole words, English forms). Parts that contain all words letter by letter follow, which finds the start of a word and other languages |
| Choose what matters | Built, by hand. Goal, requirements and decisions are always included, as in the terminal |
| Token budget | Built, with the estimate of the engine and its reserve of 15 %. What does not fit is left out whole; the panel says how many parts, and the text names them. No exact counts yet |
| Preview | Built. Copying is only possible from the preview, which shows exactly the text that is copied |
| Copy with structure and sources | Built. The text of `render_selected` in Python |
| Warning for likely secrets and hidden characters | Built, for exactly the text of the preview. What it cannot find: section 9 |
| Insert into ChatGPT and Claude | Built, section 9. What was tried where: section 8 |
| Insert into Gemini and Perplexity | Built, section 9. What was tried where: section 8 |

## 2. Try it

Needs macOS, an installed Pannier (in this repository: `.venv`), Node.js 22.18 or newer, and Chrome or Brave 120 or newer.

```bash
cd apps/extension && npm ci --ignore-scripts && npm run build
```

Open `chrome://extensions` (or `brave://extensions`), turn on "Developer mode", choose "Load unpacked" and select `apps/extension/dist`. Then connect it once:

```bash
pannier browser install
```

| Command | |
|---|---|
| `pannier browser install` | Lets the extension start Pannier. `--data-dir` for another folder of packs. Run it again after Pannier was moved to another environment |
| `pannier browser status` | Starts the registered program once and checks its answer. Exit code 1 if there is no working connection |
| `pannier browser uninstall` | Removes both files that `install` wrote. Packs stay |

`install` writes two files: `com.tokenless.browser_host.json` in `~/Library/Application Support/Google/Chrome/NativeMessagingHosts`, and the program
`browser-host` in the data folder. Brave reads the folder of Chrome, so one registration is for both.

## 3. Parts

```text
panel (src/panel) -> ContextService (src/service.ts) -> HostService (src/host.ts)
                                                              |  native messaging: standard input and output
                                                        tokenless_context.browser.host
                                                              |-- requests.py      checks requests, six methods, reads only
                                                              |-- render_selected, cautions, PackIndex, loads, PackStore
                                                              '-- tokenless_core   ranking and token counts
src/panel/insert.ts -> src/sites/tab.ts -> chatgpt.ts, claude.ts, gemini.ts, perplexity.ts   which tab, permission, what a website looks like
                                        -> page.ts                      the only code that runs in a website, once for each request
```

| Part | Does | Must not |
|---|---|---|
| `src/panel` | Views, choices, settings | Know the rules of packs |
| `src/host.ts` | Connection, time limit, putting divided answers together, names for failures | Interpret packs |
| `brand/` of the repository | Logo, icons, typeface, colours and controls, copied by `build.mjs` | Be written again in the extension |
| `src/worker.ts` | Lets the icon open the panel | Listen to messages |
| `src/sites` | Adapters, permission, message box | Know packs, press a key or a button, tell the panel anything from a page but one word |
| `tokenless_context/browser` | Messages, checks, registration | Have rules of its own for packs, text or ranking |

**Nothing is written twice any more.** The layout, the estimate, the patterns for secrets and the check of files in TypeScript were removed (ADR-031).

**Why native messaging.** The browser starts the program for one extension and ends it with the panel. There is no port that a website or another
program could try, no password to store, and nothing that must already run. A local HTTP service would need all of that. The cost is a registration for each system.

**The panel talks to the program directly**, not through the worker as first planned. The worker then needs no listener for messages, so there is
nothing that a page, a tab or another extension could send to. The code that runs in a website has no access to the program either.

## 4. Protocol, version 1

Request `{v, id, method, params}`, answer `{id, result}` or `{id, error: {code, message}}`. An answer above 240,000 characters is sent as parts of its JSON text
`{id, part, parts, text}`, because the browser takes at most 1 MB in one message.

| Method | Parameters | Returns |
|---|---|---|
| `hello` | | Protocol, version, size limit of files |
| `pack.list` | | Title, revision, date and space. No content |
| `pack.get` | `pack` | What can be chosen, in the order of the text. No hashes of documents and no paths of files on this computer |
| `pack.find` | `question` | At most 100 matches with about 240 characters around the place |
| `pack.render` | `pack`, `revision`, `entries`, `evidence`, `budget`, `with_text` | Status, counts, warnings; the text only with `with_text`, for the preview |
| `pack.open` | `text` | Checks the text of a file and keeps it in memory |

- Every parameter is required, and nothing else is accepted. Types, lengths, IDs and numbers are checked before anything is read.
- **No method takes a path, and none writes, changes or deletes a pack.** Methods of the roadmap for documents, forms and exact counts are not built.
- `revision` is the one that the user saw. If the pack was changed since, there is no text, and the panel shows the pack again.
- Limits: a pack 20 MiB, 100 opened files with 100 MiB together, 1,000 characters for a search, a budget of 1,000,000.

## 5. Threat model

Worth protecting: the content of packs, the other files of the user, and the text that is handed to an AI.

| Who | Could try to | What prevents it | Tested |
|---|---|---|---|
| A website | Reach the program or the panel | No port. Pages have no native messaging. No code that stays in a page, no listener, `externally_connectable` is empty, no file of the extension can be loaded by a page | Chrome and Brave, page on 127.0.0.1 |
| Another extension | Reach the program or the panel | The registration names one extension ID; the browser refuses others. The program also compares the origin that it is started with. No listener | Chrome and Brave, with a second extension |
| One of the four websites, or code in its pages | Learn about packs that were not inserted; get a message sent | A page gets the previewed text only, after the click. The function in the page has no connection to the program and returns one word from a fixed list. **Not prevented:** the website sees inserted text at once, before you send it, and can do with it what its code does | Test pages |
| A manipulated pack file | Crash, run as markup, use up memory or time | Limits and all checks of `loads`; text is only set as text; very long words are divided before the search | Python tests, both browsers |
| Text in a pack that gives orders to the AI | Change what the AI does | Marks with a part of the digest, and the statement that it is data. **This reduces prompt injection and does not prevent it** | Python tests |
| A damaged or false request | Crash the program or read more | Strict checks; an error never repeats content; the log gets the type of an error only | Python tests |
| Someone who changes the extension itself | Read all packs through the panel | No code from elsewhere, no network, no package at run time. **Not prevented:** a manipulated build has the rights of the panel | Policy and requests tested |
| Another program of the same user | Read the packs, change the registration, or start the program with the right origin | **Not prevented.** It can read `context.sqlite3` directly. The check of the origin is no protection against it | |

**Decisions**

- The panel can read **all** packs in all spaces, without a further question. `install` says so. Agents over MCP are limited to spaces, because there a model asks and not the user.
- Permissions are `nativeMessaging`, `scripting`, `sidePanel` and `storage`. `nativeMessaging` shows a warning when the extension is installed. There is no access to any site at first; `scripting` alone gives none.
- Access to `chatgpt.com`, `claude.ai`, `gemini.google.com` and `www.perplexity.ai` is optional, asked for one by one in the click on "Insert", and can be removed in the panel.
- The security policy of the pages forbids every connection. Only the budget is stored in the browser.
- The program does not use the network, and a test forbids network modules in the package.
- What is copied is in the clipboard, which other programs can read, and what is pasted goes to the provider of the website.

## 6. The extension ID

The ID is `bjmacecanalghpoahndbnnoginamined`. Chrome calculates it from `key` in `static/manifest.json`, so it is the same in every folder and on every computer.
`EXTENSION_ID` in `tokenless_context/browser/__init__.py` must agree; a test compares them.

- `key` is a public key and not a secret. Its private half was never saved. It is not needed for unpacked extensions or for a store.
- The key does not prove who made an extension: anyone can load an unpacked one with the same `key`. It needs a person who installs it in developer mode.
- **For a release:** the Chrome Web Store may give the item an ID of its own. Upload it unpublished, copy the public key from the developer dashboard into `key`, and change `EXTENSION_ID`
  in the same commit. Users then run `pannier browser install` again. Do this before the first release, and never change the ID afterwards. Not tried yet.

## 7. When something fails

| Situation | The panel |
|---|---|
| Not registered | Shows `pannier browser install` and "Try again". No restart of the browser is needed |
| Program does not start, or another ID is registered | "No connection", and `pannier browser status` |
| Program was stopped | Starts it again with the next click. Opened files must be opened again |
| No answer within 20 seconds | Stops the program and says so |
| Different protocol | Asks to update both |
| A stored pack is damaged | The search counts it and shows the others |

If the environment of Python is in `Desktop`, `Documents` or `Downloads`, macOS may ask once whether the browser may use that folder. The owner uses it from `Desktop`, and the connection works; whether macOS asked was not noted.

## 8. Tests

| Command | |
|---|---|
| `python -m pytest tests/unit/test_context_selection.py tests/unit/test_context_cautions.py tests/unit/test_browser_host.py` | Selection, search, warnings, requests, messages, origins, registration |
| `npm run check`, in `apps/extension` | Lint, types, 16 tests of the connection and the addresses, build |
| `npm run test:browser`, in `apps/extension` | 21 steps in Chrome and in Brave with the real program, through the real `pannier browser install`, in a temporary home folder. `SHOTS=folder` saves pictures |
| `npm run test:insert`, in `apps/extension` | 20 steps for each of the four websites in each browser (ChatGPT 22), then 2 with other tabs and permissions (`tabs`), 6 with other fields over a chat (`dialogs`), and 5 more for the plain text field of ChatGPT and Perplexity (`fields`), in the real side panel (`HEADED=1` shows the window), on test pages with the real editors ProseMirror, Tiptap, Quill and Lexical under the addresses of the websites. One alone: `node test/insert.ts chrome gemini`. Nothing is loaded from the internet |
| `node test/live.ts chrome look`, in `apps/extension` | The real websites without an account: inserts made-up text and sends nothing. One alone: add `gemini`, for example |
| `npm run live`, in `apps/extension` | **For a person:** a temporary profile with the real websites and a checklist. You sign in and answer the browser. Some only: `npm run live -- gemini perplexity` |

The page of the panel is tested in a tab; one step checks that the icon opens the real side panel and that it starts a program of its own.

Passed on 2026-12-25 with Chrome 159.0.8154.113 and Brave (same Chromium) on macOS arm64. In the browser test, the profile folder of Chrome is given on the command line. The everyday profile of the owner: loaded and connected, reported by the owner. Not tested: Windows, Linux
(`install` refuses there), Edge, a screen reader, dropping files, and use by a person over some time. **The browser test is not part of CI yet.**

**Insertion: evidence by kind.** macOS arm64, 2026-12-25.

- *Test page:* automatic, pages of ours with ProseMirror, Tiptap or a text field, Chrome 159 and Brave.
- *Simulated permission:* automatic. "No" is played, and access is given on the browser's page for extensions.
- *Signed out:* automatic on the real website, Chrome 159 and Brave.
- *Signed in:* **by hand, by the owner, on the real website** in the everyday Chrome 159.0.8154.113, with the real question of the browser. Reported as "all ok" for the six steps on each website, without pictures or the words of the panel.

| Criterion of phase 4 | Test page | Simulated permission | Real ChatGPT, signed out | Real ChatGPT, signed in | Real Claude, signed in |
|---|---|---|---|---|---|
| Website and message box are found | Passed | | Passed | Passed | Passed |
| The previewed text is inserted and is the same | Passed | | Passed | Passed | Passed |
| Nothing is sent | Passed: no key, click or submit in any step | | Passed: no message | Passed | Passed |
| A second insertion asks first | Passed | | Passed | Passed | Passed |
| Words of the user stay with "Add below" | Passed, also for selected text and for words typed during the insertion | | Not tried | Passed | Passed |
| Undo after "Replace all" | Passed | | Not tried | Passed | Passed |
| No message box: a clear state | Passed | | | | Passed on the page to sign in, automatic |
| "Deny" inserts nothing | | Passed | Not tried | Passed | Passed |
| "Allow" leads to the insertion | | Partly | Not tried | Passed | Passed |
| "Remove access" | | Partly | Not tried | Passed | Passed |

**Phase 4 is closed**, for Chrome on macOS. Not shown on the real websites with an account: Brave, long contexts, which a website may turn into a file, and packs with other languages, tables or much code. After a change of a website the
check by hand has to be repeated: `npm run live`.

**Phase 5, Gemini and Perplexity.** macOS arm64, 2026-12-25, Chrome 159.0.8154.113 and Brave (same Chromium), temporary profiles.

| Criterion | Test pages, both websites | Real Gemini, signed out | Real Perplexity, signed out | Signed in, by hand |
|---|---|---|---|---|
| Website and message box are found | Passed | Passed | Passed | Passed |
| The previewed text is inserted | Passed, the same | Passed. For most visitors in another form, see below | Passed, the same letter by letter | Passed |
| Nothing is sent | Passed: no key, click or submit | Passed: no message, same address | Passed: same address | Passed |
| A second insertion asks first | Passed | Passed | Passed | Passed |
| "Add below" keeps the words of the user | Passed | Passed | Passed | Passed |
| "Replace all", then undo | Passed | Passed | Passed | Passed |
| Other languages, emoji, Markdown, code | Passed | Letters kept; the number of a numbered line became part of a list | Passed, the same | Not on the checklist |
| 15,347 and 31,167 characters | | Passed | Passed | Not on the checklist |
| 196,344 characters | Passed, also 704,313 | **Cut off** after about 31,800; the panel says so | **Refused**: the website wants a file and an account; the panel says that the text is not in the box | Not on the checklist |
| Box appears late, is drawn again, is missing, twice or locked | Passed | | | Not on the checklist |
| Renamed box, old message being edited, instructions of a Gem or project | Passed: nothing is inserted | | | A chat with messages is on the checklist; the rest not tried |
| "Allow" and "Deny" in the real question of the browser | Played only | Not tried | Not tried | Passed |

*Signed in, by hand:* the owner went through the checklist of `npm run live -- gemini perplexity` on both real websites on 2026-12-25 and reported it as passed.
The report is for the whole list: no results for single steps, no browser version, no pictures. After a change of a website it has to be repeated.

The other two after the change: ChatGPT and Claude passed their 21 steps on test pages in both browsers. The real ChatGPT without an account passed in both, up to 196,344 characters; the real Claude shows its page to sign in, in Chrome.
The check by hand with accounts was **not** repeated.

**After the correction of A1 and A2** (audit, `IMPLEMENTATION_ASSESSMENT.md`, section 14), 2026-12-25, macOS arm64, Chrome 159.0.8154.113 and Brave:

- Test pages: 178 of 178 steps for the four websites in both browsers. New: pages with one field for settings, one search field, one editor for feedback, all of them together, a box that is known by its label only, and a page that changes to settings after the click.
- Real websites without an account, both browsers: ChatGPT passed up to 196,344 characters. Gemini and Perplexity gave the same results as before. Claude shows only its page to sign in, so no insertion was tested there.
- **With an account:** the owner reported on 2026-12-25 that insertion still works on ChatGPT and on Claude after the change. By hand, without browser version, single steps or pictures. So a known place finds the box there, without the general search. Real pages for settings were not reported. The procedure for them is in `IMPLEMENTATION_ASSESSMENT.md`, section 14.

**After the correction of A8,** the same day and browsers: test pages 246 of 246 steps, 68 of them with settings, feedback, instructions or a search over a chat, where every other field is compared byte for byte. Real websites without an account: as before, without dialogs. **With an account, 2026-12-26: ChatGPT refused a usual new chat with "Composer unavailable", so insertion failed there. Claude inserted into a new chat, and with its settings open it was refused and the field stayed the same. Settings of ChatGPT: not tested. ChatGPT got another known place on the same day: 248 of 248 steps on test pages, and it then inserted into a new chat on the real website** (`IMPLEMENTATION_ASSESSMENT.md`, section 14).

## 9. Insertion into the four websites

**What the user does:** three steps, named at the top of the panel: search a pack (Packs), choose from it and set the budget (Choose), and "Preview", "Insert into Chat", allow the website the first time, look at the text in the message box, send it.

| State in the panel | When | "Insert into Chat" |
|---|---|---|
| Website not supported | Another website, or a page of the browser | Off |
| Permission required | No access yet. The browser hides the address of the tab, so the panel cannot say more | Asks which chat is open, then the browser asks for that website |
| Permission not given | The answer was no | Can be tried again |
| ChatGPT detected (or another) | Looking for the message box, up to 5 seconds | Off |
| Composer unavailable | No known message box, or several; or after the click, a dialog keeps the cursor or the box was replaced | Off, "Check again" |
| Ready to insert | Exactly one was found | On |
| The message box has text, or this context is already there | Nothing was changed | "Add below", "Replace all", "Cancel" |
| Inserted | Compared: every letter is there. Spaces and line ends are not compared | On |
| Inserted, with differences | The website changed the form, for example `x` into code | On |
| Only a part was inserted | The beginning is there and the end is not. Undo it on the website, and lower the budget | On |
| Insertion failed | The text is not in the box, is too long for it, or the page changed | On, or off if it is too long. "Copy" always works |

**Adapters.** The files `chatgpt.ts`, `claude.ts`, `gemini.ts` and `perplexity.ts` in `src/sites` have a name, one origin, the places where the message box is, and places that are never it. They do not know each other. The steps to find a box:

1. The known places in order, best known first. A place counts only if exactly one visible, writable box is there. If there are several, the search ends.
2. Otherwise none. The panel does not guess. That a page has only one text field says nothing: settings, feedback, Gems and projects have one too.

For ChatGPT and Claude, a place is the name that the website gave to its message box, or the whole label of the box together with the kind of editor. For ChatGPT, a mark of its editor (`data-composer-markdown`) in a form counts too. A part of a label or "an editor in a form" is not enough. Old messages, navigation, searches and dialogs are never it.
Until 2026-12-25, these two accepted the only text field of a page (A1 of the audit).

**Only into this box.** Right before the text is written, the box is looked for again. It must be the same one, and the cursor must be in it. Otherwise nothing is written, and the panel says "Composer unavailable". The text never follows the cursor into another field (A8 of the audit).

**How text gets in.** A text field gets it as typed text, an editor as a paste. Lines are never typed into an editor, because a line end could count as Enter, and Enter sends. `page.ts` presses no
key and no button. Existing text is changed only after a choice, and the undo of the editor brings it back.

**Privacy**

- The code runs in a page only while a preview is shown and after the user allowed this website: a look for the message box when the preview or the tab opens, and the insertion after the click. It does
  not run in the background and nothing of it stays in the page.
- The look returns whether there is a box. Only the insertion reads the text of the message box, inside the page, to see whether it is empty and to compare. The panel gets one word and never the text.
- Old messages are not read. The search for a box looks at the kind and place of elements, not at their text.
- The context goes into the page and nowhere else. **From then on the website has it, also before you send it.**

**Warnings in the preview.** The program looks through the finished text, the same one that is inserted, so every part of it is included: title, entries, reasons, code and its path, quotes, their sections and the titles of sources. A warning names
the entry or quote, and for paths and titles also the part, but never the text that was found. What is not in the text gives no warning. Limits:

- Only known forms are found: private keys, tokens of AWS, GitHub, Slack and Google, `sk-` keys, signed web tokens, passwords in addresses, and `password = …` with similar English names. Other secrets, short ones, encoded or divided ones and personal data are not found.
- An example such as `api_key = your_key_here` gives a warning too. Nothing is blocked, so it can be ignored.
- Hidden characters are tag characters, marks that change the direction of text, and some without width. The joiners in emoji, Persian and Indian languages are not reported, because they belong there. Letters that only look like others are not found.
- The same finding twice in one entry is one warning. If only the finished text shows a finding, for example across two parts, the warning may say "The text" without a closer place.

**What can go wrong**

- A dialog over the chat may keep the cursor. Then the panel says "Composer unavailable" and writes nothing. Close the dialog and try again. If it does not keep the cursor, the text goes into the message box behind it, where you may not see it at once.
- The websites change without notice. Then "Composer unavailable" or "Insertion failed" is shown, and copying still works.
- ChatGPT, Claude and Perplexity may turn a long paste into an attached file. The panel then says that the text is not in the box and that it may be a file. How long is too long is not known.
- An editor may show empty lines and Markdown in its own way.
- The places in `chatgpt.ts` and `claude.ts` for signed-in users come from earlier knowledge. The owner reported that the box is still found with an account after the general search was removed, but not which of the places finds it. The label of the box is English, so for other languages only the first places count.
- **Gemini, form:** for most new visitors it turns lines that begin with "- " into a real list, and "1. " into a numbered one; for one visitor it did not. Every word stays. The panel says "Inserted, with differences", and the next click says "The message box has text" and not "This context is already there".
- **Gemini, length:** without an account the box kept about 31,800 characters. With an account this is not known. The limit is not written into the extension: the result is compared.
- **Perplexity and ChatGPT keep text that was not sent** and show it again when the page is opened again, seen without an account. Inserted context stays there until you delete or send it.
- Perplexity: about 31,000 characters were taken as text and 196,000 as a file. The border between them is not known.
- **Gemini and Perplexity:** what old messages look like comes from earlier knowledge, because they need a message that was sent. If a guess is wrong, two boxes fit and nothing is inserted, unless the box for an old message is the only one. A third place accepts a label or hint that only partly fits, so another editor of the same kind could still fit there. This was not part of A1 and is unchanged.
- As long as one of the four websites has no permission, the panel cannot tell it from any other page, and says "Permission required" there too.
- The terms of ChatGPT, Claude and Perplexity forbid automated access. Whether an insertion after a click counts was not settled (`PRODUCT_ROADMAP.md`, section 10, decision 2).

A website counts as supported only after a recorded check on the live website, with date and browser version.

## 10. Sources

Read on 2026-12-25: [native messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging),
[`key` in the manifest](https://developer.chrome.com/docs/extensions/reference/manifest/key),
[side panel](https://developer.chrome.com/docs/extensions/reference/api/sidePanel), [permissions](https://developer.chrome.com/docs/extensions/reference/api/permissions),
[scripting](https://developer.chrome.com/docs/extensions/reference/api/scripting), [activeTab](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab).
They were searched for these points, not read in full. That Brave reads the folder of Chrome was found by trial, not in a document.
