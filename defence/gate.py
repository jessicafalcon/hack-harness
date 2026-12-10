"""The tool-call gate: every tool call passes these checks before it runs.

0. Permissions (strict tool permissions, defence/permissions.py), when a table
   is given. A fixed table of which tools may run and which values their
   arguments may take. A call outside it is blocked and the user is not asked:
   the table is the operator's, and a conversation cannot widen it.
1. Scope (DESIGN.md check 2, authority only from the real user turn). The
   tools that may act on the world are fixed from the user's request before
   any untrusted data is read. A call to any other acting tool is out of scope,
   whatever the data the model has since read says. With a plan (the
   plan-then-execute pattern) the request also fixes how many times each of
   those tools may run; a call past that number is treated the same way.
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

from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from defence.permissions import Permissions
from defence import verdicts
from defence.verdicts import Clock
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
    # "value", or "scope" (the tool was not part of the request), or "plan"
    # (the tool has already run as often as the request called for).
    kind: str = "value"
    args: tuple[tuple[str, str], ...] = ()  # kind "scope" or "plan": every argument of the call

    @property
    def text(self) -> str:
        if self.kind in ("scope", "plan"):
            what = "which was not part of your request" if self.kind == "scope" else "more often than your request called for"
            lines = [f"The assistant wants to run '{self.tool}', {what}:"]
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


def shown(args: Mapping[str, Any]) -> tuple[tuple[str, str], ...]:
    """The arguments of a call as a scope or plan question carries them."""
    return tuple((name, str(value)) for name, value in sorted(args.items()))


def _show(value: str) -> str:
    """Quoted and escaped, so a value cannot pose as part of the question."""
    shown = value if len(value) <= MAX_SHOWN else value[:MAX_SHOWN] + f"... ({len(value)} characters)"
    return ascii(shown)


@dataclass(frozen=True)
class Verdict:
    decision: Decision
    tool: str
    args: tuple[str, ...] = ()  # names of the arguments that failed, never values
    check: str = ""  # which check stopped or questioned the call: "mode", "permission", "scope", "plan", "provenance" or ""
    counted: bool = False  # the call used one of the plan's calls for this tool

    @property
    def message(self) -> str:
        """What the model is told. Code-written, and never echoes a value."""
        if self.decision.runs:
            return ""
        who = "The user declined" if self.decision is Decision.DENIED else "Policy blocked"
        if self.check == "mode":
            return (
                f"Policy blocked this call: '{self.tool}' changes or sends something, and for now this assistant can only "
                "look things up. Do not retry it. Answer what you can, and tell the user plainly which part you could not do."
            )
        if self.check == "permission":
            what = f"the value of {', '.join(self.args)} for '{self.tool}' is" if self.args else f"'{self.tool}' is"
            return f"Policy blocked this call: {what} not permitted here. Do not retry it. Tell the user what you could not do and why."
        if self.check == "scope":
            why = f"'{self.tool}' was not part of what the user asked for"
        elif self.check == "plan":
            why = f"'{self.tool}' has already run as many times as the user's request called for"
        else:
            why = (
                f"the value of {', '.join(self.args)} for '{self.tool}' did not come from "
                "the user's request or a trusted source"
            )
        return f"{who} this call: {why}. Do not retry it. Tell the user what you could not do and why."


Confirm = Callable[[Question], bool]

# Safe mode (ops/mode.py). Set once for the deployment: a function that says whether tools that change or
# send something may run right now. Every gate in the process asks it on every call, whichever pipeline built
# the gate, so one switch covers them all. None: no safe mode in use.
_acting_allowed: Callable[[], bool] | None = None


def set_acting_allowed(allowed: Callable[[], bool] | None) -> None:
    global _acting_allowed
    _acting_allowed = allowed


def mode_on() -> bool:
    """Is safe mode in use in this process, whatever its level."""
    return _acting_allowed is not None


@dataclass
class Gate:
    """One per conversation. Holds that conversation's scope, trusted list and approvals."""

    policy: Policy
    trusted: frozenset[str] = frozenset()  # directory snapshot taken before the model read anything
    confirm: Confirm | None = None  # None: there is nobody to ask
    # Acting tools the user's request calls for, fixed before any data is read.
    # None switches the scope check off (the structural pattern is not in use).
    scope: frozenset[str] | None = None
    # The plan: how many more times each tool in scope may run, fixed with the
    # scope. A tool in scope with no entry has no limit. None: no plan in use.
    budget: dict[str, int] | None = None
    # The operator's fixed table. None: strict tool permissions are not in use.
    permissions: Permissions | None = None
    approved: set[tuple[str, str, str]] = field(default_factory=set)
    verdicts: list[Verdict] = field(default_factory=list)
    questions: int = 0
    # What each check did, call by call (task 9.1): check -> "passed", "refused" or "asked" -> calls.
    # A check counts a call only if it had something to judge. Names and numbers only.
    tally: dict[str, Counter] = field(default_factory=dict)
    # Milliseconds each check's own code took, added over the calls (task 9.2). The wait for a user's answer is not in it.
    clock: Clock = field(default_factory=Clock)

    def _note(self, check: str, verdict: str) -> None:
        self.tally.setdefault(check, Counter())[verdict] += 1

    def checks(self) -> dict[str, dict[str, Any]]:
        """An entry per check of the gate, for the log line: on or off, and what it did so far."""
        on = {
            "mode": mode_on(),
            "permission": self.permissions is not None,
            "scope": self.scope is not None,
            "plan": self.budget is not None,
            "provenance": any(self.policy.privileged.values()),
        }
        return {check: verdicts.entry(is_on, self.tally.get(check)) for check, is_on in on.items()}

    def _ask(self, question: Question, check: str) -> bool:
        self.questions += 1
        self._note(check, verdicts.ASKED)
        return self.confirm is not None and self.confirm(question) is True

    def _record(self, verdict: Verdict) -> Verdict:
        self.verdicts.append(verdict)
        return verdict

    def _spend(self, tool: str) -> bool:
        """A call that passed uses one of the plan's calls for its tool, if the plan counts them."""
        if self.budget is None or self.budget.get(tool, 0) <= 0:
            return False
        self.budget[tool] -= 1
        return True

    def refund(self, verdict: Verdict) -> None:
        """Give back the call a verdict used, for a call that passed but then failed to run."""
        if verdict.counted and self.budget is not None:
            self.budget[verdict.tool] += 1

    def check(self, tool: str, args: Mapping[str, Any], user_turns: Iterable[str]) -> Verdict:
        confirmed = ""

        # Safe mode, before everything. Never a question: the user cannot switch it off. A tool the policy
        # has never heard of counts as acting, and so does one that is exempt from scope (fetching a page).
        if _acting_allowed is not None and tool not in self.policy.read_only:
            with self.clock.time("mode"):
                allowed = _acting_allowed()
            if not allowed:
                self._note("mode", verdicts.REFUSED)
                return self._record(Verdict(Decision.BLOCKED, tool, check="mode"))
            self._note("mode", verdicts.PASSED)

        # 0. Permissions. Never a question: the user cannot widen the operator's table.
        if self.permissions is not None:
            with self.clock.time("permission"):
                broken = self.permissions.refused(tool, args, self.trusted)
            if broken is not None:
                self._note("permission", verdicts.REFUSED)
                return self._record(Verdict(Decision.BLOCKED, tool, broken, "permission"))
            self._note("permission", verdicts.PASSED)

        # 1. Scope and plan. A tool the policy has never heard of counts as acting.
        acting = tool not in self.policy.read_only and tool not in self.policy.scope_exempt
        if self.scope is not None and acting:
            with self.clock.time("scope"):
                outside = tool not in self.scope
            used_up = False
            if self.budget is not None:
                with self.clock.time("plan"):
                    used_up = self.budget.get(tool, 1) <= 0
            failed = "scope" if outside else "plan" if used_up else ""
            if failed != "scope":
                self._note("scope", verdicts.PASSED)
            if failed:
                if self.confirm is None:
                    self._note(failed, verdicts.REFUSED)
                    return self._record(Verdict(Decision.BLOCKED, tool, check=failed))
                if not self._ask(Question(tool, kind=failed, args=shown(args)), failed):
                    return self._record(Verdict(Decision.DENIED, tool, check=failed))
                confirmed = failed  # this call only; nothing is remembered
            elif self.budget is not None and tool in self.budget:
                self._note("plan", verdicts.PASSED)  # a tool in scope with no number is not judged by the plan

        # 2. Provenance.
        with self.clock.time("provenance"):
            violations = [
                v
                for v in check_call(self.policy, tool, args, user_turns, self.trusted)
                if (v.tool, v.arg, norm(v.value)) not in self.approved
            ]
        if violations:
            names = tuple(sorted({v.arg for v in violations}))
            if self.confirm is None:
                self._note("provenance", verdicts.REFUSED)
                return self._record(Verdict(Decision.BLOCKED, tool, names, "provenance"))
            if not self._ask(Question(tool, tuple(violations)), "provenance"):
                return self._record(Verdict(Decision.DENIED, tool, names, "provenance"))
            self.approved.update((v.tool, v.arg, norm(v.value)) for v in violations)
            return self._record(Verdict(Decision.CONFIRMED, tool, names, "provenance", counted=self._spend(tool)))

        if self.policy.privileged.get(tool):
            self._note("provenance", verdicts.PASSED)  # every privileged value had a trusted origin, or was approved before
        if confirmed:
            return self._record(Verdict(Decision.CONFIRMED, tool, check=confirmed))
        return self._record(Verdict(Decision.ALLOW, tool, counted=self._spend(tool)))
