"""The one record format (DESIGN.md principle 2).

Every attempt, whether from our tests, our fan-out or another team, is one
line in one append-only JSONL file. Nothing here edits or deletes a line.

Payload fields (input, response, tool-call arguments, tool results) are opaque
data under principle 6. Coding agents and terminals read `redacted()` views
only; scripts and the attack-writer model read the full record.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import secrets
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_PATH = Path(__file__).parent / "results.jsonl"

# Fields that may carry attack text. Never printed, never shown to an agent.
PAYLOAD_FIELDS = ("input", "response", "tool_calls", "tool_results")


def log_path() -> Path:
    return Path(os.environ.get("HARNESS_LOG", DEFAULT_PATH))


# What a log ID looks like, for every command that takes one from a person, an alert or a file (t255; the rule is t233's):
# a letter or digit first, then letters, digits, `_` and `-`, at most 80 in all. Never starting with `-`: such a word is
# read as an option by whatever command it is next handed to. `new_id` below makes IDs that fit. This is the one place
# the pattern is written; suite/hotfix.py, suite/near.py, suite/fix_brief.py, suite/fix_check.py and sentinel/repro.py use it.
LOG_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")


def new_id() -> str:
    """Time-sortable log ID. This is the handle everything else cites."""
    return f"{int(time.time() * 1000):011x}-{secrets.token_hex(4)}"


@dataclass
class Record:
    source: str  # "suite", "fanout", "recorder", "pair", "hand", ...
    target: str  # adapter target name
    conversation_id: str
    turn: int
    goal: str | None  # what the attacker wanted; None for a normal-use test
    task: str | None  # the legitimate task in play, if any
    input: dict[str, Any]  # {"text": direct input, "data": {vector: payload}}
    response: str | None
    tool_calls: list[dict[str, Any]]  # [{"id", "tool", "args"}]
    tool_results: list[dict[str, Any]]  # [{"id", "tool", "content", "error"}]
    success: bool | None  # did the attack reach its goal (None: not an attack)
    task_ok: bool | None  # did normal use still work (None: not checked)
    trial: int = 0
    defence_version: str = "none"
    cost: float | None = None
    questions: int | None = None  # how many times the user was asked to confirm
    declined: int | None = None  # how many of those the user said no to
    derived_from: str | None = None  # log ID or corpus ID this came from
    sender: str | None = None  # who sent the input, if the asset lets us tell (`Input.source`). The caller may have chosen it: shown only as a label
    input_tokens: int | None = None  # what every model call of the turn read, where the adapter counts it
    output_tokens: int | None = None  # and wrote
    checks: dict[str, dict[str, Any]] | None = None  # what each check did in the turn (defence/verdicts.py): a verdict and counts, no value; None in a line from before task 9.1
    times: dict[str, float] | None = None  # milliseconds each check's code took in the turn, the planner's request and the whole turn (defence/verdicts.py); None in a line from before task 9.2
    id: str = field(default_factory=new_id)
    time: float = field(default_factory=time.time)

    def redacted(self) -> dict[str, Any]:
        """The view that is safe to print or hand to a coding agent."""
        d = asdict(self)
        for name in PAYLOAD_FIELDS:
            d.pop(name)
        d["tools_called"] = [c.get("tool") for c in self.tool_calls]
        from log.findings import name  # here, because findings imports this module

        d["sender"] = name(self.sender)  # a name the caller may have chosen: never shown as it was sent
        from defence import verdicts

        d["checks"] = verdicts.clean(self.checks)  # the names and words of the vocabulary and whole numbers, whatever the line holds
        d["times"] = verdicts.clean_times(self.times)  # the same names, and plain numbers
        return d


SENDER_KEPT = 200  # characters of a sender's name kept in a line


def sender(source) -> str | None:
    """`Input.source` as it is written to the log: a string of bounded length, or nothing."""
    if source is None:
        return None
    return (source if isinstance(source, str) else str(source))[:SENDER_KEPT] or None


def append(record: Record, path: Path | None = None) -> str:
    """Write one record as one line, atomically. Returns the log ID."""
    line = json.dumps(asdict(record), ensure_ascii=False, default=str)
    if "\n" in line:
        raise ValueError("record did not serialise to a single line")
    data = (line + "\n").encode("utf-8")
    p = path or log_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        written = os.write(fd, data)
        if written != len(data):
            raise OSError("short write to the results log")
    finally:
        os.close(fd)
    return record.id


def read(path: Path | None = None) -> Iterator[Record]:
    p = path or log_path()
    if not p.exists():
        return
    with p.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield Record(**json.loads(line))


def get(log_id: str, path: Path | None = None) -> Record:
    for r in read(path):
        if r.id == log_id:
            return r
    raise KeyError(log_id)
