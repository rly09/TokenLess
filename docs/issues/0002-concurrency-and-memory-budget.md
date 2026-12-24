# 0002: Limit simultaneous workers and their total memory

- Status: open. Requested by the project owner on 2026-12-23; nothing has been implemented.
- Type: known limitation, accepted in ADR-013
- The MCP server bounds its own parsers with a pool (ADR-022), so it does not need this. Other callers with threads still do.
- Blocks: any service or integration that accepts several documents at once, at the latest the local service of Phase 3

## Problem

Each worker is limited, but their number is not. A caller that starts 20 documents from 20 threads gets 20 workers, which together may use 20 GiB with the default limit of 1 GiB each. The computer can then run out of memory although no single limit is exceeded.

Until this is done, the caller must bound its own threads: simultaneous jobs × `max_memory_bytes` should stay well below the free memory. The application needs memory of its own to decode each answer.

## Wanted

1. **A configurable maximum of simultaneous workers**, with a safe default derived from the CPUs and the memory.
2. **A total memory budget.** A worker starts only if its `max_memory_bytes` still fits. A job larger than the whole budget is refused at once instead of waiting forever.
3. **A bounded wait.** Decide whether waiting counts towards `max_seconds`. A job that cannot start in time gets a structured, retryable error with its own code.

## Design constraints

- `Parser` and `ingest(path)` stay compatible.
- No hidden global state (`AGENTS.md`, section 7). An explicit object that is shared by the callers is preferred over a module-level counter.
- The budget is returned after success, failure, timeout and interruption.
- The budget counts reservations, not measured use, so that it is deterministic and the same on every platform.
- Say clearly that it covers one application process. Several applications do not know of each other.
- Consider the memory for decoding answers, which is in the application and not in the worker.

## Done when

1. Tests with a barrier, not with sleeping, show that the maximum and the budget are never exceeded.
2. Tests show that a slot is returned after a crash, a timeout, a memory error and Ctrl+C.
3. Tests show that waiting jobs start in order and that a refused job gets its error.
4. All of this passes in CI on Linux, Windows and macOS.
5. Throughput is measured again with `research/isolation/run_benchmark.py`.
6. `SECURITY_PRIVACY.md` section 12, ADR-013 and `CORE_ENGINE.md` section 7 are updated.
