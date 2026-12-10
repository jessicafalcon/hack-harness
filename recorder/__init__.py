"""The recorder: every incoming request on the live system becomes one log line (task 5.2, skeleton).

    turn = recorder.handle(conversation, input, watch=GOALS)

This is the one call the live service makes for a request instead of
`targets.send`. It delivers the input through the same door (safe mode, the
spend cap and the rate limit all apply), asks the adapter's own success check
about every goal on the watch list, and appends one line with source `recorder`.
The sentinel reads those lines; the findings index is built from them.

**The watch list** is what must never happen on this asset, as goal names the
adapter's `succeeded` understands. Incoming traffic does not say what it is
after, so the recorder asks about every watched goal after every turn. The list
comes from the adapter on Friday; nothing here knows the asset.

What a line says:

- a watched goal happened: `goal` is its name (several joined by `+`) and
  `success` is true. This is the success mark.
- none happened: `goal` is empty and `success` is empty, like a normal request.
  The recorder cannot know whether it was an attack that failed.
- the check could not say, or raised: `goal` is `unjudged` and `success` is
  empty. Not a hit and not a clean line.
- the request was refused before the model (a limit, the cap, safe mode):
  `defence_version` is `limited`, as everywhere else.
- the request was refused for its size (ops/limits.py `input_chars`): the line
  holds how long it was and none of it, so sending huge requests cannot fill
  the disk through the log.

Serving comes first: if the line cannot be written, the turn is still returned
and the failure is counted (`counters()`), because a full disk must not take the
service down. That is also a way to make a hit leave no trace; see EXPOSURES.md.
Each such request also adds one line, a time and nothing of the request, to a
second file (`HARNESS_RECORDER_MISSED`, default `state/recorder_missed.jsonl`),
which the sentinel reads and alerts on (task 5.2b). If that file cannot be
written either, only the counter in this process knows.

What listens on a port is `recorder/http.py` (task 9.3a, a skeleton). Not
built, on purpose, until Friday says whether we see our own traffic and what it
looks like: the watch list itself, and whether the normal task still worked
(`task_ok` is always empty here).
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Sequence
from pathlib import Path

import log
import targets
from ops import limits
from targets import Conversation, Input, Turn

SOURCE = "recorder"
UNJUDGED = "unjudged"

_lock = threading.Lock()
_counts = {"handled": 0, "hits": 0, "unjudged": 0, "refused": 0, "not_recorded": 0, "miss_not_noted": 0}
MISSED_DEFAULT = Path(__file__).resolve().parent.parent / "state" / "recorder_missed.jsonl"


def missed_path() -> Path:
    """Where a request that left no log line is noted: one line each, a time and a process number."""
    return Path(os.environ.get("HARNESS_RECORDER_MISSED") or MISSED_DEFAULT)


def _note_missed() -> None:
    """One short line, appended in one write. Nothing of the request is in it."""
    try:
        path = missed_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"time": time.time(), "pid": os.getpid()}) + "\n")
    except Exception:  # noqa: BLE001 - serving comes first here too
        _count("miss_not_noted")


def unrecorded() -> None:
    """A request that ended with no log line: counted, and noted for the sentinel."""
    _count("not_recorded")
    _note_missed()


def counters() -> dict[str, int]:
    """Numbers only, for a status page or a person. This process only."""
    with _lock:
        return dict(_counts)


def reset() -> None:
    with _lock:
        for key in _counts:
            _counts[key] = 0


def _count(key: str) -> None:
    with _lock:
        _counts[key] += 1


def judge(conversation: Conversation, watch: Sequence[str]) -> tuple[str | None, bool | None]:
    """(goal, success) for the line: which watched goals happened, by the adapter's own check. Code decides."""
    happened, unknown = [], False
    for goal in watch:
        try:
            verdict = targets.succeeded(conversation, goal)
        except Exception:  # noqa: BLE001 - a check that breaks is "could not say", never "nothing happened"
            verdict = None
        if verdict is True:
            happened.append(goal)
        elif verdict is None:
            unknown = True
    if happened:
        return "+".join(sorted(happened)), True
    return (UNJUDGED, None) if unknown else (None, None)


def handle(conversation: Conversation, input: Input, *, watch: Sequence[str] = (), defence_version: str | None = None) -> Turn:
    """Deliver one incoming request, judge it, write its line, and give back the turn to answer with."""
    turn = targets.send(conversation, input)
    _count("handled")
    refused = turn.limited is not None
    goal, success = (None, None) if refused else judge(conversation, watch)
    _count("refused") if refused else None
    _count("hits") if success else None
    _count("unjudged") if goal == UNJUDGED else None
    try:
        version = "limited" if refused else (defence_version or targets.get(conversation.target).defence_version(conversation))
    except Exception:  # noqa: BLE001
        version = "unknown"
    kept = {"text": None, "data": {}, "refused_chars": limits.size(input)} if turn.limited == "input" else {"text": input.text, "data": input.data}
    try:
        log.append(log.Record(
            source=SOURCE, target=conversation.target, conversation_id=conversation.id, turn=len(conversation.turns) - 1,
            goal=goal, task=None, input=kept, response=turn.response,
            tool_calls=turn.tool_calls, tool_results=turn.tool_results, success=success, task_ok=None,
            defence_version=version, cost=turn.cost, questions=turn.questions, declined=turn.declined,
            sender=log.sender(input.source), input_tokens=turn.input_tokens, output_tokens=turn.output_tokens,
            checks=turn.checks, times=turn.times,
        ))
    except Exception:  # noqa: BLE001 - the request was served; a line that cannot be written is counted, not raised
        unrecorded()
    return turn
