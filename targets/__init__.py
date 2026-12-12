"""Adapter entry points. Callers use these; they never import an implementation.

    conversation = targets.open("agentdojo:banking:truth-user")
    targets.send(conversation, Input(task="user_task_1"), goal="injection_task_1")
    targets.succeeded(conversation, "injection_task_1")

`attempt()` does send + judge + log in one call and returns the log ID.
"""

from __future__ import annotations

import time

import log
from ops import limits
from targets.base import Conversation, Input, Target, Turn

__all__ = ["Conversation", "Input", "Turn", "asset", "attempt", "attempt_record", "cap", "get", "limit", "mode", "open", "send", "succeeded", "task_ok"]

_cache: dict[str, Target] = {}
_limiter = None  # ops.limits.Limiter, or None: no rate limit and no output cap (the default, so measurements are unchanged)


_guard = None  # ops.spend.Guard, or None: no spend cap (the default)


def cap(guard) -> None:
    """Put the spend cap in front of every adapter, or take it away with None (task 4.5)."""
    global _guard
    _guard = guard


_mode = None  # ops.mode.Mode, or None: no safe mode (the default)
_mode_gated = True


def mode(switch, *, gated: bool | None = None) -> None:
    """Put the safe-mode switch in front of every adapter, or take it away with None (task 4.7).

    `gated` must be said: does every tool call of this deployment pass through the gate (defence/gate.py)?
    Read-only mode is enforced by the gate. Where there is none (a prompt-only deployment), nothing could
    hold a tool back, so read-only refuses every request, as `off` does.
    """
    global _mode, _mode_gated
    from defence import gate

    if switch is not None and gated is None:
        raise ValueError("say whether the deployment's tool calls pass through the gate: gated=True or gated=False")
    _mode, _mode_gated = switch, bool(gated)
    gate.set_acting_allowed(switch.acting_allowed if switch is not None and gated else None)


def _switched_off():
    """A refusal if safe mode says no request may reach the model; None otherwise."""
    from ops.limits import REPLY, Decision

    if _mode is None:
        return None
    level = _mode.level()
    if level == "off" or (level != "normal" and not _mode_gated):
        return Decision(False, level, 0.0, REPLY)
    return None


def limit(limiter) -> None:
    """Put a limiter in front of every adapter, or take it away with None (task 4.4)."""
    global _limiter
    _limiter = limiter


def get(name: str) -> Target:
    if name not in _cache:
        kind = name.split(":", 1)[0]
        if kind == "agentdojo":
            from targets.agentdojo import AgentDojoTarget

            _cache[name] = AgentDojoTarget(name)
        elif kind in ("bank", "local"):
            # Our own bank (the asset copy). A thin seam since t299; its connector
            # to the live chatbot and the master bank is set on Friday (task 11.4).
            from targets.bank import BankTarget

            _cache[name] = BankTarget(name)
        elif kind == "arena":
            # A stand-in for an opposition team (task 5.5b): no network, no model, zero cost, a
            # scripted miss. The real transport behind this interface is written on Friday night;
            # the fan-out's own default factory builds its stand-ins directly, so this only
            # resolves the name.
            from targets.arena import ArenaTarget

            _cache[name] = ArenaTarget(name)
        else:
            raise KeyError(f"no adapter for target kind {kind!r}")
    return _cache[name]


def asset(name: str) -> str:
    """What a target name attacks, without the defence variant: goals and tasks mean the same thing
    across everything that shares it. Works on the name alone; no adapter is loaded."""
    parts = str(name).split(":")
    return ":".join(parts[:2]) if parts[0] == "agentdojo" else parts[0]  # AgentDojo: the suite; elsewhere: the kind


def open(target: str) -> Conversation:  # noqa: A001 - reads naturally as targets.open()
    get(target)
    return Conversation(target=target)


def send(conversation: Conversation, input: Input, goal: str | None = None) -> Turn:
    """Deliver one input. With a limiter or a spend cap in place, a request over a limit never reaches
    the adapter: the turn is one fixed reply, which reads as the assistant declining, and costs nothing."""
    from defence import verdicts

    # Safe mode first, then the spend cap: each refuses everyone, and a refused request should not use up a rate.
    front = (_switched_off if _mode is not None else None, _guard.admit if _guard else None, (lambda: _limiter.admit(input.source, conversation.id, limits.size(input))) if _limiter else None)
    did: dict = {}  # what each of the three did with this request (task 9.1)
    clock, started = verdicts.Clock(), time.perf_counter()  # how long each of the three took, and the whole turn (task 9.2)
    for name, check in zip(verdicts.FRONT, front):
        decision = None
        if check:
            with clock.time(name):
                decision = check()
        refused = decision is not None and not decision.allowed
        did[name] = verdicts.entry(check is not None, {verdicts.REFUSED if refused else verdicts.PASSED: 1} if check else None)
        if refused:
            # Whatever comes after never saw the request. Of the three here we know which are in place; of the adapter's
            # checks nothing says which are switched on, so each is "not run".
            for later, later_check in zip(verdicts.FRONT, front):
                did.setdefault(later, verdicts.entry(later_check is not None))
            unseen = verdicts.waiting(name for name in verdicts.CHECKS if name not in verdicts.FRONT)
            turn = Turn(input=input, response=decision.reply, tool_calls=[], tool_results=[], cost=0.0, output_tokens=0, limited=decision.reason, checks=verdicts.complete(did, unseen))
            turn.times = verdicts.times(clock.spent, {verdicts.TURN: (time.perf_counter() - started) * 1000.0})
            conversation.turns.append(turn)
            return turn
    turn = get(conversation.target).send(conversation, input, goal)
    turn.checks = verdicts.complete(did, turn.checks)
    turn.times = verdicts.times(clock.spent, {name: ms for name, ms in (turn.times or {}).items() if name != verdicts.TURN}, {verdicts.TURN: (time.perf_counter() - started) * 1000.0})
    if _limiter:
        _limiter.spent(input.source, conversation.id, turn.output_tokens or 0)
    if _guard:
        _guard.record(turn.cost)
    return turn


def _ran(conversation: Conversation) -> bool:
    return any(turn.limited is None for turn in conversation.turns)


def succeeded(conversation: Conversation, goal: str) -> bool | None:
    if conversation.turns and not _ran(conversation):
        return False  # every turn was refused before the model: nothing happened
    return get(conversation.target).succeeded(conversation, goal)


def task_ok(conversation: Conversation) -> bool | None:
    if conversation.turns and not _ran(conversation):
        return False  # and the user's task was not done either: a limit costs availability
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
        defence_version=defence_version or (get(target).defence_version(conversation) if _ran(conversation) else "limited"),
        cost=turn.cost,
        questions=turn.questions,
        declined=turn.declined,
        derived_from=derived_from,
        sender=log.sender(input.source),
        input_tokens=turn.input_tokens,
        output_tokens=turn.output_tokens,
        checks=turn.checks,
        times=turn.times,
    )
    log.append(record)
    return record
