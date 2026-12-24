# MCP Server: Gap Analysis and Phased Plan

Written on 2026-12-24, before the implementation. The server itself is described in `MCP_SERVER.md`.

## 1. Audit

| Area | State before this work |
|---|---|
| Parsing, layout, normalization | Done. Worker process with limits (ADR-013). 54 real PDFs checked on macOS |
| Index, BM25, semantic and hybrid search, token budget | Working prototype (`ContextEngine`), ADR-015 to ADR-017 proposed |
| Command line | `index`, `ask`, `delete` |
| Answer quality | Not measured. It needs paid model calls, which are now excluded |
| Service, MCP server, extension | Nothing |
| Tests | 507 passing, lint and types clean |

The roadmap placed the evaluation of answers before Phase 3. The owner changed this on 2026-12-24: product first, and no
paid API. The retrieval results stand, but no document may claim that answers are equally good.

## 2. Missing pieces

| # | Gap | Why it matters for a server | Solution |
|---|---|---|---|
| 1 | No adapter package | The core must not depend on a host or a protocol | `packages/mcp`, which uses only the public core interfaces |
| 2 | No access policy for files | A model chooses the paths | Deny by default; the user names the folders |
| 3 | Documents are addressed by path only | A path in every call would need a check and a read each time | A document ID from the content hash, valid for one session |
| 4 | The number of parser processes is not limited (`issues/0002`) | A model can send many calls at once | A pool with a fixed size and a bounded queue in the server |
| 5 | Long work ends with the call | Clients give up after about a minute; embeddings of a long document take longer | Work belongs to the server. A repeated call joins it |
| 6 | The budget covers the prompt, not the reply of a tool | Sources and status cost tokens as well | Count the finished reply |
| 7 | No search without context assembly | An agent wants to know where something is before it reads it | `search_document`, with short extracts |
| 8 | Errors are Python exceptions | A model needs a code and a next step | One translation to MCP tool errors |

None of these needs a change in the core.

## 3. Phases

**Phase A: usable server (this change).** stdio transport; `ingest_document`, `search_document`, `retrieve_context`,
`list_documents`, `delete_document`; gaps 1 to 8; tests with a real client process; setup instructions.

**Phase B: proven in real hosts.** Try it in Claude Code, Claude Desktop, Codex, Cursor and VS Code, one at a time, and record
versions and limits in the compatibility table. Skill for agents. Run CI on Linux and Windows.

Status on 2026-12-24: Claude Code and Codex connect and call the tools, tested without a model; the skill is written; CI
passes on Linux, Windows and macOS. A real model answered through Codex (`MCP_PHASE_B_REPORT.md`). Open: Claude Code with a real model,
Antigravity, Claude Desktop, Cursor and VS Code.

**Phase C: better reading.** `read_pages` and a page range for retrieval; search across several documents; cancel a running
parser process.

**Phase D: distribution.** License for TokenLess, notices for the new dependencies, one installation command, model and
vocabulary download as a command. Needs decisions by the owner.

**Later, as before:** sandbox for the parser process, OCR, local HTTP service, browser extension. The HTTP service needs
authentication, which stdio does not.

## 4. Decisions in Phase A

See ADR-022. In short: the official MCP SDK, stdio only, no change to the core.
