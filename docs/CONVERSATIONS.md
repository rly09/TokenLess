# Imported Conversations

Search your old ChatGPT and Claude conversations on this computer, and take messages from them into a context pack for another AI tool.

You export the conversations yourself on the website and give TokenLess the file. TokenLess never opens a website, reads no page, runs nothing in the background and
uses no network, API key or AI model.

Status, 2026-12-26: first version, implemented and reviewed (milestone M4 of `PRODUCT_ROADMAP.md`), terminal and Python only. 139 tests pass, on macOS only. Decision: ADR-035. Results: `IMPLEMENTATION_ASSESSMENT.md`, section 15.

| Compatibility | Real exports | Made-up files |
|---|---|---|
| ChatGPT | **Not yet validated** | Tested |
| Claude | **Not yet validated** | Tested |

The formats have no public description. The made-up files follow what third-party tools describe, so they show that the importer does what was intended, **not that it reads a real export
correctly**. After an import, compare the counts, and look at some conversations with `chats show`.

## 1. From an export to a new AI session

1. Ask for the export: [ChatGPT](https://help.openai.com/en/articles/7260999-how-do-i-export-my-chatgpt-history-and-data) or
   [Claude](https://support.claude.com/en/articles/9450526-export-your-claude-data). Download the ZIP. Do not unpack it.
   If `tokenless` is only installed in the project's own environment, write `.venv/bin/tokenless` in the commands below.
2. Import it. Several files are possible.

   ```bash
   tokenless chats import export.zip
   ```

3. Search. Each result has a reference, such as `3fa1b2c4:12`: conversation and message.

   ```bash
   tokenless chats search "why did we choose SQLite"
   ```

4. Look at the messages that you want, as another AI tool will get them. Nothing is saved yet.

   ```bash
   tokenless chats pack 3fa1b2c4:11-12,15
   ```

5. Repeat the command with `--save`. The result is a usual context pack (`CONTEXT_PACKS.md`): render, export or insert it with the browser extension, or load it through MCP.

## 2. Commands

`ID` is the start of a conversation ID, at least 4 characters.

| Command | |
|---|---|
| `import FILE...` | A ZIP, or a `conversations.json` from it |
| `list` | Newest first. `--platform chatgpt` or `claude`, `--json` |
| `show ID` | The conversation. `--branches` also shows earlier versions of messages and answers. `--json` |
| `search QUESTION` | `--platform`, `--in ID`, `--role user` or `assistant`, `--since` and `--until YYYY-MM-DD` (UTC), `--limit`, `--json` |
| `pack ID:MESSAGES...` | Preview. `--save` stores it, `--title`, `--space`, `--add-to PACK` adds to a stored pack as a new revision |
| `delete ID...` | Or `--all` |

Exit codes: 0 success, 1 error, 2 wrong options, 3 nothing found.

## 3. What is imported

| Export | Read | Recognised by |
|---|---|---|
| ChatGPT | `conversations.json`, or numbered files such as `conversations-000.json` | `mapping` in each conversation |
| Claude | `conversations.json` | `chat_messages` in each conversation |

Other files of the archive are not read. **Other formats are refused, not guessed**: Gemini and Perplexity follow only if their real exports turn out to be usable (roadmap, M4).

| Kept | |
|---|---|
| Conversation | Title, times, platform, the website's ID, name of the export file without its folder |
| Message | Role, time, model if it is named, the website's ID, text, code, and the text of attached files if the export has it |
| Order | The branch that the website showed last is numbered from 1. Edited messages and other answers follow as **other branches** and are never mixed in |

If a ChatGPT export does not name the last message, the newest one is taken. A Claude export names none, so the last message of the file is taken; without links between
messages, they follow each other as in the file.

**Gaps stay visible.** Pictures, audio, reasoning, and use and output of tools are not kept, but marked in their place, such as `[not imported: image]`. The import counts empty,
hidden, system and damaged messages that were left out. A conversation that cannot be read is named with its position and the reason; the others are imported.

Text is not changed, except for zero characters and halves of character pairs, which become `U+FFFD`.

**Duplicates.** A conversation is known by the ID of the website, or by its content if there is none. Importing the same file again changes nothing. A newer version replaces the
stored one, with all its messages; an older one is not used. A conversation that you deleted comes back if you import it again.

## 4. Search

The engine ranks with BM25, as for PDFs and packs, over messages on all branches and names of attached files. Then follow messages that contain every
word letter by letter, which finds the start of a word and other languages. Text in quotation marks comes first if it is there word for word. Titles are searched
separately; with a filter, only conversations that have a fitting message are shown. Messages without a date are not found with `--since` or `--until`. The excerpt is the passage of the message that fits the question best.

Terms are stored with the messages, so that a search does not read every message. If an update of the engine makes other terms, they are made again at the next search.

## 5. In a context pack

Each message becomes **quoted evidence** with speaker, number and date, such as `Storage choice (AI, message 12, 2026-01-31)`. The text of an attached file is a quote of its own, with the name of the file, because it is not what the person said. A message is never turned into a decision or a fact, because
nobody checked it. Add your own statement with `tokenless pack add ID --decision "..."`.

The source has the type `conversation`, the title, the platform and the SHA-256 of the stored conversation; `block` is the ID that the website gave to the message. The hash is made
from TokenLess's own form of the conversation, not from the export file. `pack verify --pdf` cannot check quotes from conversations.

Evidence can be left out when a budget is small, and the text then says so. A pack is a copy: it stays when the conversation is deleted.

## 6. Privacy and safety

- Conversations are in `conversations.sqlite3` in the data folder (`~/.tokenless`), apart from packs and documents. Only its owner can read it; on Windows it has the
  permissions of its folder. **It is not encrypted.**
- The MCP server and the browser extension do not read this file. They see only what you saved in a pack.
- `import` tells only counts, positions and reasons, never text, titles or names of attached files. `list`, `show`, `search` and `pack` show content, so mind where their output goes.
- `delete` overwrites the text in the file. Your export file, saved packs, backups and snapshots are not affected.
- An export is untrusted. Nothing is unpacked to the disk. Limits: 2 GiB of conversations for each file, 64 Mi characters and 4 million JSON marks for each conversation, 100 levels, 1,000
  conversation files and 16 MiB for the archive's list of files. A damaged file imports nothing.
- `pack` warns about texts that look like keys or passwords, and about hidden characters. It can miss some. What you hand to an AI tool goes to its provider.

## 7. Python

```python
from pathlib import Path
from tokenless_context import PackBuilder
from tokenless_context.conversations import ConversationStore, add_messages, search

store = ConversationStore(Path("conversations.sqlite3"))
store.import_file(Path("export.zip"))
hit = search(store, "why SQLite").messages[0]
builder = PackBuilder("Storage")
add_messages(builder, hit.conversation, [hit.message])
pack = builder.build()
```

This module is not in `tokenless_context.__all__` and can still change.

## 8. Limits

- **Not yet validated with real exports**, neither ChatGPT nor Claude. Names of fields can differ, above all for attachments and tools of Claude.
- Tried on macOS only. CI has not run for it on Linux and Windows.
- No window: neither the browser extension nor the desktop application shows conversations, and there is no MCP tool.
- Word forms are known for English only. Search by meaning is not used.
- Whole messages are taken into a pack, not parts of them. A single text of more than 1,000,000 characters does not fit into a pack.
- Citation marks that a website puts into the text stay as they are.
