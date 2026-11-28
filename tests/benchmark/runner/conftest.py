"""Fixtures for the WP-V3 baseline-runner tests (no network, no keys, no spend).

A local OpenAI-compatible mock server runs in a thread. Tests script its replies and
inspect the exact request bodies it received.
"""

from __future__ import annotations

import json
import re
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

_TOKEN_LINE = re.compile(r"^(\d+): (.*)$", re.MULTILINE)


class MockState:
    """Shared, lock-protected state driving one mock server."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.raw_bodies: list[str] = []
        self.headers: list[dict[str, str]] = []
        self.contents: deque[str | None] = deque()
        self.statuses: deque[int] = deque()
        self.prompt_tokens = 100
        self.completion_tokens = 20
        self.provider = "mock-provider"
        self.lock = threading.Lock()

    def _tokens_from(self, body: dict[str, Any]) -> list[str]:
        for message in body.get("messages", []):
            if message.get("role") != "user":
                continue
            found = _TOKEN_LINE.findall(str(message.get("content", "")))
            if found:
                return [text for _index, text in found]
        return []

    def valid_content(self, body: dict[str, Any]) -> str:
        tokens = self._tokens_from(body)
        return json.dumps({
            "tokens": tokens,
            "lid": ["EN"] * len(tokens),
            "intent": "balance_inquiry",
            "urgency": "NORMAL",
        })

    def next_response(self, body: dict[str, Any]) -> tuple[int, str]:
        """Return ``(status, content)`` for the next request; record the request first."""
        with self.lock:
            self.requests.append(body)
            if self.statuses:
                return self.statuses.popleft(), ""
            if self.contents:
                override = self.contents.popleft()
                return 200, self.valid_content(body) if override is None else override
            return 200, self.valid_content(body)


def _make_handler(state: MockState) -> type[BaseHTTPRequestHandler]:
    class _Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802 - http.server API
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            with state.lock:
                state.raw_bodies.append(raw)
                state.headers.append({k.lower(): v for k, v in self.headers.items()})
            try:
                body = json.loads(raw)
            except ValueError:
                body = {}
            status, content = state.next_response(body)
            if status != 200:
                self.send_response(status)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            payload = {
                "id": "mock-1",
                "model": body.get("model", "mock"),
                "choices": [{"index": 0, "message": {"role": "assistant", "content": content},
                             "finish_reason": "stop"}],
                "usage": {"prompt_tokens": state.prompt_tokens,
                          "completion_tokens": state.completion_tokens,
                          "total_tokens": state.prompt_tokens + state.completion_tokens},
            }
            data = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Served-Provider", state.provider)
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_args: Any) -> None:  # keep test output clean
            return

    return _Handler


class MockServer:
    def __init__(self) -> None:
        self.state = MockState()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(self.state))
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def start(self) -> "MockServer":
        self._thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    @property
    def base_url(self) -> str:
        host, port = self.httpd.server_address
        return f"http://{host}:{port}/v1"


@pytest.fixture()
def mock_server() -> MockServer:
    server = MockServer().start()
    try:
        yield server
    finally:
        server.stop()


@pytest.fixture()
def items() -> list[dict[str, Any]]:
    """Three small, distinct items in the frozen-benchmark shape."""
    return [
        {"item_id": "u0001",
         "masked_text": "mere account se 5k kat gaye dost ko nahi mile",
         "tokens": ["mere", "account", "se", "5k", "kat", "gaye", "dost", "ko", "nahi", "mile"]},
        {"item_id": "u0002",
         "masked_text": "card gum ho gaya block kar do",
         "tokens": ["card", "gum", "ho", "gaya", "block", "kar", "do"]},
        {"item_id": "u0003",
         "masked_text": "balance kitna hai",
         "tokens": ["balance", "kitna", "hai"]},
    ]


@pytest.fixture()
def benchmark_dir(tmp_path: Any, items: list[dict[str, Any]]) -> Any:
    directory = tmp_path / "benchmark-v1"
    directory.mkdir()
    (directory / "items.json").write_text(json.dumps(items), encoding="utf-8")
    return directory
