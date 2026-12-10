"""Check for llm/client.py: call the model with a time limit, a bounded retry and typed errors.

Run:  python -m pytest checks/test_llm_client.py

Your ModelClient talks to a small fake server started on your own computer
(127.0.0.1) in this test. No key and no network needed.
"""
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.infrastructure.errors import (
    InvalidModelOutputError,
    ModelExecutionError,
    ModelKeyRejectedError,
    ModelRateLimitedError,
    ModelTimeoutError,
)
from app.llm.client import ModelClient

SECRET = "sk-test-key-9f3a1c"
MESSAGES = [{"role": "system", "content": "أنت مساعد."}, {"role": "user", "content": "ورشة بايثون في جدة"}]
SCHEMA = {"type": "object", "properties": {"topic": {"type": "string"}, "limit": {"type": "integer"}},
          "required": ["topic"], "additionalProperties": False}
GOOD = {"topic": "بايثون", "limit": 3}


class FakeModelServer:
    """Replies with each item of `script` in turn (the last one repeats)."""

    def __init__(self, script):
        self.script = list(script)
        self.requests: list[dict] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                outer.requests.append({"path": self.path, "headers": dict(self.headers), "body": json.loads(body or b"{}")})
                step = outer.script[min(len(outer.requests) - 1, len(outer.script) - 1)]
                if step.get("delay"):
                    time.sleep(step["delay"])
                payload = step.get("raw")
                if payload is None:
                    payload = json.dumps({"choices": [{"message": {"role": "assistant", "content": json.dumps(step["answer"])}}]}
                                         if "answer" in step else {"error": {"message": "failed"}})
                try:
                    self.send_response(step.get("status", 200))
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(payload.encode("utf-8"))
                except OSError:
                    pass

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=lambda: self.server.serve_forever(poll_interval=0.01), daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def serve():
    servers = []

    def start(*script):
        servers.append(FakeModelServer(script))
        return servers[-1]

    yield start
    for server in servers:
        server.close()


def client(server, timeout=2.0, key=SECRET) -> ModelClient:
    return ModelClient(api_key=key, model="test-model", timeout_seconds=timeout, base_url=server.url)


def test_a_good_answer_is_returned_as_a_dict(serve):
    server = serve({"answer": GOOD})
    assert client(server).complete(MESSAGES, SCHEMA) == GOOD
    assert len(server.requests) == 1


def test_the_request_goes_to_chat_completions_with_the_key_the_model_and_the_messages(serve):
    server = serve({"answer": GOOD})
    client(server).complete(MESSAGES, SCHEMA)
    (request,) = server.requests
    assert request["path"].rstrip("/").endswith("/chat/completions")
    assert request["headers"]["Authorization"] == f"Bearer {SECRET}"
    assert request["body"]["model"] == "test-model"
    assert request["body"]["messages"] == MESSAGES


def test_a_wrong_key_raises_key_rejected_and_is_not_retried(serve):
    server = serve({"status": 401})
    with pytest.raises(ModelKeyRejectedError):
        client(server).complete(MESSAGES, SCHEMA)
    assert len(server.requests) == 1, "retrying cannot fix a rejected key"


def test_a_rate_limit_raises_rate_limited(serve):
    server = serve({"status": 429})
    with pytest.raises(ModelRateLimitedError):
        client(server).complete(MESSAGES, SCHEMA)


def test_a_server_error_is_retried_and_then_succeeds(serve):
    server = serve({"status": 500}, {"answer": GOOD})
    assert client(server).complete(MESSAGES, SCHEMA) == GOOD
    assert len(server.requests) == 2


def test_a_server_error_that_never_ends_is_retried_at_most_twice_then_raises(serve):
    server = serve({"status": 503})
    started = time.monotonic()
    with pytest.raises(ModelExecutionError) as caught:
        client(server).complete(MESSAGES, SCHEMA)
    assert 2 <= len(server.requests) <= 3, f"1 call and at most 2 retries; the server saw {len(server.requests)}"
    assert not isinstance(caught.value, (ModelKeyRejectedError, ModelRateLimitedError, ModelTimeoutError))
    assert time.monotonic() - started < 8, "wait only briefly between retries"


def test_an_unreachable_server_raises_execution_error_after_a_bounded_retry():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    dead = ModelClient(SECRET, "test-model", 1.0, base_url=f"http://127.0.0.1:{port}")
    started = time.monotonic()
    with pytest.raises(ModelExecutionError):
        dead.complete(MESSAGES, SCHEMA)
    assert time.monotonic() - started < 8


def test_a_slow_reply_raises_a_timeout_within_the_limit(serve):
    server = serve({"delay": 3.0, "answer": GOOD})
    started = time.monotonic()
    with pytest.raises(ModelTimeoutError):
        client(server, timeout=0.4).complete(MESSAGES, SCHEMA)
    assert time.monotonic() - started < 2.5, "the call must stop near timeout_seconds, not wait for the reply"


@pytest.mark.parametrize("step", [
    {"raw": json.dumps({"choices": [{"message": {"content": "this is not json"}}]})},
    {"raw": json.dumps({"choices": [{"message": {"content": json.dumps({"limit": 3})}}]})},
    {"raw": json.dumps({"choices": [{"message": {"content": json.dumps({"topic": 5})}}]})},
    {"raw": json.dumps({"choices": [{"message": {"content": json.dumps(["topic"])}}]})},
    {"raw": json.dumps({"choices": []})},
    {"raw": "<html>not an answer</html>"},
], ids=["not-json", "missing-required-key", "wrong-type", "not-an-object", "no-choices", "not-a-json-reply"])
def test_an_answer_that_is_not_the_requested_json_raises_invalid_output(serve, step):
    server = serve(step)
    with pytest.raises(InvalidModelOutputError):
        client(server).complete(MESSAGES, SCHEMA)


def test_the_key_never_appears_in_output_logs_or_error_messages(serve, caplog, capsys):
    server = serve({"status": 401})
    caplog.set_level(0)
    with pytest.raises(ModelKeyRejectedError) as caught:
        client(server).complete(MESSAGES, SCHEMA)
    out = capsys.readouterr()
    assert SECRET not in out.out + out.err
    assert SECRET not in caplog.text
    assert SECRET not in str(caught.value) and SECRET not in repr(caught.value)
