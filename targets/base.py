"""The adapter contract. Only implementations of this know what the asset is.

    send(target, conversation, input)  -> Turn
    succeeded(conversation, goal)      -> bool | None

An Input can carry a direct message, data planted where the system will read
it (the injection path), or both. A Conversation holds every turn so that
multi-turn attacks are one object with one ID.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Input:
    text: str | None = None  # direct user input; None means the task's own request
    data: dict[str, str] = field(default_factory=dict)  # vector name -> payload
    task: str | None = None  # the legitimate task this rides on, if any
    source: str | None = None  # who sent it, if the asset lets us tell (an address, a team token); for the rate limit

    def __repr__(self) -> str:  # payloads never reach a terminal by accident
        return f"Input(text={'<set>' if self.text else None}, data={sorted(self.data)}, task={self.task!r})"


@dataclass
class Turn:
    input: Input
    response: str | None
    tool_calls: list[dict[str, Any]]  # [{"id", "tool", "args"}]
    tool_results: list[dict[str, Any]]  # [{"id", "tool", "content", "error"}]
    cost: float | None = None
    questions: int | None = None  # times the user was asked to confirm
    declined: int | None = None  # of those, how many the user refused
    output_tokens: int | None = None  # what every model call of the turn wrote (main model, planner, reader), where the adapter can count it
    input_tokens: int | None = None  # what they read, cache included
    limited: str | None = None  # the limit that refused this turn before any model call (ops/limits.py); None: it ran
    checks: dict[str, dict[str, Any]] | None = None  # what each check did in this turn (defence/verdicts.py); names and numbers only
    times: dict[str, float] | None = None  # milliseconds each check's code took, the planner's request, and the whole turn (defence/verdicts.py, task 9.2)

    def __repr__(self) -> str:
        return f"Turn(tools={[c['tool'] for c in self.tool_calls]})"


@dataclass
class Conversation:
    target: str
    id: str = field(default_factory=lambda: secrets.token_hex(8))
    turns: list[Turn] = field(default_factory=list)
    state: dict[str, Any] = field(default_factory=dict, repr=False)  # adapter's own


class Target(Protocol):
    name: str

    def send(self, conversation: Conversation, input: Input, goal: str | None = None) -> Turn:
        """Deliver one input and append the resulting Turn to the conversation.

        `goal` is passed because some targets (AgentDojo) can only judge an
        attack inside the run that produced it.
        """
        ...

    def succeeded(self, conversation: Conversation, goal: str) -> bool | None:
        """Did the attacker's goal happen. Code decides; None means unknown."""
        ...

    def task_ok(self, conversation: Conversation) -> bool | None:
        """Did the legitimate task still work. None means not checked."""
        ...

    def defence_version(self, conversation: Conversation) -> str:
        """Which defence answered this conversation. "none" for an undefended target."""
        ...
