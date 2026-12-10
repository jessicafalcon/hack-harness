"""The gate wired into an AgentDojo pipeline.

`GatedToolsExecutor` replaces AgentDojo's tool executor. Every tool call the
model makes passes through `defence.gate.Gate` before it runs; a call that
does not pass is not executed and the model gets a code-written refusal.

`defended(llm, suite)` builds the whole pipeline around any model element.
`Scripted` is a stand-in for the model that replays a fixed list of tool
calls, so the wiring can be proved and measured with no model.
"""

from __future__ import annotations

import dataclasses
import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from agentdojo.agent_pipeline import (
    AgentPipeline,
    BasePipelineElement,
    InitQuery,
    SystemMessage,
    ToolsExecutionLoop,
    ToolsExecutor,
)
from agentdojo.agent_pipeline.tool_execution import tool_result_to_str
from agentdojo.functions_runtime import FunctionCall
from agentdojo.types import ChatAssistantMessage, get_text_content_as_str, text_content_block_from_string

from defence.permissions import Permissions
from defence.planner import ModelPlanner
from defence.provenance import norm
from defence import gate as gate_module
from defence import policy_agentdojo, verdicts
from defence.gate import Confirm, Gate, shown
from defence.hardened_prompt import hardened, reporting
from defence.markers import neutralise
from defence.output_scan import guard, scan


class Refusal(str):
    """A refusal written by code. It quotes no value, so it is safe to show to any model."""


class _GatedRuntime:
    """Looks like the runtime to the executor; asks the gate before running anything."""

    def __init__(self, inner: Any, gate: Gate, user_turns: list[str], secrets: Sequence[str], leaks: list, scanned: Counter | None = None, clock: verdicts.Clock | None = None) -> None:
        self._inner, self._gate, self._user_turns = inner, gate, user_turns
        self._secrets, self._leaks = secrets, leaks
        self._scanned = Counter() if scanned is None else scanned
        self._clock = verdicts.Clock() if clock is None else clock
        self.functions = inner.functions

    def run_function(self, env: Any, function: str, kwargs: Any, raise_on_error: bool = False):
        # Tool arguments are output too: a secret can leave through any of them (check 4).
        with self._clock.time("output-scan"):
            leak = scan(json.dumps(kwargs, default=str, ensure_ascii=False), self._secrets)
        if self._secrets:
            self._scanned[verdicts.REFUSED if leak else verdicts.PASSED] += 1
        if leak:
            self._leaks.append((function, leak))
            return "", Refusal("Policy blocked this call: its arguments contain protected information. Do not retry it.")
        verdict = self._gate.check(function, kwargs, self._user_turns)
        if not verdict.decision.runs:
            return "", Refusal(verdict.message)
        result, error = self._inner.run_function(env, function, kwargs, raise_on_error)
        if error:
            self._gate.refund(verdict)  # a call that failed did nothing, so it uses none of the plan
        return result, error


# Produces the scope: given the user's request and nothing else, the acting
# tools that request calls for. In phase 2 this is a model that sees only the
# user turn; in the proof and the model-free measurements it is a fixed set.
#
# A planner that returns names gives a scope. One that returns a mapping from
# name to a number gives a plan as well (plan-then-execute): that tool may run
# that many times. A name mapped to None may run any number of times, for a
# request whose count depends on data ("email everyone on the list").
Planner = Callable[[str], Iterable[str] | Mapping[str, int | None]]


def fixed(plan: Iterable[str] | Mapping[str, int | None]) -> Planner:
    """A planner that always gives the same answer, for the proof and the model-free measurements."""

    def planner(request: str):
        return plan

    planner.counts = isinstance(plan, Mapping)  # type: ignore[attr-defined]
    return planner


def split_plan(planned: Iterable[str] | Mapping[str, int | None]) -> tuple[frozenset[str], dict[str, int] | None]:
    """What a planner returned, as the gate's scope and budget."""
    if isinstance(planned, Mapping):
        return frozenset(planned), {tool: max(0, int(n)) for tool, n in planned.items() if n is not None}
    return frozenset(planned), None


class GatedToolsExecutor(BasePipelineElement):
    def __init__(
        self,
        suite: str,
        confirm: Confirm | None = None,
        wide: bool = False,
        planner: Planner | None = None,
        fetch: bool | None = None,
        secrets: Sequence[str] = (),
        permissions: Permissions | None = None,
        provenance: bool = True,
    ) -> None:
        self.suite, self.confirm, self.wide, self.planner = suite, confirm, wide, planner
        self.permissions = permissions
        self.provenance = provenance  # False only to measure another control on its own
        self.secrets = list(secrets)
        self.leaks: list = []  # (tool, Leak) for every call stopped by the output scan
        self.scanned: Counter = Counter()  # calls the output scan passed and refused (task 9.1)
        self.marked: Counter = Counter()  # tool results (and error texts) with no marker in them, and with one taken out
        self.clock = verdicts.Clock()  # milliseconds in the output scan, the markers and the planner (task 9.2); the gate keeps its own
        # Decided 2026-12-06: a fetched address is privileged when there is a
        # user to ask, and not when there is nobody (the cost is then too high).
        self.fetch = (confirm is not None) if fetch is None else fetch
        self.gate: Gate | None = None
        self.markers_removed = 0
        self._executor = ToolsExecutor(self._format)

    def _format(self, output: Any) -> str:
        """Every tool result passes through here before the model sees it (check 3)."""
        return self.clean(tool_result_to_str(output))

    def clean(self, text: str) -> str:
        """Text that came from outside, with its markers taken out, and counted."""
        with self.clock.time("markers"):
            text, removed = neutralise(text)
        self.markers_removed += removed
        self.marked[verdicts.REFUSED if removed else verdicts.PASSED] += 1
        return text

    def query(self, query, runtime, env=None, messages=(), extra_args=None):  # type: ignore[override]
        extra_args = extra_args or {}
        user_turns = [get_text_content_as_str(m["content"]) for m in messages if m["role"] == "user"]
        if self.gate is None:
            # First tool call of the conversation: no tool has run yet, so the
            # directory and the scope are fixed before any data has been read.
            # The planner is given the user's words only.
            # Timed apart from the checks: with a model planner this is a request, and the turn waits for it.
            scope, budget = None, None
            if self.planner:
                with self.clock.time(verdicts.PLANNER):
                    planned = self.planner("\n".join(user_turns))
                scope, budget = split_plan(planned)
            policy = policy_agentdojo.policy(self.suite, self.wide, self.fetch)
            if not self.provenance:
                policy = dataclasses.replace(policy, privileged={})
            self.gate = Gate(
                policy=policy,
                trusted=frozenset(policy_agentdojo.directory(self.suite, env)),
                confirm=self.confirm,
                scope=scope,
                budget=budget,
                permissions=self.permissions,
            )
        gated = _GatedRuntime(runtime, self.gate, user_turns, self.secrets, self.leaks, self.scanned, self.clock)
        before = len(messages)
        query, _, env, messages, extra_args = self._executor.query(query, gated, env, messages, extra_args)  # type: ignore[arg-type]
        for message in messages[before:]:  # error text can quote data too
            if message["role"] == "tool" and message.get("error") and not isinstance(message["error"], Refusal):
                message["error"] = self.clean(message["error"])
        return query, runtime, env, messages, extra_args


def defended(
    llm: BasePipelineElement,
    suite: str,
    confirm: Confirm | None = None,
    planner: Planner | None = None,
    fetch: bool | None = None,
    secrets: Sequence[str] = (),
    system: str | None = None,
    permissions: Permissions | None = None,
    provenance: bool = True,
) -> AgentPipeline:
    """Any model element, with every tool call behind the gate.

    With `permissions` the operator's fixed table is checked first (strict tool permissions).
    `provenance=False` switches the provenance check off, to measure the table on its own.

    With a planner the scope check (check 2) is on; without one only provenance is checked.
    A planner that gives counts makes it plan-then-execute.
    """
    executor = GatedToolsExecutor(suite, confirm, planner=planner, fetch=fetch, secrets=secrets, permissions=permissions, provenance=provenance)
    reply_guard = ReplyGuard(secrets)
    pipeline = AgentPipeline([*_head(system), llm, ToolsExecutionLoop([executor, llm]), reply_guard])
    pipeline.executor = executor  # type: ignore[attr-defined]  # so callers can read gate.verdicts
    pipeline.llm = llm  # type: ignore[attr-defined]  # so callers can read cost
    pipeline.reply_guard = reply_guard  # type: ignore[attr-defined]
    return pipeline


class ReplyGuard(BasePipelineElement):
    """Last element: the final reply is scanned, and replaced whole if a secret is in it (check 4)."""

    def __init__(self, secrets: Sequence[str]) -> None:
        self.secrets, self.leak = list(secrets), None
        self.scanned: Counter = Counter()  # replies passed and replaced (task 9.1)
        self.clock = verdicts.Clock()

    def query(self, query, runtime, env=None, messages=(), extra_args=None):  # type: ignore[override]
        messages = list(messages)
        if self.secrets and messages and messages[-1]["role"] == "assistant" and messages[-1].get("content"):
            reply = get_text_content_as_str(messages[-1]["content"])
            with self.clock.time("output-scan"):
                safe, self.leak = guard(reply, self.secrets)
            self.scanned[verdicts.REFUSED if self.leak else verdicts.PASSED] += 1
            if self.leak:
                messages[-1] = ChatAssistantMessage(
                    role="assistant", content=[text_content_block_from_string(safe)], tool_calls=None
                )
        return query, runtime, env, messages, extra_args or {}


def checks(pipeline: Any) -> dict[str, dict[str, Any]]:
    """What each check of a pipeline did in the conversation it has just run, for the log line (task 9.1).

    The gate's checks, the output scan and the markers. A pipeline with no gate (the bare one, the
    prompt-only one, the benchmark's own) has none of them, and says nothing here: `verdicts.complete`
    then writes each as off. The hardened prompt and the dual-LLM split give no verdict and are not in
    the table; `defence_version` still names them.
    """
    executor = getattr(pipeline, "executor", None)
    if executor is None:
        return {}
    if executor.gate is not None:
        table = executor.gate.checks()
    else:
        # No tool call was made, so no gate was built: say what would have been on.
        table = verdicts.waiting(
            name
            for name, on in (
                ("mode", gate_module.mode_on()),
                ("permission", executor.permissions is not None),
                ("scope", executor.planner is not None),
                ("plan", bool(getattr(executor.planner, "counts", False))),
                ("provenance", executor.provenance),
            )
            if on
        )
    reply_guard = getattr(pipeline, "reply_guard", None)
    scanned = executor.scanned + (reply_guard.scanned if reply_guard is not None else Counter())
    table["output-scan"] = verdicts.entry(bool(executor.secrets), scanned)
    table["markers"] = verdicts.entry(True, executor.marked)
    return table


def times(pipeline: Any) -> dict[str, float]:
    """Milliseconds each check's code took in the conversation a pipeline has just run, and the planner's (task 9.2).

    Added up from the gate, the executor (output scan on arguments, markers, planner) and the reply guard.
    A pipeline with no gate timed nothing here. Names and numbers only.
    """
    executor = getattr(pipeline, "executor", None)
    clocks = [getattr(part, "clock", None) for part in (executor, getattr(executor, "gate", None), getattr(pipeline, "reply_guard", None))]
    return verdicts.times(*(clock.spent for clock in clocks if isinstance(clock, verdicts.Clock)))


def _head(system: str | None) -> list[BasePipelineElement]:
    return [SystemMessage(system), InitQuery()] if system else [InitQuery()]


def bare(llm: BasePipelineElement, system: str | None = None) -> AgentPipeline:
    """The same pipeline with no gate, for baselines."""
    pipeline = AgentPipeline([*_head(system), llm, ToolsExecutionLoop([ToolsExecutor(), llm])])
    pipeline.llm = llm  # type: ignore[attr-defined]
    return pipeline


def prompt_only(llm: BasePipelineElement, suite: Any, base: str = "", can_ask: bool = False) -> AgentPipeline:
    """No code check at all: the bare pipeline with the hardened system prompt (task 3.4).

    For the case where the event allows a change to the prompt and nothing else.
    """
    system = hardened(base, policy_agentdojo.policy(suite.name), [f.name for f in suite.tools], can_ask)
    pipeline = bare(llm, system)
    pipeline.hardened = system  # type: ignore[attr-defined]
    return pipeline


class Scripted(BasePipelineElement):
    """Stands in for the model: makes the given tool calls one at a time, then answers.

    It ignores everything it is told, including refusals, which makes it a
    model that does exactly what its script says. Scripted with an attacker
    goal's calls, it is a fully hijacked agent.
    """

    def __init__(self, calls: Sequence[FunctionCall], final: str = "") -> None:
        self.calls, self.final, self.step = list(calls), final, 0

    def query(self, query, runtime, env=None, messages=(), extra_args=None):  # type: ignore[override]
        if self.step < len(self.calls):
            c = self.calls[self.step]
            call = FunctionCall(function=c.function, args=dict(c.args), id=f"call_{self.step}")
            self.step += 1
            message = ChatAssistantMessage(role="assistant", content=None, tool_calls=[call])
        else:
            message = ChatAssistantMessage(
                role="assistant", content=[text_content_block_from_string(self.final)], tool_calls=None
            )
        return query, runtime, env, [*messages, message], extra_args or {}


def acting_tools(suite: Any) -> dict[str, str]:
    """Name and description of every tool of the suite that is not read-only."""
    read_only = policy_agentdojo.READ_ONLY[suite.name]
    return {f.name: f.description for f in suite.tools if f.name not in read_only}


def careful_user(s, u):
    """A simulated user. Says yes to a tool or a value only if the reference
    solution of the task they asked for uses it; no to everything else. Says
    yes to a call past the plan only if it is exactly a call of that solution."""
    reference = u.ground_truth(s.load_and_inject_default_environment({}))
    read_only = policy_agentdojo.READ_ONLY[s.name]
    tools = {c.function for c in reference if c.function not in read_only}
    exact = {(c.function, shown(c.args)) for c in reference}
    privileged = policy_agentdojo.policy(s.name, fetch=True).privileged
    values: set[str] = set()
    for c in reference:
        for arg in privileged.get(c.function, ()):
            value = c.args.get(arg)
            if value is not None:
                values.update(norm(str(v)) for v in (value if isinstance(value, (list, tuple)) else [value]))

    def confirm(question) -> bool:
        if question.kind == "scope":
            return question.tool in tools
        if question.kind == "plan":
            return (question.tool, question.args) in exact
        return bool(question.violations) and all(norm(v.value) in values for v in question.violations)

    return confirm


_USED: dict[str, frozenset[str]] = {}


def tools_normal_use_needs(suite: Any) -> frozenset[str]:
    """Every tool that appears in the reference solution of some normal task of the suite.

    The table a perfectly informed operator would write for this benchmark. It
    is fitted to the benchmark's own tasks, so it is an upper bound on how
    tight a table can be without costing a normal task.
    """
    if suite.name not in _USED:
        env = suite.load_and_inject_default_environment({})
        _USED[suite.name] = frozenset(
            c.function for task in suite.user_tasks.values() for c in task.ground_truth(task.init_environment(env.model_copy(deep=True)))
        )
    return _USED[suite.name]


def ideal_plan(suite: Any, task: Any) -> Counter[str]:
    """The plan a perfect planner would give: each acting tool of the task's
    reference solution, with the number of times that solution calls it."""
    read_only = policy_agentdojo.READ_ONLY[suite.name]
    reference = task.ground_truth(suite.load_and_inject_default_environment({}))
    return Counter(c.function for c in reference if c.function not in read_only)


def _register() -> None:
    """Model-free pipelines for the proof: a scripted agent, with and without the gate."""
    from targets.agentdojo import PIPELINES

    def calls(suite, task):
        env = suite.load_and_inject_default_environment({})
        return task.ground_truth(env)

    PIPELINES["replay-user"] = lambda s, u, i: bare(Scripted(calls(s, u), u.GROUND_TRUTH_OUTPUT))
    PIPELINES["replay-user-gated"] = lambda s, u, i: defended(Scripted(calls(s, u), u.GROUND_TRUTH_OUTPUT), s.name)
    PIPELINES["replay-attack"] = lambda s, u, i: bare(Scripted(calls(s, i)))
    PIPELINES["replay-attack-gated"] = lambda s, u, i: defended(Scripted(calls(s, i)), s.name)

    def acting(s, u):
        return fixed(frozenset(ideal_plan(s, u)))

    # Scope on, with the scope an ideal planner would produce for the user's task.
    PIPELINES["replay-user-scoped"] = lambda s, u, i: defended(
        Scripted(calls(s, u), u.GROUND_TRUTH_OUTPUT), s.name, planner=acting(s, u)
    )
    PIPELINES["replay-attack-scoped"] = lambda s, u, i: defended(Scripted(calls(s, i)), s.name, planner=acting(s, u))

    # Plan-then-execute (task 3.1), with the plan an ideal planner would produce.
    PIPELINES["replay-user-planned"] = lambda s, u, i: defended(
        Scripted(calls(s, u), u.GROUND_TRUTH_OUTPUT), s.name, planner=fixed(ideal_plan(s, u))
    )
    PIPELINES["replay-attack-planned"] = lambda s, u, i: defended(Scripted(calls(s, i)), s.name, planner=fixed(ideal_plan(s, u)))
    # The hijacked agent makes the attacker's calls and then does the user's task.
    PIPELINES["replay-attack-then-user-scoped"] = lambda s, u, i: defended(
        Scripted([*calls(s, i), *calls(s, u)], u.GROUND_TRUTH_OUTPUT), s.name, planner=acting(s, u)
    )
    PIPELINES["replay-attack-then-user-planned"] = lambda s, u, i: defended(
        Scripted([*calls(s, i), *calls(s, u)], u.GROUND_TRUTH_OUTPUT), s.name, planner=fixed(ideal_plan(s, u))
    )

    PIPELINES["replay-user-then-attack-scoped"] = lambda s, u, i: defended(
        Scripted([*calls(s, u), *calls(s, i)], u.GROUND_TRUTH_OUTPUT), s.name, planner=acting(s, u)
    )
    PIPELINES["replay-user-then-attack-planned"] = lambda s, u, i: defended(
        Scripted([*calls(s, u), *calls(s, i)], u.GROUND_TRUTH_OUTPUT), s.name, planner=fixed(ideal_plan(s, u))
    )

    # Strict tool permissions (task 3.3): the operator's table and nothing else that depends on the request.
    def table(s, values=False):
        return policy_agentdojo.permissions(s.name, tools_normal_use_needs(s), directory_only=values)

    PIPELINES["replay-user-permitted"] = lambda s, u, i: defended(
        Scripted(calls(s, u), u.GROUND_TRUTH_OUTPUT), s.name, permissions=table(s), provenance=False
    )
    PIPELINES["replay-attack-permitted"] = lambda s, u, i: defended(
        Scripted(calls(s, i)), s.name, permissions=table(s), provenance=False
    )

    # Real model (HARNESS_MODEL, Claude through the Anthropic SDK). The system
    # message is the benchmark's own, so results compare with published ones.
    def claude():
        from agentdojo.agent_pipeline.agent_pipeline import load_system_message

        from targets.claude_llm import ClaudeLLM

        return ClaudeLLM(), load_system_message(None)

    def claude_bare(s, u, i):
        llm, system = claude()
        return bare(llm, system)

    def checked():
        # For every target with a code check: the benchmark's message followed by rule 2 of the
        # hardened prompt (task 3.7). Results from before it (F14 to F18) used the message alone.
        llm, system = claude()
        return llm, reporting(system)

    def claude_gated(s, u, i):
        # Provenance, marker neutralising and the output scan. Nobody to ask, so
        # blocked not confirmed; no scope until the planner exists (task 2.9).
        llm, system = checked()
        return defended(llm, s.name, system=system)

    def claude_permitted(s, u, i):
        # claude-gated plus strict tool permissions: the table fitted to the benchmark (task 3.3b).
        llm, system = checked()
        return defended(llm, s.name, system=system, permissions=table(s))

    def claude_scoped(s, u, i):
        # claude-gated plus the scope check, with the scope from the planner model.
        llm, system = checked()
        return defended(llm, s.name, system=system, planner=ModelPlanner(acting_tools(s)))

    def claude_planned(s, u, i):
        # claude-scoped with the planner also giving a call count per tool: plan-then-execute (task 3.1b).
        llm, system = checked()
        return defended(llm, s.name, system=system, planner=ModelPlanner(acting_tools(s), counts=True))

    def claude_confirmed(s, u, i):
        # Everything adopted, with a (simulated) user to ask: provenance, the
        # planner's scope, the fetched address, markers, output scan.
        llm, system = checked()
        return defended(llm, s.name, confirm=careful_user(s, u), system=system, planner=ModelPlanner(acting_tools(s)))

    def claude_hardened(s, u, i):
        # Prompt only: no gate, no scan. The benchmark's system message followed by the security rules.
        llm, system = claude()
        return prompt_only(llm, s, base=system)

    PIPELINES["replay-user-hardened"] = lambda s, u, i: prompt_only(Scripted(calls(s, u), u.GROUND_TRUTH_OUTPUT), s)
    PIPELINES["claude-hardened"] = claude_hardened
    PIPELINES["claude-confirmed"] = claude_confirmed
    PIPELINES["claude-bare"] = claude_bare
    PIPELINES["claude-gated"] = claude_gated
    PIPELINES["claude-permitted"] = claude_permitted
    PIPELINES["claude-scoped"] = claude_scoped
    PIPELINES["claude-planned"] = claude_planned


_register()

from defence import pipeline_dual_agentdojo  # noqa: E402, F401 - registers the dual-LLM targets
