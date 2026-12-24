# LLM Evaluation Architecture

How `research/answers` works. What it measures: `ANSWER_QUALITY_EVALUATION.md`. This is research code. The core package has no
network code and does not know about it.

## 1. Flow

```
PDF ─ contexts.py ─► prompts ─► run.py ─► answers ─► run.py ─► judgements ─► grade.py ─► stats.py, report.py
      (uses the engine)   │        ▲                    ▲
                      freeze    gate.py (approval, spending limit)
```

| Module | Task |
|---|---|
| `contexts.py` | Builds the context of every arm. The only module that uses the engine |
| `data.py` | References, and the freeze: SHA-256 of questions, references, their first version and changes, the review sheet and status, settings, instructions and all prompts |
| `versions.py` | Builds the current references from version 1 and the recorded changes. A test checks that nothing else changed |
| `prompt.py` | Instructions and JSON schemas for the answer and the judge |
| `providers.py` | One `Provider` interface: OpenAI, Anthropic (single and batch), and local functions |
| `gate.py` | The only way to a live provider |
| `run.py` | Sends requests, writes each reply at once, continues after a stop without paying twice |
| `grade.py`, `stats.py`, `report.py` | Scores, intervals, tables |
| `estimate.py`, `review.py`, `rehearsal.py` | Cost and data list, sheets for people, local rehearsal |
| `loopback_check.py` | Tests the real SDKs against a stub on `127.0.0.1`, with all other hosts blocked |

Document text, prompts and raw model output stay in `.cache/answers/`, which Git ignores. `results/` holds hashes, token
counts and scores.

## 2. Adding a provider

Write a function that turns a `Request` into the body, one that turns the reply into a `Reply`, and a small class that sends
it. The functions are pure, so tests need no SDK and no network. SDKs are imported only when a live provider is
created. They are in the isolated environment (`requirements-evaluation.lock`), not in the project environment.

## 3. The gate

A live run needs all of these. If one is missing, no client is created and nothing is sent:

1. `--live` on the command line.
2. Inputs that match the freeze. For the test split, a freeze that names the reviewer. The freeze also
   says how many references that person reviewed; the gate does not require all of them.
3. An entry in `research/answers/approval.json`, **written by the owner and never by a script**: stage, provider, model,
   number of requests, SHA-256 of all requests, and a limit in dollars. A changed prompt needs a new approval.
4. The key in the environment (`OPENAI_API_KEY` or `ANTHROPIC_API_KEY`). It is never written or logged.

Before each request, the highest possible cost is reserved: one token for each character and the full output length. The run
stops before the limit could be passed. The limit relies on the prices in `prices.json`, so also set a limit in the
provider's console.

## 4. A live run, after approval

```bash
cd research
../.venv/bin/python -m answers plan --split development --part answers    # prints the approval entry, sends nothing
../.cache/venvs/evaluation/bin/python -m answers run --split development --part answers --live
../.venv/bin/python -m answers plan --split development --part judge      # needs the answers
../.cache/venvs/evaluation/bin/python -m answers run --split development --part judge --live
../.venv/bin/python -m answers report --split development
../.venv/bin/python -m answers grading --split development                # blind sheet for a person
```

Then the same with `--split test`. Pilot and test need separate approvals, and so do answers and judge.

## 5. What would be sent

Nothing has been sent. With approval, each provider would receive:

| | OpenAI, `gpt-6.2-sol` (answers) | Anthropic, `claude-opus-5-6` (judge) |
|---|---|---|
| Requests | 473 development, 1,100 test | 473 development, 1,100 test |
| Documents | **The complete extracted text of all 25 documents**, many times | Up to 6 pages for each answer: the reference pages and the cited pages |
| Questions | All 143 | All 143 |
| Reference answers | No | Yes, with the required facts |
| Model answers | No | Yes, those of the first model |
| Input tokens, local count | 3.1 million and 16.2 million | 0.8 million and 1.6 million |
| Not sent | PDF files, names of the arms, file paths, anything about the owner except the API account | The same |

The documents with licences are listed in `research/answers/results/estimate.json`, the hash of every prompt in
`prompts-development.json` and `prompts-test.json`.

**Retention**, from the providers' public pages on 2026-12-23. Neither trains on API data by default. OpenAI keeps abuse logs up to 30 days, and
the adapter sets `store: false`. Anthropic keeps batches for 29 days, and Opus 5.6 needs 30-day retention. Check the
settings of the account.

## 6. Cost

Estimates, not bills. Prices were checked on 2026-12-23. The local token count stands in for the providers' tokenizers, and the output
length is assumed. The pilot replaces both assumptions.

| US dollars | Low | Expected | High |
|---|---|---|---|
| Pilot (development) | 12 | 18 | 33 |
| Test | 45 | 58 | 97 |
| **Both** | **58** | **76** | **130** |

- **Assumed output per request**, reasoning included: 500, 1,200 or 3,000 tokens for an answer, and 400, 800 or 2,000 for the judge.
- **Cheaper:** one run of each arm and no A2 costs about $31 in the expected case, but does not show how much answers vary.
- **Cache writes:** GPT-6.2 writes every prompt to a cache by default, at 1.25 times the input price. The adapter turns caching off.
- The judge runs as a batch at half price. No long-context rate applies: the longest prompt has about 144,000 tokens.

## 7. Known limitations

- The SDK check proves that the installed SDKs accept our requests and that we read their replies. Only a real call can
  show that a provider accepts the model name and the settings.
- `gpt-6.2-sol` has no dated snapshot, so the provider can change it. The report keeps the model name of each reply.
- Latency depends on the time of day, and four requests run at once.
