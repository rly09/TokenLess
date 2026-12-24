"""Test the real SDKs against a stub on this computer. Nothing leaves the machine.

    cd research && ../.cache/venvs/evaluation/bin/python -m answers.loopback_check

It checks that the installed SDK versions accept our requests, that the bodies on the wire are what
we intend, and that we read the replies correctly. It cannot show that a provider accepts a model
name or a setting: only an approved call can.
"""

from __future__ import annotations

import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from answers.prompt import ANSWER_SCHEMA, ANSWER_SYSTEM
from answers.providers import AnthropicProvider, OpenAiProvider, Request

ANSWER = {"found": True, "answer": "70 cents a mile.", "pages": [5]}
SEEN: list[tuple[str, str, dict[str, Any]]] = []
ANTHROPIC_MESSAGE = {
    "id": "msg_1",
    "type": "message",
    "role": "assistant",
    "model": "claude-opus-5-6",
    "content": [
        {"type": "thinking", "thinking": "", "signature": "x"},
        {"type": "text", "text": json.dumps(ANSWER)},
    ],
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "usage": {
        "input_tokens": 100,
        "cache_read_input_tokens": 20,
        "cache_creation_input_tokens": 5,
        "output_tokens": 30,
    },
}
OPENAI_RESPONSE = {
    "id": "resp_1",
    "object": "response",
    "created_at": 1,
    "status": "completed",
    "model": "gpt-6.2-sol",
    "output": [
        {"type": "reasoning", "id": "rs_1", "summary": []},
        {
            "type": "message",
            "id": "msg_1",
            "status": "completed",
            "role": "assistant",
            "content": [{"type": "output_text", "text": json.dumps(ANSWER), "annotations": []}],
        },
    ],
    "parallel_tool_calls": True,
    "tool_choice": "auto",
    "tools": [],
    "usage": {
        "input_tokens": 120,
        "input_tokens_details": {"cached_tokens": 64, "cache_write_tokens": 8},
        "output_tokens": 40,
        "output_tokens_details": {"reasoning_tokens": 25},
        "total_tokens": 160,
    },
}


def batch(status: str, port: int) -> dict[str, Any]:
    return {
        "id": "msgbatch_1",
        "type": "message_batch",
        "processing_status": status,
        "request_counts": {
            "processing": 0,
            "succeeded": 1,
            "errored": 0,
            "canceled": 0,
            "expired": 0,
        },
        "created_at": "2026-01-01T00:00:00Z",
        "expires_at": "2026-01-02T00:00:00Z",
        "ended_at": None,
        "cancel_initiated_at": None,
        "archived_at": None,
        "results_url": f"http://127.0.0.1:{port}/v1/messages/batches/msgbatch_1/results",
    }


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *_: object) -> None:
        pass

    def _reply(self, text: str, status: int = 200) -> None:
        data = text.encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(("POST", self.path, body))
        port = int(self.server.server_address[1])  # type: ignore[index]
        if self.path.endswith("/responses"):
            if body["input"] == "fail":
                self._reply('{"error": {"message": "stub"}}', 400)
            else:
                self._reply(json.dumps(OPENAI_RESPONSE))
        elif self.path.endswith("/batches"):
            self._reply(json.dumps(batch("in_progress", port)))
        else:
            self._reply(json.dumps(ANTHROPIC_MESSAGE))

    def do_GET(self) -> None:
        port = int(self.server.server_address[1])  # type: ignore[index]
        if self.path.endswith("/results"):
            result = {"type": "succeeded", "message": ANTHROPIC_MESSAGE}
            self._reply(json.dumps({"custom_id": "k1", "result": result}) + "\n")
        else:
            self._reply(json.dumps(batch("ended", port)))


def block_network() -> None:
    """Any connection to another host raises, whatever library makes it."""
    connect, lookup = socket.socket.connect, socket.getaddrinfo

    def only_loopback(self: socket.socket, address: Any) -> None:  # noqa: ANN401
        if not isinstance(address, tuple) or address[0] != "127.0.0.1":
            raise RuntimeError(f"blocked: {address}")
        connect(self, address)

    def only_local_name(host: Any, *args: Any, **kwargs: Any) -> Any:  # noqa: ANN401
        if host not in ("127.0.0.1", b"127.0.0.1"):
            raise RuntimeError(f"blocked: {host}")
        return lookup(host, *args, **kwargs)

    socket.socket.connect = only_loopback  # type: ignore[assignment, method-assign]
    socket.getaddrinfo = only_local_name


def expect(condition: bool, what: str) -> None:
    if not condition:
        raise SystemExit(f"FAILED: {what}")
    print(f"ok: {what}")


def main() -> None:
    block_network()
    for name in [n for n in os.environ if n.lower().endswith("_proxy")]:
        del os.environ[name]
    os.environ["OPENAI_API_KEY"] = "stub"  # replaces a real key for this process
    os.environ["ANTHROPIC_API_KEY"] = "stub"
    server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    request = Request("k1", "stub-model", ANSWER_SYSTEM, "question", ANSWER_SCHEMA, "medium", 8000)

    openai = OpenAiProvider(f"{base}/v1")
    reply = openai.complete(request)
    _, path, body = SEEN[-1]
    expect(path == "/v1/responses" and body["store"] is False, "OpenAI: no storage requested")
    expect(body["prompt_cache_options"] == {"mode": "explicit"}, "OpenAI: no cache writes")
    expect(body["text"]["format"]["schema"] == ANSWER_SCHEMA, "OpenAI: schema on the wire")
    expect(body["reasoning"] == {"effort": "medium"}, "OpenAI: effort on the wire")
    expect(reply.status == "ok" and reply.content == ANSWER, "OpenAI: answer read")
    usage = reply.usage
    expect(
        usage is not None
        and (usage.input_tokens, usage.cached_input_tokens) == (120, 64)
        and (usage.output_tokens, usage.reasoning_tokens) == (40, 25)
        and usage.cache_write_tokens == 8,
        "OpenAI: usage read",
    )
    bad = Request("k2", "stub-model", "s", "fail", ANSWER_SCHEMA, "medium", 8000)
    expect(openai.complete(bad).status == "error: BadRequestError", "OpenAI: error recorded")

    anthropic = AnthropicProvider(base)
    reply = anthropic.complete(request)
    _, path, body = SEEN[-1]
    expect(path.startswith("/v1/messages"), "Anthropic: path")
    expect(body["output_config"]["format"]["schema"] == ANSWER_SCHEMA, "Anthropic: schema sent")
    expect("temperature" not in body and "thinking" not in body, "Anthropic: no rejected settings")
    expect(reply.status == "ok" and reply.content == ANSWER, "Anthropic: answer read")
    usage = reply.usage
    expect(
        usage is not None and (usage.input_tokens, usage.cached_input_tokens) == (125, 20),
        "Anthropic: usage read",
    )
    batch_id = anthropic.submit([request])
    expect(SEEN[-1][2]["requests"][0]["custom_id"] == "k1", "Anthropic: batch sent")
    replies = anthropic.collect(batch_id)
    expect(
        replies is not None and replies[0].content == ANSWER and replies[0].batch,
        "Anthropic: batch read",
    )
    server.shutdown()
    print("Nothing was sent to a provider.")


if __name__ == "__main__":
    main()
