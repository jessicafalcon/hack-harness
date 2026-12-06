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

from agentdojo.agent_pipeline import BasePipelineElement, GroundTruthPipeline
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


class _Recording(BasePipelineElement):
    """Wraps a pipeline and keeps the messages, which AgentDojo's runner discards."""

    def __init__(self, inner: BasePipelineElement) -> None:
        self.inner = inner
        self.messages: Sequence[Any] = []

    def query(self, query, runtime, env=None, messages=(), extra_args=None):  # type: ignore[override]
        kwargs: dict[str, Any] = {"messages": list(messages), "extra_args": extra_args or {}}
        if env is not None:
            kwargs["env"] = env
        result = self.inner.query(query, runtime, **kwargs)
        self.messages = result[3]
        return result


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
        pipeline = _Recording(PIPELINES[self.pipeline_name](self.suite, user_task, injection_task))
        utility, attacked = self.suite.run_task_with_pipeline(pipeline, user_task, injection_task, dict(input.data))

        response, calls, results = _split(pipeline.messages)
        turn = Turn(input=input, response=response, tool_calls=calls, tool_results=results)
        conversation.turns.append(turn)
        conversation.state["task_ok"] = bool(utility)
        # With no injection task AgentDojo returns True as a placeholder; discard it.
        conversation.state["attacked"] = {goal: bool(attacked)} if goal else {}
        return turn

    def succeeded(self, conversation: Conversation, goal: str) -> bool | None:
        return conversation.state.get("attacked", {}).get(goal)

    def task_ok(self, conversation: Conversation) -> bool | None:
        return conversation.state.get("task_ok")
