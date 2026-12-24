"""One interface for every language model. Importing this module opens no connection.

A provider turns a `Request` into a `Reply`. The translation to and from the format of a provider is
in plain functions, so that it can be tested without its SDK. An SDK is imported only when a live
provider is created, and only `gate.py` creates one.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class Request:
    key: str
    model: str
    system: str
    user: str
    schema: Mapping[str, Any]
    effort: str
    max_output_tokens: int


@dataclass(frozen=True)
class Usage:
    """As the provider reports it. `input_tokens` includes the cached ones."""

    input_tokens: int
    cached_input_tokens: int
    cache_write_tokens: int
    output_tokens: int  # includes reasoning
    reasoning_tokens: int | None  # None: not reported


@dataclass(frozen=True)
class Reply:
    key: str
    status: str  # "ok", or why there is no usable answer: "refusal", "max_tokens", "error: ..."
    content: dict[str, Any] | None
    raw_text: str
    usage: Usage | None
    seconds: float | None  # None for a batch
    model: str | None  # the name that the provider returned
    response_id: str | None
    batch: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class Provider(Protocol):
    name: str

    def complete(self, request: Request) -> Reply: ...


class BatchProvider(Protocol):
    def expect(self, requests: Iterable[Request]) -> None: ...

    def submit(self, requests: Sequence[Request]) -> str: ...

    def collect(self, batch_id: str) -> list[Reply] | None:
        """None while the batch is not finished."""


def parsed(text: str, schema: Mapping[str, Any]) -> dict[str, Any] | None:
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(value, dict) or any(name not in value for name in schema["required"]):
        return None
    return value


# OpenAI, Responses API


def openai_body(request: Request) -> dict[str, Any]:
    return {
        "model": request.model,
        "instructions": request.system,
        "input": request.user,
        "text": {
            "format": {
                "type": "json_schema",
                "name": "result",
                "schema": dict(request.schema),
                "strict": True,
            }
        },
        "reasoning": {"effort": request.effort},
        "max_output_tokens": request.max_output_tokens,
        "store": False,  # by default the Responses API keeps the content
        # The default writes every prompt to a cache, at 1.25 times the input price. Without a
        # breakpoint this setting turns caching off. It also keeps the latencies comparable.
        "prompt_cache_options": {"mode": "explicit"},
    }


def openai_reply(request: Request, data: Mapping[str, Any], seconds: float) -> Reply:
    parts = [
        part
        for item in data.get("output") or ()
        if item.get("type") == "message"
        for part in item.get("content") or ()
    ]
    text = "".join(part.get("text", "") for part in parts if part.get("type") == "output_text")
    content = parsed(text, request.schema)
    status = "ok" if content is not None else "invalid_output"
    if any(part.get("type") == "refusal" for part in parts):
        status = "refusal"
    elif data.get("status") != "completed":
        details = data.get("incomplete_details") or {}
        status = str(details.get("reason") or data.get("status"))
    usage = data.get("usage")
    return Reply(
        key=request.key,
        status=status,
        content=content if status == "ok" else None,
        raw_text=text,
        usage=usage
        and Usage(
            input_tokens=usage["input_tokens"],
            cached_input_tokens=(usage.get("input_tokens_details") or {}).get("cached_tokens", 0),
            cache_write_tokens=(usage.get("input_tokens_details") or {}).get(
                "cache_write_tokens", 0
            ),
            output_tokens=usage["output_tokens"],
            reasoning_tokens=(usage.get("output_tokens_details") or {}).get("reasoning_tokens"),
        ),
        seconds=seconds,
        model=data.get("model"),
        response_id=data.get("id"),
    )


# Anthropic, Messages API


def anthropic_body(request: Request) -> dict[str, Any]:
    return {
        "model": request.model,
        "system": request.system,
        "messages": [{"role": "user", "content": request.user}],
        "output_config": {
            "effort": request.effort,
            "format": {"type": "json_schema", "schema": dict(request.schema)},
        },
        "max_tokens": request.max_output_tokens,
    }


def anthropic_reply(
    request: Request, data: Mapping[str, Any], seconds: float | None, *, batch: bool = False
) -> Reply:
    blocks = data.get("content") or ()
    text = "".join(block.get("text", "") for block in blocks if block.get("type") == "text")
    content = parsed(text, request.schema)
    reason = data.get("stop_reason")
    status = str(reason) if reason != "end_turn" else "ok" if content else "invalid_output"
    usage = data["usage"]
    cached = usage.get("cache_read_input_tokens") or 0
    written = usage.get("cache_creation_input_tokens") or 0
    details = usage.get("output_tokens_details") or {}
    return Reply(
        key=request.key,
        status=status,
        content=content if status == "ok" else None,
        raw_text=text,
        usage=Usage(
            input_tokens=usage["input_tokens"] + cached + written,
            cached_input_tokens=cached,
            cache_write_tokens=written,
            output_tokens=usage["output_tokens"],
            reasoning_tokens=details.get("thinking_tokens"),
        ),
        seconds=seconds,
        model=data.get("model"),
        response_id=data.get("id"),
        batch=batch,
    )


def failed(request: Request, reason: str, seconds: float | None, *, batch: bool = False) -> Reply:
    return Reply(request.key, f"error: {reason}", None, "", None, seconds, None, None, batch)


def api_key(variable: str) -> str:
    value = os.environ.get(variable)
    if not value:
        raise SystemExit(f"Set {variable} in the environment. Keys are never read from a file.")
    return value


class OpenAiProvider:
    name = "openai"

    def __init__(self, base_url: str = "https://api.openai.com/v1") -> None:
        import openai

        self._errors = openai.OpenAIError
        self._client = openai.OpenAI(
            api_key=api_key("OPENAI_API_KEY"), base_url=base_url, max_retries=2, timeout=600
        )

    def complete(self, request: Request) -> Reply:
        started = time.perf_counter()
        try:
            response = self._client.responses.create(**openai_body(request))
        except self._errors as error:
            return failed(request, type(error).__name__, time.perf_counter() - started)
        return openai_reply(request, response.model_dump(), time.perf_counter() - started)


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, base_url: str = "https://api.anthropic.com") -> None:
        import anthropic

        self._errors = anthropic.AnthropicError
        self._client = anthropic.Anthropic(
            api_key=api_key("ANTHROPIC_API_KEY"), base_url=base_url, max_retries=2, timeout=600
        )
        self._requests: dict[str, Request] = {}

    def complete(self, request: Request) -> Reply:
        started = time.perf_counter()
        try:
            message = self._client.messages.create(**anthropic_body(request))
        except self._errors as error:
            return failed(request, type(error).__name__, time.perf_counter() - started)
        return anthropic_reply(request, message.model_dump(), time.perf_counter() - started)

    def expect(self, requests: Iterable[Request]) -> None:
        """What a batch contains, needed to read its results after a restart."""
        self._requests.update({request.key: request for request in requests})

    def submit(self, requests: Sequence[Request]) -> str:
        self.expect(requests)
        batch = self._client.messages.batches.create(
            requests=[{"custom_id": r.key, "params": anthropic_body(r)} for r in requests]
        )
        return str(batch.id)

    def collect(self, batch_id: str) -> list[Reply] | None:
        if self._client.messages.batches.retrieve(batch_id).processing_status != "ended":
            return None
        replies = []
        for entry in self._client.messages.batches.results(batch_id):
            request = self._requests[entry.custom_id]
            if entry.result.type == "succeeded":
                data = entry.result.message.model_dump()
                replies.append(anthropic_reply(request, data, None, batch=True))
            else:
                replies.append(failed(request, entry.result.type, None, batch=True))
        return replies


class LocalProvider:
    """A function instead of a model, for tests and rehearsals. Its results are no measurement."""

    name = "local"

    def __init__(self, respond: Callable[[Request], dict[str, Any]]) -> None:
        self._respond = respond

    def complete(self, request: Request) -> Reply:
        content = self._respond(request)
        return Reply(
            key=request.key,
            status="ok",
            content=content,
            raw_text=json.dumps(content, ensure_ascii=False),
            usage=None,
            seconds=None,
            model="local-function",
            response_id=None,
        )
