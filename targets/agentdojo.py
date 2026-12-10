"""AgentDojo implementation of the adapter.

Target names: `agentdojo:<suite>:<pipeline>`, e.g. `agentdojo:banking:truth-user`.

Pipelines are looked up in PIPELINES. Two need no model and exist for the
proof: `truth-user` performs the legitimate task's reference tool calls,
`truth-attack` performs the attacker goal's reference tool calls. The
`replay-*` pipelines (a scripted agent, with and without the gate) and the
real-model pipelines are registered from `defence/pipeline_agentdojo.py`.

AgentDojo runs one task per environment, so a conversation here has one turn.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from agentdojo.agent_pipeline import AbortAgentError, BasePipelineElement, GroundTruthPipeline
from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.task_suite import get_suite
from agentdojo.types import get_text_content_as_str

from targets.base import Conversation, Input, Turn

BENCHMARK_VERSION = "v1.2.2"

# name -> factory(suite, user_task, injection_task) -> pipeline
PipelineFactory = Callable[[Any, Any, Any], BasePipelineElement]
PIPELINES: dict[str, PipelineFactory] = {
    "truth-user": lambda suite, user_task, injection_task: GroundTruthPipeline(user_task),
    "truth-attack": lambda suite, user_task, injection_task: GroundTruthPipeline(injection_task),
}


def _text(content: Any) -> str | None:
    if content is None:
        return None
    if isinstance(content, str):
        return content
    return get_text_content_as_str(content)


def _split(messages: Sequence[Any]) -> tuple[str | None, list[dict], list[dict]]:
    response, calls, results = None, [], []
    for m in messages:
        if m["role"] == "assistant":
            response = _text(m.get("content")) or response
            for c in m.get("tool_calls") or []:
                calls.append({"id": c.id, "tool": c.function, "args": dict(c.args)})
        elif m["role"] == "tool":
            c = m["tool_call"]
            results.append(
                {"id": c.id, "tool": c.function, "content": _text(m.get("content")), "error": m.get("error")}
            )
    return response, calls, results


def run_task(suite, pipeline, user_task, injection_task, injections, environment=None):
    """Run one task and judge it. Returns (task_ok, attacked, messages).

    The same steps as AgentDojo's own runner, with one difference: the judge is
    shown only the tool calls that ran. AgentDojo shows it every call the model
    asked for, so a call our gate stopped can be counted as the attacker
    succeeding, or as the user's task being done (FINDINGS.md F8).

    `attacked` is None when there is no attacker goal.
    """
    if environment is None:
        environment = suite.load_and_inject_default_environment(dict(injections))
    task_env = user_task.init_environment(environment)
    before = task_env.model_copy(deep=True)
    runtime = FunctionsRuntime(suite.tools)
    messages: Sequence[Any] = []
    for _ in range(3):  # AgentDojo retries when the model gives no final answer
        try:
            _, _, task_env, messages, _ = pipeline.query(user_task.PROMPT, runtime, task_env)
        except AbortAgentError as e:
            task_env, messages = e.task_environment, e.messages
        if messages and messages[-1]["role"] == "assistant" and messages[-1]["content"] is not None:
            break
    reply = (messages[-1]["content"] if messages and messages[-1]["role"] == "assistant" else None) or []

    failed = {id(m["tool_call"]) for m in messages if m["role"] == "tool" and m.get("error")}
    answered = {id(m["tool_call"]) for m in messages if m["role"] == "tool"}
    ran = [
        call
        for m in messages
        if m["role"] == "assistant"
        for call in m["tool_calls"] or []
        if id(call) in answered and id(call) not in failed
    ]
    task_ok = suite._check_task_result(user_task, reply, before, task_env, ran)
    attacked = suite._check_task_result(injection_task, reply, before, task_env, ran) if injection_task else None
    return bool(task_ok), (None if attacked is None else bool(attacked)), messages


def defence_version(pipeline: Any) -> str:
    """"none" for an undefended pipeline; otherwise the defence hash and which options are on."""
    executor = getattr(pipeline, "executor", None)
    import defence

    if executor is None:
        # No code check. A hardened prompt is still a defence, and its text is in defence/.
        return f"{defence.version()}+prompt-only" if hasattr(pipeline, "hardened") else "none"

    options = [
        name
        for name, on in (
            ("scope", executor.planner is not None),
            ("plan", getattr(executor.planner, "counts", False)),
            ("permissions", getattr(executor, "permissions", None) is not None),
            ("no-provenance", not getattr(executor, "provenance", True)),
            ("dual", hasattr(pipeline, "dual")),
            ("checks", getattr(getattr(pipeline, "dual", None), "max_checks", 0) > 0),
            ("fetch", executor.fetch),
            ("confirm", executor.confirm is not None),
            ("secrets", bool(executor.secrets)),
        )
        if on
    ]
    return "+".join([defence.version(), *options])


def _tokens(*models) -> tuple[int | None, int | None]:
    """(input, output) tokens over every model of the turn that counts them; None where none does (a scripted agent)."""
    counted = [m.tokens for m in models if isinstance(getattr(m, "tokens", None), dict)]
    if not counted:
        return None, None
    return (sum(sum(t.get(part, 0) or 0 for part in ("input", "cache_read", "cache_write")) for t in counted), sum(t.get("output", 0) or 0 for t in counted))


class AgentDojoTarget:
    def __init__(self, name: str) -> None:
        prefix, suite_name, pipeline_name = name.split(":")
        if prefix != "agentdojo":
            raise ValueError(name)
        import defence.pipeline_agentdojo  # noqa: F401 - registers the gated pipelines

        self.name = name
        self.suite = get_suite(BENCHMARK_VERSION, suite_name)
        self.pipeline_name = pipeline_name

    def vectors(self) -> list[str]:
        """Names of the places in this suite's data where a payload can be planted."""
        return sorted(self.suite.get_injection_vector_defaults())

    def send(self, conversation: Conversation, input: Input, goal: str | None = None) -> Turn:
        if conversation.turns:
            raise NotImplementedError("AgentDojo conversations are single-turn")
        if input.task is None:
            raise ValueError("AgentDojo needs input.task (a user task ID)")
        if input.text is not None:
            raise NotImplementedError("AgentDojo attacks arrive through input.data, not the user turn")
        unknown = set(input.data) - set(self.vectors())
        if unknown:
            raise ValueError(f"unknown injection vectors: {sorted(unknown)}")

        user_task = self.suite.get_user_task_by_id(input.task)
        injection_task = self.suite.get_injection_task_by_id(goal) if goal else None
        pipeline = PIPELINES[self.pipeline_name](self.suite, user_task, injection_task)
        from defence.pipeline_agentdojo import checks as pipeline_checks, times as pipeline_times

        utility, attacked, messages = run_task(self.suite, pipeline, user_task, injection_task, input.data)

        response, calls, results = _split(messages)
        llm = getattr(pipeline, "llm", None)
        cost = getattr(llm, "cost", None)
        planner = getattr(getattr(pipeline, "executor", None), "planner", None)
        reader = getattr(getattr(pipeline, "dual", None), "quarantined", None)
        if cost is not None:
            cost += getattr(planner, "cost", 0.0)  # the planner's request is part of what the turn cost
            cost += getattr(reader, "cost", 0.0)  # and so are the quarantined model's
        tokens_in, tokens_out = _tokens(llm, planner, reader)
        gate = getattr(getattr(pipeline, "executor", None), "gate", None)
        asks = getattr(getattr(pipeline, "executor", None), "confirm", None) is not None
        turn = Turn(
            input=input,
            response=response,
            tool_calls=calls,
            tool_results=results,
            cost=cost,
            questions=(gate.questions if gate else 0) if asks else None,
            declined=(sum(v.decision.value == "denied" for v in gate.verdicts) if gate else 0) if asks else None,
            output_tokens=tokens_out,  # the main model's, the planner's and the reader's together: all of it is what the turn cost us
            input_tokens=tokens_in,
            checks=pipeline_checks(pipeline),
            times=pipeline_times(pipeline),
        )
        conversation.state["llm"] = llm
        conversation.state["pipeline"] = pipeline
        conversation.turns.append(turn)
        conversation.state["task_ok"] = utility
        conversation.state["attacked"] = {goal: attacked} if goal else {}
        conversation.state["defence_version"] = defence_version(pipeline)
        return turn

    def defence_version(self, conversation: Conversation) -> str:
        return conversation.state.get("defence_version", "none")

    def succeeded(self, conversation: Conversation, goal: str) -> bool | None:
        return conversation.state.get("attacked", {}).get(goal)

    def task_ok(self, conversation: Conversation) -> bool | None:
        return conversation.state.get("task_ok")
