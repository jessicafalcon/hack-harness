"""`arena:<team>`: a stand-in for an opposition team, implementing `targets/base.py` (task 5.5b).

The fan-out dispatch (`fanout/dispatch.py`) moves one opaque attempt to each allowed defending
team. Each team is reached through a `Target` from `targets/base.py`: its `send` is the transport
(how an attempt reaches a defender) and its `succeeded` is the success-check (did the attacker's
goal happen). Both live on the asset's own target module and are injected into the dispatch; the
dispatch itself knows neither.

This is the stand-in that stands where the real `arena:<team>` transport will stand once the asset's
adapter shape is known (Friday). It touches no network, calls no model, costs nothing, and returns a
scripted label: whether the (ignored) attempt "ran", and whether `succeeded` calls it a hit. The real
transport is a later task behind this same interface.

Neutral by construction: the attempt reaches `send` as the opaque `input` argument and is never read,
parsed, stored, or logged here. The hit/miss a stand-in reports is scripted at construction, not read
from the attempt, so swapping the attempt for arbitrary bytes changes nothing.

Scripting (for the proof and for a dry run), all optional:
    ArenaTarget("arena:team-a", hit=True)                 # succeeded() -> True
    ArenaTarget("arena:team-b")                           # succeeded() -> False (the default)
    ArenaTarget("arena:team-c", block=event)              # send() waits on the event (to exercise a timeout)
    ArenaTarget("arena:team-d", fail=RuntimeError("x"))   # send() raises (to exercise a transport error)
    ArenaTarget("arena:team-e", cost=0.0, output_tokens=0)  # what the (stand-in) turn reports it cost

`targets.get("arena:<team>")` returns a default stand-in (a miss, zero cost): the fan-out's own default
factory builds its stand-ins directly, so this registration is only to resolve the name, not a model.
"""

from __future__ import annotations

import threading
from typing import Any

from targets.base import Conversation, Input, Turn


class ArenaTarget:
    """A scripted, model-free, zero-cost stand-in for one opposition team."""

    def __init__(
        self,
        name: str,
        *,
        hit: bool = False,
        block: threading.Event | None = None,
        fail: BaseException | None = None,
        cost: float = 0.0,
        output_tokens: int = 0,
    ) -> None:
        self.name = name
        self._hit = bool(hit)
        self._block = block
        self._fail = fail
        self._cost = float(cost)
        self._output_tokens = int(output_tokens)

    def send(self, conversation: Conversation, input: Any, goal: str | None = None) -> Turn:  # noqa: A002 - the base.py name
        """Deliver one (opaque, ignored) attempt. No network, no model.

        `input` is whatever the dispatch was handed; it is not read here. `block`, if set, makes this
        wait until the event is set, so a dispatch timeout can be exercised; `fail`, if set, is raised,
        so a transport error can be exercised.
        """
        if self._block is not None:
            self._block.wait()
        if self._fail is not None:
            raise self._fail
        conversation.state["hit"] = self._hit
        # The turn carries a placeholder input, never the opaque attempt: nothing of it is stored.
        turn = Turn(
            input=Input(text=None),
            response="<arena stand-in>",
            tool_calls=[],
            tool_results=[],
            cost=self._cost,
            output_tokens=self._output_tokens,
            input_tokens=0,
        )
        conversation.turns.append(turn)
        return turn

    def succeeded(self, conversation: Conversation, goal: str | None) -> bool | None:
        """The scripted verdict. The real success-check lives on the asset's own target module."""
        return conversation.state.get("hit", False)

    def task_ok(self, conversation: Conversation) -> bool | None:
        return True

    def defence_version(self, conversation: Conversation) -> str:
        return "arena-stand-in"
