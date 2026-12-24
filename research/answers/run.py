"""Build the requests of a stage, send them through a provider, and keep every raw reply."""

from __future__ import annotations

import json
import random
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from answers.data import (
    EXPERIMENT,
    QUESTIONS,
    WORK,
    Reference,
    digest,
    load_references,
    pages_path,
    prompts_path,
    read_lines,
)
from answers.gate import SpendLimit, SpendLimitReached
from answers.prompt import (
    ANSWER_SCHEMA,
    ANSWER_SYSTEM,
    JUDGE_SCHEMA,
    JUDGE_SYSTEM,
    judge_message,
    judge_pages,
)
from answers.providers import BatchProvider, Provider, Reply, Request
from retrieval.metrics import load_questions

Item = tuple[Request, dict[str, Any]]  # what is sent, and what we record about it


def settings() -> dict[str, Any]:
    result: dict[str, Any] = json.loads(EXPERIMENT.read_text(encoding="utf-8"))
    return result


def _request(
    model: dict[str, Any], system: str, user: str, schema: dict[str, Any], salt: str
) -> Request:
    identity = json.dumps([model, system, user, schema, salt], sort_keys=True)
    return Request(
        key=digest(identity.encode())[:40],
        model=model["model"],
        system=system,
        user=user,
        schema=schema,
        effort=model["effort"],
        max_output_tokens=model["max_output_tokens"],
    )


def answer_items(split: str, arms: Sequence[str] | None = None) -> list[Item]:
    """In a fixed random order, so that a change of the service over time affects every arm."""
    config = settings()
    items: list[Item] = []
    for record in read_lines(prompts_path(split)):
        if arms and record["arm"] not in arms:
            continue
        for run in range(1, config["runs"][record["arm"]] + 1):
            salt = f"{record['question']}/{record['arm']}/{run}"
            request = _request(
                config["answer_model"], ANSWER_SYSTEM, record["user"], ANSWER_SCHEMA, salt
            )
            about = {name: record[name] for name in ("question", "document", "arm", "tokens")}
            items.append((request, {**about, "run": run, "shown_pages": record["shown_pages"]}))
    random.Random(config["order_seed"]).shuffle(items)  # noqa: S311 - reproducible order
    return items


def judge_items(split: str, answers: Sequence[dict[str, Any]]) -> list[Item]:
    """One request for each usable answer, in an order that says nothing about the arm."""
    config = settings()
    references = load_references()
    questions = {q.id: q for q in load_questions(QUESTIONS)}
    texts = json.loads(pages_path(split).read_text(encoding="utf-8"))
    items: list[Item] = []
    for answer in answers:
        if answer["reply"]["status"] != "ok":
            continue
        reference: Reference = references[answer["question"]]
        content = answer["reply"]["content"]
        document = texts[answer["document"]]
        pages = {
            number: document[number - 1]
            for number in judge_pages(reference, content["pages"], len(document))
        }
        message = judge_message(questions[reference.id].text, reference, content, pages)
        request = _request(
            config["judge_model"], JUDGE_SYSTEM, message, JUDGE_SCHEMA, answer["reply"]["key"]
        )
        items.append((request, {"answer_key": answer["reply"]["key"]}))
    return sorted(items, key=lambda item: item[0].key)


class Log:
    """One JSON line for each reply. A finished request is not sent again after a restart."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.entries = list(read_lines(path)) if path.is_file() else []

    def add(self, about: dict[str, Any], reply: Reply) -> None:
        entry = {**about, "time": time.time(), "reply": reply.to_dict()}
        self.entries.append(entry)
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def latest(self) -> list[dict[str, Any]]:
        """The last reply for each request: a retry replaces an error."""
        return list({entry["reply"]["key"]: entry for entry in self.entries}.values())

    def done(self) -> set[str]:
        """Errors are sent again. A refusal or a cut answer is a result, so it is not."""
        return {
            entry["reply"]["key"]
            for entry in self.latest()
            if not entry["reply"]["status"].startswith("error")
        }


def send(
    items: Sequence[Item], provider: Provider, log: Log, limit: SpendLimit | None, workers: int = 1
) -> bool:
    """Returns False if the spending limit stopped the run."""
    done = log.done()
    waiting = [item for item in items if item[0].key not in done]

    def one(item: Item) -> tuple[Item, Reply]:
        request = item[0]
        reserved = limit.reserve(request) if limit else 0.0
        reply = provider.complete(request)
        if limit:
            limit.settle(reserved, reply)
        return item, reply

    with ThreadPoolExecutor(workers) as pool:
        # Small groups: after the limit is reached, nothing more is started.
        for start in range(0, len(waiting), workers):
            jobs = [pool.submit(one, item) for item in waiting[start : start + workers]]
            stopped = False
            for job in jobs:
                try:
                    (_, about), reply = job.result()
                except SpendLimitReached as reason:
                    print(reason)
                    stopped = True
                else:
                    log.add(about, reply)
            if stopped:
                return False
    return True


def send_batch(
    items: Sequence[Item],
    provider: BatchProvider,
    log: Log,
    limit: SpendLimit,
    wait: Callable[[float], None] = time.sleep,
) -> bool:
    """Sends as many requests at once as the limit can cover in the worst case, then the next.

    The batch identifier is saved at once, so that a restart does not pay twice. Returns False if
    the spending limit stopped the run."""
    about = {request.key: details for request, details in items}
    requests = {request.key: request for request, _ in items}
    marker = log.path.with_suffix(".batch")
    provider.expect(requests.values())
    tried: set[str] = set()  # a request that failed is not sent again in the same run
    while True:
        done = log.done()
        reserved: dict[str, float] = {}
        if marker.is_file():
            saved = json.loads(marker.read_text(encoding="utf-8"))
            batch_id = saved["id"]
            for key in saved["keys"]:
                reserved[key] = limit.reserve(requests[key], batch=True)
        else:
            waiting = [key for key in requests if key not in done | tried]
            if not waiting:
                return True
            for key in waiting:
                try:
                    reserved[key] = limit.reserve(requests[key], batch=True)
                except SpendLimitReached as reason:
                    if not reserved:
                        print(reason)
                        return False
                    break
            batch_id = provider.submit([requests[key] for key in reserved])
            marker.write_text(json.dumps({"id": batch_id, "keys": list(reserved)}))
        while (replies := provider.collect(batch_id)) is None:
            wait(60)
        for reply in replies:
            limit.settle(reserved[reply.key], reply)
            log.add(about[reply.key], reply)
        tried.update(reserved)
        marker.unlink()


def run_folder(name: str) -> Path:
    return WORK / "runs" / name
