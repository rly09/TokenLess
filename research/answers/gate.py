"""The only way to a live provider: an approval by the user, for one exact set of requests.

`approval.json` is written by the user, never by a script. Without it, or if anything differs from
what was approved, no client is created and nothing is sent.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from answers.data import HERE, digest
from answers.providers import AnthropicProvider, OpenAiProvider, Reply, Request

APPROVAL = HERE / "approval.json"
PRICES = HERE / "prices.json"
_FIELDS = {
    "approved_by",
    "date",
    "stage",
    "provider",
    "model",
    "requests",
    "requests_sha256",
    "max_usd",
}


class NotApproved(SystemExit):
    pass


class SpendLimitReached(RuntimeError):
    pass


@dataclass(frozen=True)
class Price:
    input: float
    cached_input: float
    output: float
    batch_factor: float

    def cost(self, reply: Reply) -> float:
        """From the usage that the provider reported. Cache writes are counted as 1.25 inputs."""
        usage = reply.usage
        if usage is None:
            return 0.0
        fresh = usage.input_tokens - usage.cached_input_tokens - usage.cache_write_tokens
        dollars = (
            (fresh + 1.25 * usage.cache_write_tokens) * self.input
            + usage.cached_input_tokens * self.cached_input
            + usage.output_tokens * self.output
        ) / 1e6
        return dollars * (self.batch_factor if reply.batch else 1)

    def ceiling(self, request: Request, *, batch: bool = False) -> float:
        """The most that the request can cost, with one token for each character. The densest
        page of numbers in the corpus has 1.8 characters per token, normal text 4."""
        text = len(request.system) + len(request.user) + len(json.dumps(dict(request.schema)))
        dollars = ((text + 500) * self.input + request.max_output_tokens * self.output) / 1e6
        return dollars * (self.batch_factor if batch else 1)


def load_price(model: str, path: Path = PRICES) -> Price:
    models = json.loads(path.read_text(encoding="utf-8"))["models"]
    if model not in models:
        raise NotApproved(f"There is no checked price for {model}.")
    return Price(**models[model])


def requests_digest(requests: Sequence[Request]) -> str:
    """Covers every word that would be sent, the models and the settings."""
    lines = sorted(
        json.dumps(
            [r.key, r.model, r.system, r.user, dict(r.schema), r.effort, r.max_output_tokens]
        )
        for r in requests
    )
    return digest("\n".join(lines).encode())


def load_approval(
    stage: str,
    provider: str,
    requests: Sequence[Request],
    path: Path = APPROVAL,
) -> dict[str, Any]:
    if not path.is_file():
        raise NotApproved(
            f"No external call was made: {path.name} does not exist. "
            "See docs/LLM_EVALUATION_ARCHITECTURE.md."
        )
    entries = json.loads(path.read_text(encoding="utf-8"))
    entry: dict[str, Any]
    for entry in entries:
        if entry.get("stage") == stage and entry.get("provider") == provider:
            break
    else:
        raise NotApproved(f"No external call was made: {stage} on {provider} is not approved.")
    if missing := _FIELDS - entry.keys():
        raise NotApproved(f"The approval lacks: {', '.join(sorted(missing))}.")
    expected = {
        "model": requests[0].model,
        "requests": len(requests),
        "requests_sha256": requests_digest(requests),
    }
    if wrong := [name for name, value in expected.items() if entry[name] != value]:
        raise NotApproved(f"The requests differ from the approval: {', '.join(wrong)}.")
    if not entry["max_usd"] > 0:
        raise NotApproved("The approval has no spending limit.")
    return dict(entry)


def live_provider(name: str, approval: dict[str, Any]) -> OpenAiProvider | AnthropicProvider:
    """`approval` comes from `load_approval`, which has already compared the requests."""
    if approval["provider"] != name:
        raise NotApproved(f"The approval is for {approval['provider']}, not for {name}.")
    if name == "openai":
        return OpenAiProvider()
    if name == "anthropic":
        return AnthropicProvider()
    raise NotApproved(f"There is no provider {name}.")


class SpendLimit:
    """Reserves the most that a request can cost before it is sent."""

    def __init__(self, max_usd: float, price: Price, spent: float = 0.0) -> None:
        self._max = max_usd
        self._price = price
        self._spent = spent
        self._reserved = 0.0
        self._lock = threading.Lock()

    @property
    def spent(self) -> float:
        return self._spent

    def reserve(self, request: Request, *, batch: bool = False) -> float:
        amount = self._price.ceiling(request, batch=batch)
        with self._lock:
            if self._spent + self._reserved + amount > self._max:
                raise SpendLimitReached(
                    f"Stopped before a request: {self._spent:.2f} of {self._max:.2f} dollars used."
                )
            self._reserved += amount
        return amount

    def settle(self, reserved: float, reply: Reply) -> None:
        # A failed request reports no usage, but may have been billed: keep the full reservation.
        cost = self._price.cost(reply) if reply.usage else reserved
        with self._lock:
            self._reserved -= reserved
            self._spent += cost
