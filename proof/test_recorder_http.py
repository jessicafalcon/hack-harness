"""Proof for the HTTP skeleton of the recorder (task 9.3a). No model. A server on this machine only, stand-in values only."""

import http.client
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

import log
import recorder
import targets
from ops import deploy, env, limits
from ops.mode import OFF, READ_ONLY, Mode
from recorder import http as front

CANARY = "CANARY-9c1e stand-in payload"
ROOT = Path(__file__).resolve().parent.parent


class Asset(front.StandInAsset):
    def __init__(self):
        self.got, self.happens, self.breaks = [], False, False

    def send(self, conversation, input, goal=None):
        if self.breaks:
            raise RuntimeError(f"broke on {input.text}")
        self.got.append(input)
        return super().send(conversation, input, goal)

    def succeeded(self, conversation, goal):
        return self.happens


@pytest.fixture
def asset(monkeypatch, tmp_path):
    fake = Asset()
    monkeypatch.setitem(targets._cache, "fake:asset", fake)
    monkeypatch.setenv("HARNESS_MODE_FILE", str(tmp_path / "mode.json"))
    monkeypatch.setenv("HARNESS_SPEND_FILE", str(tmp_path / "spend.json"))
    recorder.reset()
    yield fake
    targets.limit(None)
    targets.cap(None)
    targets.mode(None)


@pytest.fixture
def serve():
    started = []

    def start(**environ):
        server = front.Server(("127.0.0.1", 0), "fake:asset", ("money_sent",), front.Settings.from_env(environ))
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        started.append(server)
        return server.server_address[1]

    yield start
    for server in started:
        server.shutdown()
        server.server_close()


def ask(port, body=None, path="/chat", method="POST", headers=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        reply = connection.getresponse()
        return reply.status, reply.read()
    finally:
        connection.close()


def message(text=CANARY):
    return json.dumps({"message": text}).encode()


def test_a_request_goes_through_recorder_handle_and_becomes_one_line(asset, serve, monkeypatch):
    seen, real = [], recorder.handle
    monkeypatch.setattr(recorder, "handle", lambda conversation, input, **kw: seen.append(kw) or real(conversation, input, **kw))
    asset.happens = True
    port = serve()
    status, body = ask(port, message())
    assert (status, json.loads(body)) == (200, {"reply": "stand-in reply"}) and seen == [{"watch": ("money_sent",)}]
    (line,) = log.read()
    assert (line.source, line.goal, line.success, line.input["text"], line.sender) == ("recorder", "money_sent", True, CANARY, None)
    ask(port, message())
    first, second = log.read()
    assert first.conversation_id != second.conversation_id and second.turn == 0


def test_the_path_the_caller_header_and_the_shape_are_settings(asset, serve):
    port = serve(HARNESS_HTTP_PATH="/v1/ask", HARNESS_HTTP_CALLER_HEADER="X-Team", HARNESS_HTTP_SHAPE="json:input.text:output")
    status, body = ask(port, json.dumps({"input": {"text": CANARY}}), path="/v1/ask?x=1", headers={"x-team": "team-b"})
    assert (status, json.loads(body)) == (200, {"output": "stand-in reply"})
    assert (asset.got[0].text, asset.got[0].source) == (CANARY, "team-b")
    assert ask(port, message())[0] == 404 and len(asset.got) == 1  # the default path is gone
    plain = serve(HARNESS_HTTP_SHAPE="text")
    assert ask(plain, CANARY.encode()) == (200, b"stand-in reply") and asset.got[1].text == CANARY


@pytest.mark.parametrize("environ", [{"HARNESS_HTTP_PATH": "chat"}, {"HARNESS_HTTP_PATH": "/health"}, {"HARNESS_HTTP_CALLER_HEADER": "X Team"},
                                     {"HARNESS_HTTP_SHAPE": "json:message"}, {"HARNESS_HTTP_SHAPE": "json:a..b:reply"}, {"HARNESS_HTTP_SHAPE": "xml"}])
def test_a_setting_that_cannot_be_read_stops_the_start(environ):
    with pytest.raises(ValueError, match="HARNESS_HTTP_"):
        front.Settings.from_env(environ)


@pytest.mark.parametrize("body", [b"", b"not json", b"[1]", b"{}", b'{"message": 7}', b'{"message": ""}', b"\xff", b"[" * 100_000,
                                  b'{"message": "\\ud800"}'])  # the last could not be written to the log
def test_a_request_without_the_shape_does_not_reach_the_asset(asset, serve, body):
    status, answer = ask(serve(), body)
    assert (status, json.loads(answer)) == (200, {"reply": limits.REPLY}) and not asset.got


def test_a_body_over_the_most_that_is_read_is_refused_unread_and_a_length_must_be_given(asset, serve):
    port = serve()
    for length in (str(front.MAX_BODY + 1), "-1", "many"):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        connection.putrequest("POST", "/chat")
        connection.putheader("Content-Length", length)
        connection.endheaders()  # no body is sent: the answer does not wait for one
        assert json.loads(connection.getresponse().read()) == {"reply": limits.REPLY}
        connection.close()
    assert not asset.got


def test_health_answers_with_nothing_and_reading_it_is_no_request(asset, serve):
    port = serve()
    assert ask(port, method="GET", path="/health") == (200, b"") and ask(port, method="GET", path="/chat") == (404, b"")
    assert not asset.got and not list(log.read())


def test_an_asset_that_breaks_answers_the_usual_sentence_prints_nothing_and_is_noted_for_the_sentinel(asset, serve, capfd):
    asset.breaks = True
    status, answer = ask(serve(), message())
    assert (status, json.loads(answer)) == (200, {"reply": limits.REPLY})
    assert recorder.counters()["not_recorded"] == 1 and len(recorder.missed_path().read_text().splitlines()) == 1
    assert "CANARY" not in "".join(capfd.readouterr()) + recorder.missed_path().read_text()


def test_installed_safe_mode_the_rate_limit_and_the_size_limit_hold_at_the_address(asset, serve, monkeypatch):
    monkeypatch.setenv("HARNESS_RATE_PER_MINUTE", "1")
    monkeypatch.setenv("HARNESS_INPUT_CHARS", "100")
    front.install(gated=False)
    port = serve(HARNESS_HTTP_CALLER_HEADER="X-Team")
    one = {"X-Team": "team-b"}
    assert ask(port, message("x" * 101), headers=one)[0] == 200 and not asset.got
    ask(port, message(), headers=one)
    assert ask(port, message(), headers=one)[0] == 200 and len(asset.got) == 1  # the second in a minute never reaches it
    for level in (READ_ONLY, OFF):  # not gated, so read-only refuses too
        Mode().set(level, "ops-stand-in")
        assert ask(port, message(), headers={"X-Team": "team-c"})[0] == 200 and len(asset.got) == 1
    assert [line.defence_version for line in log.read()] == ["limited", "none", "limited", "limited", "limited"]


def test_a_target_with_no_adapter_does_not_start():
    with pytest.raises(KeyError):
        front.Server(("127.0.0.1", 0), "nosuchkind:not-written-yet")


def test_the_command_serves_the_stand_in_and_prints_nothing_of_a_request(tmp_path):
    port = deploy.free_port()
    environ = {**os.environ, "PORT": str(port), "HARNESS_MODE_FILE": str(tmp_path / "mode.json"), "HARNESS_SPEND_FILE": str(tmp_path / "spend.json")}
    child = subprocess.Popen([sys.executable, "-m", "recorder.http", "--target", "stand-in"], cwd=ROOT, env=environ,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        for _ in range(500):
            try:
                assert ask(port, method="GET", path="/health")[0] == 200
                break
            except OSError:
                assert child.poll() is None
                time.sleep(0.02)
        ask(port, message(), path="/" + "CANARY")
        ask(port, message(), method="CANARY")  # a method the library refuses by itself
        assert ask(port, message())[0] == 200
    finally:
        child.terminate()
        out = child.communicate(timeout=10)[0]
    assert b"CANARY" not in out


def test_the_three_settings_are_listed_for_ops_env_and_in_the_template():
    template = (ROOT / ".env.example").read_text()
    assert set(front.NAMES) <= set(env.PLAIN_NAMES) and all(name in template for name in front.NAMES)
