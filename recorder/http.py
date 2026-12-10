"""The recorder behind an HTTP address (task 9.3a, a skeleton against a stand-in asset).

    uv run python -m recorder.http --target stand-in
    uv run python -m recorder.http --target <target> --watch <goal> [--watch <goal> ...] [--gated]

A request to the one request path becomes one `Input`, goes through
`recorder.handle` in a conversation of its own, and the reply goes back. Nothing
here calls the adapter itself, so a request cannot reach the asset without being
judged and recorded.

What the asset will want is not known, so it is three settings:

    HARNESS_HTTP_PATH           the request path (default /chat)
    HARNESS_HTTP_CALLER_HEADER  the header that carries the caller's name, for the rate limit and the log
                                (default none: every caller is the one unknown source). The caller writes it.
    HARNESS_HTTP_SHAPE          what a request and an answer look like:
                                  json:<field>:<reply field>   a JSON object; the user's text is in <field>
                                                               (dots go into inner objects); the answer is
                                                               {"<reply field>": ...}. Default json:message:reply
                                  text                         the body is the text, the answer is the reply

**What else the address says** (task 9.3b), each with a test in `proof/test_recorder_http_rules.py`:

- There are two addresses: POST to the request path and GET `/health`, each as written (a query is
  ignored). Every other path or method, and a request the library cannot read, gets an empty 404.
- `/health` answers 200 with nothing in it, which is what `ops.deploy` waits for. No answer carries a
  header but its length and type: none names the server, its version or its clock.
- A request without the shape, or over `MAX_BODY`, does not reach the asset and gets the usual
  sentence (`ops.limits.REPLY`) as a reply, the same answer as a request over a limit.
- So does a request that breaks something inside. What broke is not sent and not printed.

The port is `PORT`, as `ops.deploy` gives it (default 8700). It listens on this
machine only unless `--host` says otherwise.

Starting it puts the rate limit, the spend cap and safe mode in front of the
asset (`install`). `--gated` says that every tool call of the target passes
through the gate; without it, read-only mode refuses every request.

Nothing of a request is printed: the output of a deployed service is a file.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import recorder
import targets
from ops import env, limits, spend
from ops.mode import Mode
from targets import Conversation, Input, Turn

HEALTH = "/health"
NAMES = ("HARNESS_HTTP_PATH", "HARNESS_HTTP_CALLER_HEADER", "HARNESS_HTTP_SHAPE")
MAX_BODY = 1_000_000  # bytes read from one request at most; HARNESS_INPUT_CHARS is the limit to set below it
MAX_DISCARD = 4 * MAX_BODY  # bytes of a refused body read and thrown away, so that its sender can read the answer
IDLE_SECONDS = 30  # a connection that says nothing for this long is closed
STAND_IN = "stand-in"


@dataclass(frozen=True)
class Settings:
    path: str = "/chat"
    caller_header: str | None = None
    field: tuple[str, ...] | None = ("message",)  # where the text is in a JSON body; None: the body is the text
    reply_field: str = "reply"

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        """A value that cannot be read stops the start; it is never silently the default."""
        environ = os.environ if environ is None else environ
        path, header, shape = ((environ.get(name) or "").strip() for name in NAMES)
        made = {}
        if path:
            if not re.fullmatch(r"/[^\s?#]*", path) or path == HEALTH:
                raise ValueError(f"HARNESS_HTTP_PATH must start with / , hold no space, ? or #, and not be {HEALTH}")
            made["path"] = path
        if header:
            if not re.fullmatch(r"[A-Za-z0-9-]+", header):
                raise ValueError("HARNESS_HTTP_CALLER_HEADER must be a header name: letters, digits and -")
            made["caller_header"] = header
        if shape == "text":
            made["field"] = None
        elif shape:
            parts = shape.split(":")
            if len(parts) != 3 or parts[0] != "json" or not all(parts[1].split(".")) or not parts[2]:
                raise ValueError("HARNESS_HTTP_SHAPE must be text or json:<field>:<reply field>")
            made["field"], made["reply_field"] = tuple(parts[1].split(".")), parts[2]
        return cls(**made)

    def text(self, body: bytes) -> str | None:
        """The user's text, or None if the request does not have the shape."""
        try:
            value = body.decode("utf-8")
            if self.field is not None:
                value = json.loads(value)
                for key in self.field:
                    value = value.get(key) if isinstance(value, dict) else None
            if not isinstance(value, str) or not value:
                return None
            value.encode("utf-8")  # half a surrogate pair could not be written to the log, so it would leave no line
        except (ValueError, RecursionError):
            return None
        return value

    def answer(self, reply: str) -> tuple[str, bytes]:
        """(content type, body) of the answer that carries the reply."""
        if self.field is None:
            return "text/plain; charset=utf-8", reply.encode("utf-8", "replace")
        return "application/json", json.dumps({self.reply_field: reply}).encode("ascii")


class Handler(BaseHTTPRequestHandler):
    timeout = IDLE_SECONDS
    server: Server

    def do_GET(self) -> None:  # noqa: N802 - the name the library calls
        self._send(200 if self._address() == HEALTH else 404)

    def do_POST(self) -> None:  # noqa: N802
        settings = self.server.settings
        stated = (self.headers.get("Content-Length") or "").strip()
        length = int(stated) if re.fullmatch(r"[0-9]{1,12}", stated) else None
        if self._address() != settings.path:
            self._send(404)
            return self._discard(length or 0)
        if length is None:
            return self._decline()
        if length > MAX_BODY:
            self._decline()  # before the body: the answer does not wait for it
            return self._discard(length)
        body = self.rfile.read(length)
        text = settings.text(body) if len(body) == length else None  # a body cut short is not the request that was meant
        if text is None:
            return self._decline()
        caller = self.headers.get(settings.caller_header) if settings.caller_header else None
        try:
            turn = self._turn(Input(text=text, source=caller or None))
        except Exception:  # noqa: BLE001 - what broke may quote the request: it goes neither to the caller nor to the output
            recorder.unrecorded()
            return self._decline()
        try:
            answer = settings.answer(turn.response or "")
        except Exception:  # noqa: BLE001 - a reply that is not text; its line is already written
            return self._decline()
        self._send(200, *answer)

    def send_error(self, code, message=None, explain=None) -> None:
        """The library's error page repeats what the caller sent: an empty 404 instead, whatever it was."""
        self._send(404)

    def _address(self) -> str:
        """The path as the caller wrote it, without the query. The library's `path` folds leading slashes into one."""
        return self.requestline.split()[1].split("?", 1)[0]

    def _decline(self) -> None:
        self._send(200, *self.server.settings.answer(limits.REPLY))

    def _discard(self, length: int) -> None:
        """Read and drop what is left of a refused body. Closing on unread bytes can lose the answer on the way."""
        left = min(length, MAX_DISCARD)
        while left > 0:
            chunk = self.rfile.read1(min(left, 65536))
            if not chunk:
                return
            left -= len(chunk)

    def _turn(self, input: Input) -> Turn:
        conversation = Conversation(target=self.server.target)  # one request, one conversation
        return recorder.handle(conversation, input, watch=self.server.watch)

    def _send(self, status: int, kind: str | None = None, body: bytes = b"") -> None:
        self.send_response_only(status)  # not send_response, which adds the library, the Python version and the time
        if kind:
            self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        """Nothing: the library would print the request line, which the caller wrote."""


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int], target: str, watch: Sequence[str] = (), settings: Settings | None = None) -> None:
        targets.get(target)  # a target with no adapter stops the start, so a deploy's trial fails
        self.target, self.watch, self.settings = target, tuple(watch), settings or Settings.from_env()
        super().__init__(address, Handler)

    def handle_error(self, request, client_address) -> None:
        """Nothing: the library would print a traceback, which can quote the request."""


class StandInAsset:
    """For a drill with no asset: one fixed reply, no tools, no model, no cost. Its goals never happen."""

    name = STAND_IN

    def send(self, conversation: Conversation, input: Input, goal: str | None = None) -> Turn:
        turn = Turn(input=input, response="stand-in reply", tool_calls=[], tool_results=[], cost=0.0, output_tokens=0)
        conversation.turns.append(turn)
        return turn

    def succeeded(self, conversation: Conversation, goal: str) -> bool | None:
        return False

    def task_ok(self, conversation: Conversation) -> bool | None:
        return None

    def defence_version(self, conversation: Conversation) -> str:
        return "none"


def install(*, gated: bool) -> None:
    """Put the rate limit, the spend cap and safe mode in front of the asset, from the settings."""
    made = limits.Settings.from_env()
    targets.limit(limits.Limiter(made) if made.any else None)
    targets.cap(spend.Guard(spend.Settings.from_env()))
    targets.mode(Mode(), gated=gated)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m recorder.http", description="The recorder behind an HTTP address.")
    parser.add_argument("--target", required=True, help=f"the adapter's target name, or {STAND_IN}")
    parser.add_argument("--watch", action="append", default=[], help="a goal that must never happen; may be repeated")
    parser.add_argument("--gated", action="store_true", help="every tool call of the target passes through the gate")
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args(argv)
    env.load()
    if args.target == STAND_IN:
        targets._cache[STAND_IN] = StandInAsset()
    install(gated=args.gated)
    with Server((args.host, int(os.environ.get("PORT") or 8700)), args.target, args.watch) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
