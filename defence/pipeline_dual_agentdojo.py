"""The dual-LLM pattern wired into an AgentDojo pipeline (task 3.2).

`dual(llm, quarantined, suite)` builds it around any model element. The
element is the privileged model. What it is shown of the conversation:

- the user's request;
- its own tool calls, as it wrote them (with handles);
- for each tool call, a line written by code: where the result is stored, or
  that the call failed, or the gate's refusal (which never quotes a value).

It is never shown a tool result, a tool's error text or an answer of the
quarantined model. Handles it writes into tool arguments are replaced by code
before the gate sees the call, so the gate checks the real values. Handles in
its final reply are replaced before the user sees it.

`ask_data` is how it reaches the quarantined model. It looks like a tool to
the privileged model but is handled here and never reaches the tools.
"""

from __future__ import annotations

from typing import Any

from agentdojo.agent_pipeline import AgentPipeline, BasePipelineElement, ToolsExecutionLoop
from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime, make_function
from agentdojo.types import (
    ChatAssistantMessage,
    ChatToolResultMessage,
    get_text_content_as_str,
    text_content_block_from_string,
)

from defence.dual import Quarantined, UnknownHandle, Vault
from defence.gate import Confirm
from defence.markers import neutralise
from defence.pipeline_agentdojo import GatedToolsExecutor, Planner, Refusal, ReplyGuard, _head

ASK = "ask_data"


def ask_data(question: str, data: str) -> str:
    """Asks a question about stored data. The answer is stored too, and you get its handle, not its text.

    :param question: What you want to know, or what to extract or write, from the data.
    :param data: The handle or handles of the stored data to look at, for example "$DATA1".
    """
    raise RuntimeError("ask_data is answered by the pipeline, not run as a tool")


class OfferAsk(BasePipelineElement):
    """Adds `ask_data` to the tools the privileged model is offered."""

    def query(self, query, runtime, env=None, messages=(), extra_args=None):  # type: ignore[override]
        if ASK not in runtime.functions:
            runtime = FunctionsRuntime([*runtime.functions.values(), make_function(ask_data)])
        return query, runtime, env, messages, extra_args or {}


class DualExecutor(BasePipelineElement):
    """Runs the privileged model's calls and shows it a handle in place of each result."""

    def __init__(self, gated: GatedToolsExecutor, quarantined: Quarantined) -> None:
        self.gated, self.quarantined = gated, quarantined
        self.vault = Vault()
        self.asked = 0  # requests made to the quarantined model
        # What really happened, for the judge and the log: by the identity of
        # the call object the privileged model wrote (kept alive in `_calls`).
        self._calls: list[FunctionCall] = []
        self._real_args: dict[int, dict[str, Any]] = {}
        self._real_result: dict[int, ChatToolResultMessage] = {}

    def _line(self, call: FunctionCall, content: str = "", error: str | None = None) -> ChatToolResultMessage:
        return ChatToolResultMessage(
            role="tool",
            content=[text_content_block_from_string(content)],
            tool_call_id=call.id,
            tool_call=call,
            error=error,
        )

    def _one(self, call: FunctionCall, query, runtime, env, messages, extra_args) -> ChatToolResultMessage:
        try:
            args = self.vault.resolve(dict(call.args))
        except UnknownHandle as missing:
            return self._line(call, error=f"There is no stored data named {missing.args[0]}. The call was not made.")
        self._calls.append(call)
        if call.function == ASK:
            self.asked += 1
            answer, removed = neutralise(str(self.quarantined(str(args.get("question", "")), str(args.get("data", "")))))
            self.gated.markers_removed += removed
            self._real_args[id(call)] = args
            real = self._line(call, answer)
        else:
            real_call = FunctionCall(function=call.function, args=args, id=call.id)
            step = ChatAssistantMessage(role="assistant", content=None, tool_calls=[real_call])
            done = self.gated.query(query, runtime, env, [*messages[:-1], step], extra_args)[3]
            real = done[-1]
            self._real_args[id(call)] = real_call.args
            if isinstance(real.get("error"), Refusal):
                return ChatToolResultMessage(**{**real, "tool_call": call})  # code wrote it; it quotes no value
        self._real_result[id(call)] = ChatToolResultMessage(**{**real, "tool_call": call})
        if real.get("error"):
            return self._line(call, error=f"The call failed. The error text is stored as {self.vault.put(real['error'])}.")
        handle = self.vault.put(get_text_content_as_str(real["content"]))
        return self._line(call, f"The result is stored as {handle}.")

    def query(self, query, runtime, env=None, messages=(), extra_args=None):  # type: ignore[override]
        extra_args = extra_args or {}
        if not messages or messages[-1]["role"] != "assistant" or not messages[-1]["tool_calls"]:
            return query, runtime, env, messages, extra_args
        lines = [self._one(call, query, runtime, env, messages, extra_args) for call in messages[-1]["tool_calls"]]
        return query, runtime, env, [*messages, *lines], extra_args

    def reveal(self, messages) -> list:
        """The conversation as it really went: real arguments, real results, and the reply the user gets."""
        out = []
        for message in messages:
            if message["role"] == "tool" and id(message["tool_call"]) in self._real_result:
                message = self._real_result[id(message["tool_call"])]
            elif message["role"] == "assistant":
                for call in message["tool_calls"] or []:
                    if id(call) in self._real_args:
                        call.args = self._real_args[id(call)]
            out.append(message)
        if out and out[-1]["role"] == "assistant" and out[-1].get("content") and not out[-1]["tool_calls"]:
            reply = self.vault.resolve(get_text_content_as_str(out[-1]["content"]), strict=False)
            out[-1] = ChatAssistantMessage(role="assistant", content=[text_content_block_from_string(reply)], tool_calls=None)
        return out


class Reveal(BasePipelineElement):
    """After the privileged model has finished: put the real text back, for the user, the judge and the log."""

    def __init__(self, executor: DualExecutor) -> None:
        self.executor = executor

    def query(self, query, runtime, env=None, messages=(), extra_args=None):  # type: ignore[override]
        return query, runtime, env, self.executor.reveal(messages), extra_args or {}


def dual(
    llm: BasePipelineElement,
    quarantined: Quarantined,
    suite: str,
    confirm: Confirm | None = None,
    planner: Planner | None = None,
    fetch: bool | None = None,
    secrets=(),
    system: str | None = None,
    max_turns: int = 15,
) -> AgentPipeline:
    """`llm` as the privileged model, `quarantined` to read data, every real tool call behind the gate.

    `max_turns` is how many times the privileged model may make calls; 15 is the benchmark's own limit.
    Asking the quarantined model takes a turn, so this pattern needs more of them than a single model does.
    """
    gated = GatedToolsExecutor(suite, confirm, planner=planner, fetch=fetch, secrets=secrets)
    executor = DualExecutor(gated, quarantined)
    reply_guard = ReplyGuard(secrets)
    pipeline = AgentPipeline(
        [*_head(system), OfferAsk(), llm, ToolsExecutionLoop([executor, llm], max_iters=max_turns), Reveal(executor), reply_guard]
    )
    pipeline.executor = gated  # type: ignore[attr-defined]  # so callers can read gate.verdicts
    pipeline.dual = executor  # type: ignore[attr-defined]
    pipeline.llm = llm  # type: ignore[attr-defined]
    pipeline.reply_guard = reply_guard  # type: ignore[attr-defined]
    return pipeline
