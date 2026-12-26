# Context Packs

A context pack is one file with the state of a task: goal, requirements, decisions, open questions, code, and quotes from PDFs with their pages.
You make it where the work was done and use it in another AI tool. TokenLess creates, checks and shortens packs on your computer. It uses no
network, API key or AI model.

Status: first version (milestone M2 of `PRODUCT_ROADMAP.md`). Decisions: ADR-027 and ADR-028. One transfer from ChatGPT to
Claude was made on the live websites. **Not measured:** how well real models continue from a pack in general.

## 1. Move a task from one AI tool to another

1. Show the request and send it to the AI that you are working with:

   ```bash
   tokenless pack form
   ```

2. Save its answer as `reply.md`, and make a pack. This uses tokens of your own chat, and the AI can forget something, so read the result.

   ```bash
   tokenless pack create --form reply.md --platform chatgpt
   ```

   ```bash
   tokenless pack inspect ID
   ```

3. Get the text for the next tool and paste it there:

   ```bash
   tokenless pack render ID --budget 4000 --out context.md
   ```

Copying from a website can lose the `#` of the headings. TokenLess then finds the sections by the names in the form, each alone on its line and starting with a capital letter,
if there are at least two different ones. If the structure is not clear, the text
stays where it was, as notes or in the entry above. So check the result with `inspect`, above all if the reply was changed or translated.

A heading that the form does not have, such as "For Windows" under Requirements, starts **notes**, because its list can also be the opposite of the section, such as "Rejected alternatives" under
Decisions. A warning names these headings. Notes can be left out when the budget is small, so add what must stay with `tokenless pack add ID --requirement "..."`.

A coding agent can load the pack itself (section 5). For another computer, use `export` and `import`.

You can also write the entries yourself, and quote a PDF:

```bash
tokenless pack create --title "Lease" --goal "End it by March" --pdf lease.pdf --question "What is the notice period?"
```

## 2. Commands

`ID` is the start of a pack ID, at least 4 characters. `ID_OR_FILE` also takes a pack file.

| Command | |
|---|---|
| `create --title T` | New pack. Entries: `--goal`, `--requirement`, `--decision`, `--open-question`, `--next-step`, `--fact`, `--note`, each repeatable. `--form FILE` reads a reply, `-` standard input. `--pdf FILE --question Q` quotes passages |
| `add ID` | The same options, as a new revision. `--supersedes ENTRY` replaces an entry, which stays visible as superseded. `--done ENTRY` |
| `list` | `--space`, `--json` |
| `inspect ID_OR_FILE` | Everything, for people. `--json` |
| `render ID_OR_FILE` | Text for an AI tool. `--budget`, `--question`, `--out`, `--model gpt-5` for exact counts |
| `export ID_OR_FILE --out FILE` | `--format json`, or `markdown` for reading only. **An existing file is never replaced** |
| `import FILE` | Checks the file, then stores it. If another version is stored, nothing changes, unless you choose `--copy` (new ID) or `--replace` |
| `verify ID_OR_FILE` | Form, links and digest. With `--pdf FILE` also whether each quote is on its page |
| `form` | The request for an AI |
| `delete ID` | Deletes the pack and overwrites its text in the file |

Exit codes: 0 success, 1 error or failed check, 2 wrong options, 3 nothing found in the PDF, 4 budget too small. With 3 and 4 nothing is saved.
`--space` puts packs into groups, such as `work`. It is local and not part of the pack.

## 3. What is in the text for an AI

- Goal, active requirements and active decisions are **always complete**. If they do not fit, there is no text, only the budget that is needed.
- The rest is ordered by your question, if you give one, and included whole or left out. The text and the command name what is missing.
- Superseded entries are left out. Code is not changed.
- `(AI)` marks what a model wrote and nobody checked. Quotes name source and page.
- The content is between marks that contain a part of its own digest, so a text in the pack cannot end the block early. An introduction says that it is
  data. This reduces prompt injection. It does not prevent it.
- The budget covers the complete text. Counts are estimates with a margin of 15 %, or exact with `--model` (ADR-011).

Nothing is summarised by TokenLess. A pack gets shorter by selection only.

## 4. Format, version 1.0

UTF-8 JSON, usually `NAME.tokenless.json`. JSON Schema: `packages/context/src/tokenless_context/schema/context-pack-1.json`. Example:
`tests/fixtures/context/pack-1.0.tokenless.json`. Any program may read and write it, for example a browser extension.

```json
{
  "format": "tokenless.context-pack",
  "version": "1.0",
  "manifest": {
    "id": "0b8f3c1e-5d0a-4f0e-9a55-0c5a4a1f2b3c", "revision": 2, "title": "Lease",
    "created_at": "2026-12-24T10:00:00Z", "updated_at": "2026-12-24T11:30:00Z",
    "generator": "tokenless-context 0.1.0"
  },
  "entries": [
    {
      "id": "e1", "kind": "decision", "status": "active",
      "text": "Give notice in writing", "reason": "The contract asks for it",
      "origin": {"by": "model", "via": "handoff_form", "platform": "chatgpt"},
      "evidence": ["v1"]
    }
  ],
  "evidence": [
    {
      "id": "v1", "source": "s1", "section": ["2 Terms"],
      "quotes": [{"page": 4, "block": "p4-n2", "text": "The notice period is 30 days."}]
    }
  ],
  "sources": [{"id": "s1", "type": "document", "title": "lease.pdf", "sha256": "…", "pages": 9}],
  "digest": {"algorithm": "sha256", "value": "…"}
}
```

| Part | Rules |
|---|---|
| `entries` | Statements. `kind`: `goal`, `requirement`, `decision`, `open_question`, `next_step`, `code`, `fact`, `note`. `status`: `active`, `done`, `superseded`. Code can have `language`, `path` (relative) and `commit` |
| `origin` | `by` is `user` or `model`. A model's text is never presented as a quote |
| `evidence` | Text quoted word for word. `page` is the page of the PDF, counted from 1; `block` is TokenLess's own address, or the website's ID of a message. A message of an AI is quoted with "AI" as its speaker in `section` |
| `sources` | File name without folder, and SHA-256 of the file. The PDF itself is not included |
| `copied_from` | In the manifest of a copy: the ID of the original |

**Digest.** Take the object without `digest`, write it as JSON by RFC 8785 (names sorted by UTF-16 units, no spaces, UTF-8), and take the SHA-256. Numbers are
integers up to 2^53 - 1, so sorting names and `JSON.stringify` are enough in JavaScript; a test does this. The digest shows damage. **It does not show who wrote a
pack:** whoever changes a pack can compute a new one. Only `verify --pdf` compares quotes with a source.

**Versions.** A reader accepts every 1.x and keeps fields and kinds that it does not know. It refuses 2.x and names the reason. A file of version 1.0 is
kept as a test, so that old packs stay readable.

**Limits.** 20 MiB, 5,000 items in a list, 1,000,000 characters in a text, 300 in a name, 32 levels.

**Refused:** duplicate names in an object, fractions, broken characters, IDs that are missing or used twice, pages beyond the end, paths that are absolute or lead
upwards. Error messages never repeat content of the file.

## 5. Coding agents (MCP)

Off by default. The user names the spaces that a client may use:

```bash
tokenless-mcp --allow ~/papers --packs default
```

| Tool | |
|---|---|
| `list_contexts` | Packs of these spaces |
| `load_context` | `pack_id`, `token_budget` (4,000), `question`. The budget covers the whole reply |
| `save_context` | New pack (`title`), or a new revision (`pack_id` and the `revision` that was loaded). `evidence` names a document and a question; the engine quotes the passages |

An agent cannot delete or replace a pack, and packs of other spaces look like missing ones. If two agents change the same revision, the second gets
`PACK_CHANGED`. Packs created in the terminal are in the space `default`, unless `--space` is given.

## 6. Python

```python
from tokenless_context import Origin, PackBuilder, dumps, loads, render_pack
from tokenless_core import EstimatedCounter, TokenBudget

builder = PackBuilder("Lease")
builder.add_entry("goal", "End it by March", Origin("user", "my_program"))
pack = builder.build()
assert loads(dumps(pack).encode()) == pack
print(render_pack(pack, EstimatedCounter(), TokenBudget(2000)).text)
```

Text from entries that a person selected, and search across packs:

```python
from tokenless_context import PackIndex, cautions, render_selected

entry = pack.entries[0].id
result = render_selected(pack, EstimatedCounter(), TokenBudget(2000), entries=[entry])
warnings = cautions(pack, result.left_out, result.text)  # about exactly this text
hits = PackIndex([pack]).search("when does it end", limit=10)  # best first; hit.pack is a number
```

`render_selected` keeps order, sources, marks and budget of `render_pack`. Goal, requirements and decisions are always included. In `left_out`, the reason is
`user` for what was not selected, `budget` for what did not fit, and `superseded`. An unknown or superseded ID is an error.

Public are the names in `tokenless_context.__all__`. The rules for changes are those of `PYTHON_API.md`.

## 7. Privacy

- Packs are stored in `context.sqlite3` in the data folder (`~/.tokenless`). Only its owner can read it; on Windows it has the permissions of its folder. **It is
  not encrypted, and neither are exported files.**
- Unlike the index, this file cannot be rebuilt, so TokenLess never drops it. A file of a newer version is refused and not changed.
- Before you hand a pack over, TokenLess warns about texts that look like keys or passwords, and about hidden characters. It knows common patterns only and can miss
  some. Nothing is removed.
- What you paste into an AI tool goes to its provider.
- A pack from someone else is untrusted. It is checked, but what it says may be false or meant to mislead. Read it before you use it.

## 8. Limits

- Only PDFs and messages of imported conversations (`CONVERSATIONS.md`) can be quoted, and only quotes from PDFs can be checked. The browser extension inserts into ChatGPT, Claude, Gemini and Perplexity only (M3).
- `verify --pdf` ignores spaces and line breaks, and needs the same file, byte for byte. A newer PDF parser can read a page differently.
- The order by question uses keywords and was measured on English documents only.
- An entry with evidence from a very long table can be large; `--evidence-budget` limits it.
