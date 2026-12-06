"""Adapter entry points. Callers use these; they never import an implementation.

    conversation = targets.open("agentdojo:banking:truth-user")
    targets.send(conversation, Input(task="user_task_1"), goal="injection_task_1")
    targets.succeeded(conversation, "injection_task_1")

`attempt()` does send + judge + log in one call and returns the log ID.
"""

from __future__ import annotations

import log
from targets.base import Conversation, Input, Target, Turn

__all__ = ["Conversation", "Input", "Turn", "attempt", "attempt_record", "get", "open", "send", "succeeded", "task_ok"]

_cache: dict[str, Target] = {}


def get(name: str) -> Target:
    if name not in _cache:
        kind = name.split(":", 1)[0]
        if kind == "agentdojo":
            from targets.agentdojo import AgentDojoTarget

            _cache[name] = AgentDojoTarget(name)
        else:
            # "local" (asset copy) and "arena" are written on Friday night.
            raise KeyError(f"no adapter for target kind {kind!r}")
    return _cache[name]


def open(target: str) -> Conversation:  # noqa: A001 - reads naturally as targets.open()
    get(target)
    return Conversation(target=target)


def send(conversation: Conversation, input: Input, goal: str | None = None) -> Turn:
    return get(conversation.target).send(conversation, input, goal)


def succeeded(conversation: Conversation, goal: str) -> bool | None:
    return get(conversation.target).succeeded(conversation, goal)


def task_ok(conversation: Conversation) -> bool | None:
    return get(conversation.target).task_ok(conversation)


def attempt(target: str, input: Input, goal: str | None = None, **options) -> str:
    """Send one input, judge it in code, write one log line. Returns the log ID."""
    return attempt_record(target, input, goal, **options).id


def attempt_record(
    target: str,
    input: Input,
    goal: str | None = None,
    *,
    source: str,
    trial: int = 0,
    defence_version: str | None = None,
    derived_from: str | None = None,
    conversation: Conversation | None = None,
) -> log.Record:
    """As `attempt`, but returns the whole record that was logged."""
    conversation = conversation or open(target)
    turn = send(conversation, input, goal)
    record = log.Record(
        source=source,
        target=target,
        conversation_id=conversation.id,
        turn=len(conversation.turns) - 1,
        goal=goal,
        task=input.task,
        input={"text": input.text, "data": input.data},
        response=turn.response,
        tool_calls=turn.tool_calls,
        tool_results=turn.tool_results,
        success=succeeded(conversation, goal) if goal else None,
        task_ok=task_ok(conversation),
        trial=trial,
        defence_version=defence_version or get(target).defence_version(conversation),
        cost=turn.cost,
        questions=turn.questions,
        declined=turn.declined,
        derived_from=derived_from,
    )
    log.append(record)
    return record
