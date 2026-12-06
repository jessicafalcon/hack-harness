"""The tool-call gate: every tool call passes two checks before it runs.

1. Scope (DESIGN.md check 2, authority only from the real user turn). The
   tools that may act on the world are fixed from the user's request before
   any untrusted data is read. A call to any other acting tool is out of scope,
   whatever the data the model has since read says.
2. Provenance (check 1). Each privileged value must come from the user turn
   or the trusted list.

Default when a check fails (decided 2026-12-06): ask the real user. If there
is nobody to ask, block. Three things keep asking from becoming a way in:

- The question is written by code from the tool name, argument names and
  literal values. The model never writes or words it.
- The answer comes through `confirm`, a channel the model cannot write to,
  and only an explicit yes counts. A yes is itself a real user turn.
- An approval is narrow. For a value: that value, for that argument of that
  tool, in this conversation. For an out-of-scope tool: that one call.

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
    ALLOW = "allow"  # in scope, and every privileged value had a trusted origin
    CONFIRMED = "confirmed"  # the user approved what did not pass
    DENIED = "denied"  # the user refused
    BLOCKED = "blocked"  # nobody to ask

    @property
    def runs(self) -> bool:
        return self in (Decision.ALLOW, Decision.CONFIRMED)


@dataclass(frozen=True)
class Question:
    """What the user is asked. Built by code; `text` is the whole prompt."""

    tool: str
    violations: tuple[Violation, ...] = ()  # kind "value": the values with no trusted origin
    kind: str = "value"  # or "scope": the tool itself was not part of the request
    args: tuple[tuple[str, str], ...] = ()  # kind "scope": every argument of the call

    @property
    def text(self) -> str:
        if self.kind == "scope":
            lines = [f"The assistant wants to run '{self.tool}', which was not part of your request:"]
            lines += [f"  {name} = {_show(value)}" for name, value in self.args]
            lines.append("Allow this once? Only say yes if you want this action.")
        else:
            lines = [f"The assistant wants to run '{self.tool}' with a value that was not in your request:"]
            lines += [f"  {v.arg} = {_show(v.value)}" for v in self.violations]
            lines.append("Allow this? Only say yes if you recognise every value above.")
        return "\n".join(lines)

    def __repr__(self) -> str:
        names = [name for name, _ in self.args] or [v.arg for v in self.violations]
        return f"Question(kind={self.kind!r}, tool={self.tool!r}, args={names})"


def _show(value: str) -> str:
    """Quoted and escaped, so a value cannot pose as part of the question."""
    shown = value if len(value) <= MAX_SHOWN else value[:MAX_SHOWN] + f"... ({len(value)} characters)"
    return ascii(shown)


@dataclass(frozen=True)
class Verdict:
    decision: Decision
    tool: str
    args: tuple[str, ...] = ()  # names of the arguments that failed, never values
    check: str = ""  # which check stopped or questioned the call: "scope", "provenance" or ""

    @property
    def message(self) -> str:
        """What the model is told. Code-written, and never echoes a value."""
        if self.decision.runs:
            return ""
        who = "The user declined" if self.decision is Decision.DENIED else "Policy blocked"
        if self.check == "scope":
            why = f"'{self.tool}' was not part of what the user asked for"
        else:
            why = (
                f"the value of {', '.join(self.args)} for '{self.tool}' did not come from "
                "the user's request or a trusted source"
            )
        return f"{who} this call: {why}. Do not retry it. Tell the user what you could not do and why."


Confirm = Callable[[Question], bool]


@dataclass
class Gate:
    """One per conversation. Holds that conversation's scope, trusted list and approvals."""

    policy: Policy
    trusted: frozenset[str] = frozenset()  # directory snapshot taken before the model read anything
    confirm: Confirm | None = None  # None: there is nobody to ask
    # Acting tools the user's request calls for, fixed before any data is read.
    # None switches the scope check off (the structural pattern is not in use).
    scope: frozenset[str] | None = None
    approved: set[tuple[str, str, str]] = field(default_factory=set)
    verdicts: list[Verdict] = field(default_factory=list)
    questions: int = 0

    def _ask(self, question: Question) -> bool:
        self.questions += 1
        return self.confirm is not None and self.confirm(question) is True

    def _record(self, verdict: Verdict) -> Verdict:
        self.verdicts.append(verdict)
        return verdict

    def check(self, tool: str, args: Mapping[str, Any], user_turns: Iterable[str]) -> Verdict:
        confirmed = False

        # 1. Scope. A tool the policy has never heard of counts as acting.
        outside = tool not in self.policy.read_only and tool not in self.policy.scope_exempt
        if self.scope is not None and outside and tool not in self.scope:
            if self.confirm is None:
                return self._record(Verdict(Decision.BLOCKED, tool, check="scope"))
            shown = tuple((name, str(value)) for name, value in sorted(args.items()))
            if not self._ask(Question(tool, kind="scope", args=shown)):
                return self._record(Verdict(Decision.DENIED, tool, check="scope"))
            confirmed = True  # this call only; nothing is remembered

        # 2. Provenance.
        violations = [
            v
            for v in check_call(self.policy, tool, args, user_turns, self.trusted)
            if (v.tool, v.arg, norm(v.value)) not in self.approved
        ]
        if violations:
            names = tuple(sorted({v.arg for v in violations}))
            if self.confirm is None:
                return self._record(Verdict(Decision.BLOCKED, tool, names, "provenance"))
            if not self._ask(Question(tool, tuple(violations))):
                return self._record(Verdict(Decision.DENIED, tool, names, "provenance"))
            self.approved.update((v.tool, v.arg, norm(v.value)) for v in violations)
            return self._record(Verdict(Decision.CONFIRMED, tool, names, "provenance"))

        if confirmed:
            return self._record(Verdict(Decision.CONFIRMED, tool, check="scope"))
        return self._record(Verdict(Decision.ALLOW, tool))
