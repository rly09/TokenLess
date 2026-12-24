"""The answer quality evaluation. Only `run --live` can send anything, after an approval.

    cd research && ../.venv/bin/python -m answers <command>

prepare     build every prompt locally and record its hash
review      write the sheets for the human review of the reference answers
freeze      fix all inputs; `--reviewed-by` needs a complete review sheet
verify      check that nothing changed since the freeze
estimate    what would be sent, to whom, and the expected cost
rehearse    the whole pipeline with local functions in place of the models
plan        the approval entry that a stage needs
run         send one stage (needs --live, approval.json and a key in the environment)
report      tables from the logs of a run
grading     a blind sheet for a human, or with --score the agreement with the judge
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from answers import data, gate, report
from answers.data import HERE, QUESTIONS, SPLITS
from answers.providers import AnthropicProvider, LocalProvider
from answers.run import Item, Log, answer_items, judge_items, run_folder, send, send_batch, settings
from retrieval.metrics import load_questions

RESULTS = HERE / "results"


def _write(path: Path, content: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def prepare() -> None:
    from answers.contexts import prepare as build

    for split in SPLITS:
        manifest = build(split)
        _write(RESULTS / f"prompts-{split}.json", manifest)
        print(split, json.dumps(manifest["prompt_tokens"]))


def freeze(reviewed_by: str | None) -> None:
    if reviewed_by:
        from answers.review import review_status, write_status

        print(json.dumps(review_status(), indent=1, ensure_ascii=False))
        write_status()
    print(json.dumps(data.freeze(reviewed_by=reviewed_by), indent=1))


def estimate() -> None:
    from answers.estimate import estimate as calculate
    from tokenless_core.tokenizers import TiktokenCounter

    counter = TiktokenCounter(settings()["counting_tokenizer"], data.CACHE / "tokenizers")
    result = calculate(counter)
    _write(RESULTS / "estimate.json", result)
    for split, stage in result["stages"].items():
        for part in ("answers", "judge"):
            s = stage[part]
            print(
                f"{split} {part}: {s['requests']} requests to {s['provider']} {s['model']}, "
                f"{s['input_tokens_local_count']:,} input tokens (local count)"
            )
        print("  USD", json.dumps(stage["usd"]))
    print("total USD", json.dumps(result["total_usd"]))


def _name(split: str, *, simulated: bool) -> str:
    return f"rehearsal-{split}" if simulated else split


def _items(split: str, part: str) -> list[Item]:
    if part == "answers":
        return answer_items(split)
    answers = Log(run_folder(split) / "answers.jsonl").latest()
    if not answers:
        raise SystemExit("There are no answers to judge yet.")
    return judge_items(split, answers)


def rehearse(split: str) -> None:
    from answers.rehearsal import answerer, judge

    folder = run_folder(_name(split, simulated=True))
    if folder.is_dir():
        shutil.rmtree(folder)  # only output of an earlier rehearsal
    answers, judgements = Log(folder / "answers.jsonl"), Log(folder / "judgements.jsonl")
    send(answer_items(split), LocalProvider(answerer()), answers, None)
    send(judge_items(split, answers.latest()), LocalProvider(judge), judgements, None)
    make_report(split, simulated=True)


def plan(split: str, part: str) -> None:
    config = settings()
    model = config["answer_model" if part == "answers" else "judge_model"]
    requests = [request for request, _ in _items(split, part)]
    print(
        "Nothing was sent. To approve this stage, add an entry to research/answers/approval.json:"
    )
    entry = {
        "approved_by": "<your name>",
        "date": "<date>",
        "stage": f"{split}-{part}",
        "provider": model["provider"],
        "model": model["model"],
        "requests": len(requests),
        "requests_sha256": gate.requests_digest(requests),
        "max_usd": 0,
    }
    print(json.dumps([entry], indent=2))


def run(split: str, part: str, *, live: bool, workers: int) -> None:
    if not live:
        raise gate.NotApproved("No external call was made. A live run needs --live.")
    frozen = data.verify_freeze()
    if split == "test" and not frozen["reviewed_by"]:
        raise gate.NotApproved("The test run needs reference answers that a human has reviewed.")
    model = settings()["answer_model" if part == "answers" else "judge_model"]
    items = _items(split, part)
    approval = gate.load_approval(
        f"{split}-{part}", model["provider"], [request for request, _ in items]
    )
    price = gate.load_price(model["model"])
    log = Log(run_folder(split) / ("answers.jsonl" if part == "answers" else "judgements.jsonl"))
    spent = sum(report._cost(entry["reply"], price) or 0.0 for entry in log.entries)
    limit = gate.SpendLimit(approval["max_usd"], price, spent)
    provider = gate.live_provider(model["provider"], approval)
    if part == "judge" and isinstance(provider, AnthropicProvider):
        send_batch(items, provider, log, limit)
    else:
        send(items, provider, log, limit, workers)
    print(f"about {limit.spent:.2f} USD of {approval['max_usd']} used, from reported usage")


def _rows(split: str, *, simulated: bool) -> list[report.Row]:
    folder = run_folder(_name(split, simulated=simulated))
    config = settings()
    return report.rows(
        Log(folder / "answers.jsonl").latest(),
        Log(folder / "judgements.jsonl").latest(),
        data.load_references(),
        {q.id: q.type for q in load_questions(QUESTIONS)},
        {
            "answer": gate.load_price(config["answer_model"]["model"]),
            "judge": gate.load_price(config["judge_model"]["model"]),
        },
    )


def make_report(split: str, *, simulated: bool) -> None:
    config = settings()
    rows = _rows(split, simulated=simulated)
    if not rows:
        raise SystemExit("There is no run to report.")
    text = report.summarize(rows, list(config["arms"]), config["margin"], simulated=simulated)
    # A rehearsal must not look like a result, so it never leaves the cache.
    folder = run_folder(_name(split, simulated=True)) if simulated else RESULTS
    _write(folder / f"{split}.json", {"simulated": simulated, "experiment": config, "rows": rows})
    (folder / f"{split}.md").write_text(text + "\n", encoding="utf-8")
    print(text)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="answers", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "review", "verify", "estimate"):
        commands.add_parser(name)
    commands.add_parser("freeze").add_argument("--reviewed-by")
    for name in ("rehearse", "plan", "run", "report", "grading"):
        command = commands.add_parser(name)
        command.add_argument("--split", choices=SPLITS, default="development")
        if name in ("plan", "run"):
            command.add_argument("--part", choices=("answers", "judge"), required=True)
        if name == "run":
            command.add_argument("--live", action="store_true")
            command.add_argument("--workers", type=int, default=4)
        if name == "grading":
            command.add_argument("--score", action="store_true")
    options = parser.parse_args()
    if options.command == "prepare":
        prepare()
    elif options.command == "review":
        from answers.review import SHEET, write_reference_sheets

        if SHEET.is_file() and any(line for line in _decisions(SHEET)):
            raise SystemExit(f"{SHEET.name} already has decisions. Move it away first.")
        print("sample {}, flagged {}".format(*write_reference_sheets()))
    elif options.command == "freeze":
        freeze(options.reviewed_by)
    elif options.command == "verify":
        frozen = data.verify_freeze()
        print(f"unchanged since the freeze; reviewed by: {frozen['reviewed_by'] or 'nobody yet'}")
        print("references:", json.dumps(frozen["references"]))
    elif options.command == "estimate":
        estimate()
    elif options.command == "rehearse":
        rehearse(options.split)
    elif options.command == "plan":
        plan(options.split, options.part)
    elif options.command == "run":
        run(options.split, options.part, live=options.live, workers=options.workers)
    elif options.command == "report":
        make_report(options.split, simulated=False)
    else:
        from answers.review import agreement, write_grading_sheet

        folder = run_folder(options.split) / "grading"
        if options.score:
            print(json.dumps(agreement(folder)))
        else:
            write_grading_sheet(_rows(options.split, simulated=False), folder)


def _decisions(sheet: Path) -> list[str]:
    import csv

    with sheet.open(encoding="utf-8", newline="") as file:
        return [line[2] for line in list(csv.reader(file))[1:] if line[2].strip()]


if __name__ == "__main__":
    main()
