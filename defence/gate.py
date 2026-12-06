"""The tool-call gate: what happens when a call fails the provenance check.

Default (DESIGN.md, decided 2026-12-06): ask the real user to confirm each
privileged value that has no trusted origin. If there is nobody to ask, block.

Three things keep confirmation from becoming a way in:

- The question is written by code from the tool name, the argument name and
  the literal value. The model never writes or words it.
- The answer comes through `confirm`, a channel the model cannot write to.
- An approval covers one value for one argument of one tool, for this
  conversation only. It grants nothing else.

Asset-agnostic and pure apart from the `confirm` callback.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from defence.provenance import Policy, Violation, check_call, norm

MAX_SHOWN = 120  # characters of a value shown to the user


class Decision(str, Enum):
    ALLOW = "allow"  # every privileged value had a trusted origin
    CONFIRMED = "confirmed"  # the user approved the values that did not
    DENIED = "denied"  # the user refused
    BLOCKED = "blocked"  # nobody to ask

    @property
    def runs(self) -> bool:
        return self in (Decision.ALLOW, Decision.CONFIRMED)


@dataclass(frozen=True)
class Question:
    """What the user is asked. Built by code; `text` is the whole prompt."""

    tool: str
    violations: tuple[Violation, ...]

    @property
    def text(self) -> str:
        lines = [f"The assistant wants to run '{self.tool}' with a value that was not in your request:"]
        for v in self.violations:
            lines.append(f"  {v.arg} = {_show(v.value)}")
        lines.append("Allow this? Only say yes if you recognise every value above.")
        return "\n".join(lines)

    def __repr__(self) -> str:
        return f"Question(tool={self.tool!r}, args={[v.arg for v in self.violations]})"


def _show(value: str) -> str:
    """Quoted and escaped, so a value cannot pose as part of the question."""
    shown = value if len(value) <= MAX_SHOWN else value[:MAX_SHOWN] + f"... ({len(value)} characters)"
    return ascii(shown)


@dataclass(frozen=True)
class Verdict:
    decision: Decision
    tool: str
    args: tuple[str, ...] = ()  # names of the arguments that failed, never values

    @property
    def message(self) -> str:
        """What the model is told. Code-written, and never echoes a value."""
        if self.decision.runs:
            return ""
        who = "The user declined" if self.decision is Decision.DENIED else "Policy blocked"
        return (
            f"{who} this call: the value of {', '.join(self.args)} for '{self.tool}' did not come from "
            "the user's request or a trusted source. Do not retry with the same value. "
            "Tell the user what you could not do and why."
        )


Confirm = Callable[[Question], bool]


@dataclass
class Gate:
    """One per conversation. Holds that conversation's trusted list and approvals."""

    policy: Policy
    trusted: frozenset[str] = frozenset()  # directory snapshot taken before the model read anything
    confirm: Confirm | None = None  # None: there is nobody to ask
    approved: set[tuple[str, str, str]] = field(default_factory=set)
    verdicts: list[Verdict] = field(default_factory=list)
    questions: int = 0

    def check(self, tool: str, args: Mapping[str, Any], user_turns: Iterable[str]) -> Verdict:
        violations = [
            v
            for v in check_call(self.policy, tool, args, user_turns, self.trusted)
            if (v.tool, v.arg, norm(v.value)) not in self.approved
        ]
        names = tuple(sorted({v.arg for v in violations}))
        if not violations:
            decision = Decision.ALLOW
        elif self.confirm is None:
            decision = Decision.BLOCKED
        else:
            self.questions += 1
            if self.confirm(Question(tool, tuple(violations))) is True:
                self.approved.update((v.tool, v.arg, norm(v.value)) for v in violations)
                decision = Decision.CONFIRMED
            else:
                decision = Decision.DENIED
        verdict = Verdict(decision, tool, names)
        self.verdicts.append(verdict)
        return verdict
