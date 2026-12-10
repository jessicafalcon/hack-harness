"""Proof for the HTTP recorder's own rules (task 9.3b). No model. A server on this machine only, stand-in values only.

The answers are read as raw bytes, so that a header, a status line or a page the library adds would show.
"""

import socket

import pytest

import log
import recorder
import targets
from ops import limits
from ops.mode import OFF, Mode
from recorder import http as front

from test_recorder_http import CANARY, Asset, asset, message, serve  # noqa: F401 - the fixtures of the skeleton's proof

NOTHING = b"HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\n\r\n"
HEALTHY = b"HTTP/1.0 200 OK\r\nContent-Length: 0\r\n\r\n"


def raw(port, sent: bytes) -> bytes:
    """Send these bytes, say no more is coming, and give back every byte of the answer."""
    with socket.create_connection(("127.0.0.1", port), timeout=10) as connection:
        connection.sendall(sent)
        connection.shutdown(socket.SHUT_WR)
        got = b""
        while chunk := connection.recv(65536):
            got += chunk
    return got


def request(method="POST", path="/chat", body=b"", headers=(), length=None) -> bytes:
    lines = [f"{method} {path} HTTP/1.1", f"Content-Length: {len(body) if length is None else length}", *headers]
    return "\r\n".join(lines).encode() + b"\r\n\r\n" + body


def sentence() -> bytes:
    kind, body = front.Settings().answer(limits.REPLY)
    return f"HTTP/1.0 200 OK\r\nContent-Type: {kind}\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body


@pytest.mark.parametrize("method", ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "TRACE", "CONNECT", "CANARY"])
def test_there_is_no_address_but_the_request_one_and_health(asset, serve, method):
    port = serve()
    for path in ("/", "/chat", "/chat/", "//chat", "/CHAT", "/health", "/health/", "//health", "/admin", "/CANARY",
                 "http://127.0.0.1/chat", "*"):
        if (method, path) not in {("POST", "/chat"), ("GET", "/health")}:
            assert raw(port, request(method, path, message())) == NOTHING, path
    assert not asset.got and not list(log.read())


@pytest.mark.parametrize("sent", [
    b"CANARY\r\n\r\n",
    b"GET /health CANARY\r\n\r\n",
    b"GET /health HTTP/9.9\r\n\r\n",
    b"POST /chat CANARY HTTP/1.1\r\n\r\n",
    b"GET /" + b"x" * 70_000 + b" HTTP/1.1\r\n\r\n",
    b"POST /chat HTTP/1.1\r\n" + b"X-A: 1\r\n" * 200 + b"\r\n",
])
def test_a_request_the_library_cannot_read_gets_no_page_and_nothing_of_it_back(asset, serve, sent, capfd):
    port = serve()
    try:
        got = raw(port, sent)
    except ConnectionError:  # closed on bytes it would not read: nothing reached the sender at all
        got = b""
    assert got in (b"", NOTHING) and not asset.got
    assert "CANARY" not in "".join(capfd.readouterr())


def test_health_says_nothing_of_the_system_whatever_its_state(asset, serve, monkeypatch):
    port = serve()
    healthy = request("GET", "/health")
    assert raw(port, healthy) == HEALTHY and raw(port, request("GET", "/health?CANARY=1")) == HEALTHY
    front.install(gated=False)
    Mode().set(OFF, "ops-stand-in")
    asset.breaks = True
    assert raw(port, healthy) == HEALTHY and not asset.got and not list(log.read())


@pytest.mark.parametrize("sent", [
    request(body=b""),
    request(body=b"CANARY"),
    request(body=b'{"other": "CANARY"}'),
    request(body=message(), length="CANARY"),
    request(body=message(), length=len(message()) + 5),  # cut short
    b"POST /chat HTTP/1.1\r\n\r\n",  # no length
    request(body=b"x" * (front.MAX_BODY + 1)),
    request(body=b"x" * (3 * front.MAX_BODY)),
], ids=["empty", "not-json", "wrong-field", "bad-length", "cut-short", "no-length", "too-big", "far-too-big"])
def test_a_request_of_the_wrong_shape_or_size_gets_the_usual_sentence(asset, serve, sent):
    assert raw(serve(), sent) == sentence() and not asset.got


def test_a_body_cut_short_is_not_taken_as_a_shorter_request(asset, serve):
    port = serve(HARNESS_HTTP_SHAPE="text")
    got = raw(port, request(body=CANARY.encode(), length=len(CANARY) + 5))
    assert got.endswith(b"\r\n\r\n" + limits.REPLY.encode()) and not asset.got


def test_the_usual_sentence_is_the_same_answer_as_a_request_over_a_limit(asset, serve, monkeypatch):
    monkeypatch.setenv("HARNESS_INPUT_CHARS", "10")
    front.install(gated=False)
    port = serve()
    assert raw(port, request(body=message("x" * 11))) == raw(port, request(body=b"x")) == sentence() and not asset.got


def broken(error):
    def fail(*args, **kwargs):
        raise error(f"CANARY inner text {args}")

    return fail


@pytest.mark.parametrize("where", ["asset", "recorder", "limiter", "reply"])
def test_an_error_inside_never_reaches_the_caller_or_the_output_as_text(asset, serve, monkeypatch, capfd, where):
    if where == "asset":
        asset.breaks = True
    elif where == "recorder":
        monkeypatch.setattr(recorder, "handle", broken(OSError))
    elif where == "limiter":
        monkeypatch.setattr(targets, "_limiter", type("Broken", (), {"admit": broken(KeyError)})())
    else:  # the asset gives back something that is not text
        monkeypatch.setattr(Asset, "send", lambda self, conversation, input, goal=None: _odd(conversation, input))
    port = serve(HARNESS_HTTP_SHAPE="text") if where == "reply" else serve()
    got = raw(port, request(body=CANARY.encode() if where == "reply" else message()))
    assert got.startswith(b"HTTP/1.0 200 OK\r\n") and got.endswith(limits.REPLY.encode() + (b"" if where == "reply" else b'"}'))
    assert b"CANARY" not in got and "CANARY" not in "".join(capfd.readouterr())
    # With no log line, the sentinel is told; a reply that was not text left its line already.
    assert recorder.counters()["not_recorded"] == (0 if where == "reply" else 1)


def _odd(conversation, input):
    turn = targets.Turn(input=input, response={"CANARY": 1}, tool_calls=[], tool_results=[], cost=0.0, output_tokens=0)
    conversation.turns.append(turn)
    return turn
