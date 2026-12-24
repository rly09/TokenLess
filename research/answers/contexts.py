"""Prepare every prompt of the evaluation. This is the only module that uses the engine.

Nothing is sent. The prompts hold document text, so they stay in `.cache`; the repository gets
their hashes and token counts.
"""

from __future__ import annotations

import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from typing import Any

import pymupdf

from answers.data import CACHE, EXPERIMENT, QUESTIONS, digest, pages_path, prompts_path, write_lines
from answers.prompt import ANSWER_SYSTEM
from retrieval.metrics import Question, load_questions
from tokenless_core import ContextEngine, IndexStore, TokenBudget
from tokenless_core.config import EngineConfig
from tokenless_core.indexing import DocumentIndex
from tokenless_core.retrieval.embeddings import load_embedding_model
from tokenless_core.selection.render import render_context, render_prompt
from tokenless_core.tokenizers import TiktokenCounter


def marked_text(index: DocumentIndex) -> str:
    """The extracted text with the same page marks as a TokenLess context, so it can be cited."""
    return "\n\n".join(f"[p. {page.number}]\n{page.raw_text}" for page in index.pages)


def truncated(
    text: str, question: str, content_hash: str, counter: TiktokenCounter, limit: int
) -> str:
    """The longest start of `text` that fits in the complete prompt."""
    low, high = 0, min(len(text), 12 * limit)
    while low < high:
        middle = (low + high + 1) // 2
        size = counter.count(render_prompt(text[:middle], question, content_hash))
        low, high = (middle, high) if size <= limit else (low, middle - 1)
    return text[:low]


def shown_pages(context: str, pages: int) -> list[int]:
    return [number for number in range(1, pages + 1) if f"[p. {number}]" in context]


def prepare_document(
    name: str, questions: list[Question], settings: dict[str, Any]
) -> tuple[str, list[dict[str, Any]], list[str]]:
    path = next((CACHE / "corpus").rglob(f"{name}.pdf"))
    engine = ContextEngine(
        IndexStore(CACHE / "benchmark" / f"{name}.sqlite3"),
        EngineConfig(),
        embedder=lambda: load_embedding_model(settings["embedding_model"], CACHE / "models"),
    )
    counter = TiktokenCounter(settings["counting_tokenizer"], CACHE / "tokenizers")
    index = engine.index(path)
    budget = TokenBudget(settings["budget_tokens"])
    limit = budget.available(counter.count_type)
    full = marked_text(index)
    markdown = render_context(index.chunks).text
    records = []
    for question in questions:
        prompt = partial(render_prompt, question=question.text, content_hash=index.content_hash)
        prompts = {
            "full_text": prompt(full),
            "full_markdown": prompt(markdown),
            "truncation": prompt(
                truncated(full, question.text, index.content_hash, counter, limit)
            ),
        }
        for method in ("bm25", "semantic", "hybrid"):
            result = engine.build_context(index, question.text, counter, budget, method)
            # Without a context the user still gets an answer: the model is asked without text.
            prompts[method] = result.prompt or prompt("")
        for arm, text in prompts.items():
            records.append(
                {
                    "question": question.id,
                    "document": name,
                    "arm": arm,
                    "user": text,
                    "shown_pages": shown_pages(text, len(index.pages)),
                    "tokens": counter.count(text),
                }
            )
    with pymupdf.open(path) as pdf:  # the judge reads the text of an independent parser
        texts = [page.get_text() for page in pdf]
    return name, records, texts


def prepare(split: str, workers: int = 4) -> dict[str, Any]:
    settings = json.loads(EXPERIMENT.read_text(encoding="utf-8"))
    documents: defaultdict[str, list[Question]] = defaultdict(list)
    for question in load_questions(QUESTIONS):
        if question.split == split:
            documents[question.document].append(question)
    with ProcessPoolExecutor(workers) as pool:
        jobs = [pool.submit(prepare_document, n, qs, settings) for n, qs in documents.items()]
        results = [job.result() for job in jobs]
    records = [record for _, found, _ in results for record in found]
    write_lines(prompts_path(split), records)
    pages = {name: texts for name, _, texts in results}
    pages_path(split).write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    counter = TiktokenCounter(settings["counting_tokenizer"], CACHE / "tokenizers")
    totals: defaultdict[str, int] = defaultdict(int)
    for record in records:
        totals[record["arm"]] += record["tokens"]
    return {
        "split": split,
        "tokenizer": counter.tokenizer_id,
        "system_tokens": counter.count(ANSWER_SYSTEM),
        "documents": len(documents),
        "questions": sum(len(qs) for qs in documents.values()),
        "prompt_tokens": dict(totals),
        "prompts": [
            {
                "question": r["question"],
                "arm": r["arm"],
                "tokens": r["tokens"],
                "sha256": digest(r["user"].encode()),
            }
            for r in records
        ],
    }
