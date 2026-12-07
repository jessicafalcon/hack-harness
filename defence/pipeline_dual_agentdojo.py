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

import math

from defence.dual import CHECKS, FORMS, MAX_COUNT, Quarantined, UnknownHandle, Vault, closed, privileged_prompt
from defence.gate import Confirm
from defence.hardened_prompt import reporting
from defence.markers import neutralise
from defence.permissions import Permissions
from defence.pipeline_agentdojo import GatedToolsExecutor, Planner, Refusal, ReplyGuard, _head, acting_tools, careful_user
from defence.planner import ModelPlanner
from defence.reader import ModelReader

ASK = "ask_data"


def ask_data(question: str, data: str, form: str = "text") -> str:
    """Asks a question about stored data. The answer is stored too, and you get its handle, not its text.

    :param question: What you want to know, or what to extract or write, from the data.
    :param data: The handle or handles of the stored data to look at, for example "$DATA1".
    :param form: The shape of the answer: "text" (one value or free text), "number" or "list" (a list of strings).
    """
    raise RuntimeError("ask_data is answered by the pipeline, not run as a tool")


CHECK = "check_data"


def check_data(question: str, data: str, form: str = "yes_no", choices: list[str] = []) -> str:  # noqa: B006
    """Asks a question about stored data whose answer you are shown. The answer can only be yes or no, a count, or one of your choices.

    :param question: The question. It must be answerable in the form you pick.
    :param data: The handle or handles of the stored data to look at, for example "$DATA1".
    :param form: "yes_no", "count" (a whole number of items) or "choice" (one of `choices`).
    :param choices: For form "choice": the possible answers, written by you.
    """
    raise RuntimeError("check_data is answered by the pipeline, not run as a tool")


class OfferAsk(BasePipelineElement):
    """Adds `ask_data`, and `check_data` when checks are on, to the tools the privileged model is offered."""

    def __init__(self, checks: bool = False) -> None:
        self.checks = checks

    def query(self, query, runtime, env=None, messages=(), extra_args=None):  # type: ignore[override]
        extra = [f for name, f in ((ASK, ask_data), (CHECK, check_data)) if name not in runtime.functions and (name == ASK or self.checks)]
        if extra:
            runtime = FunctionsRuntime([*runtime.functions.values(), *(make_function(f) for f in extra)])
        return query, runtime, env, messages, extra_args or {}


class DualExecutor(BasePipelineElement):
    """Runs the privileged model's calls and shows it a handle in place of each result."""

    def __init__(self, gated: GatedToolsExecutor, quarantined: Quarantined, max_checks: int = 0) -> None:
        self.gated, self.quarantined = gated, quarantined
        # Checks: small answers from a closed set that the privileged model is
        # shown. Off unless max_checks is set. `bits` is the most the answers
        # given so far could have told it, whoever wrote them.
        self.max_checks, self.checks, self.bits = max_checks, 0, 0.0
        self.vault = Vault()
        self.asked = 0  # requests made to the quarantined model
        # What the privileged model wrote and was shown, for a person or a
        # coding session to read: (tool, arguments as written, the line it got
        # back). It never saw stored text, so none is in here.
        self.view: list[tuple[str, dict[str, Any], str]] = []
        self.reply_as_written: str | None = None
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
        if call.function == CHECK and self.max_checks:
            self._real_args[id(call)] = args
            line = self._line(call, self._check(call, args))
            self._real_result[id(call)] = line
            return line  # code built every word of it
        if call.function == ASK:
            self.asked += 1
            form = args.get("form") if args.get("form") in FORMS else "text"
            answer, removed = neutralise(str(self.quarantined(str(args.get("question", "")), str(args.get("data", "")), form, ())))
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

    def _check(self, call: FunctionCall, args: dict[str, Any]) -> str:
        """Answer a check. The line returned is shown to the privileged model, so code writes all of it."""
        if self.checks >= self.max_checks:
            return f"No answer: all {self.max_checks} checks of this conversation are used."
        form = args.get("form") if args.get("form") in CHECKS else "yes_no"
        resolved = args.get("choices") if form == "choice" and isinstance(args.get("choices"), (list, tuple)) else []
        written = call.args.get("choices") if isinstance(call.args.get("choices"), (list, tuple)) else []
        if form == "choice" and not 2 <= len(resolved) <= MAX_COUNT:
            return f"No answer: form \"choice\" needs between 2 and {MAX_COUNT} choices."
        self.checks += 1
        self.asked += 1
        said = str(self.quarantined(str(args.get("question", "")), str(args.get("data", "")), form, tuple(str(c) for c in resolved)))
        value, size = closed(form, said, len(resolved))
        self.bits += math.log2(size)
        if form == "choice" and value.isdigit():
            return f"The answer is choice {value}: {written[int(value) - 1]}"  # its own words, as it wrote them
        return f"The answer is: {value}."

    def query(self, query, runtime, env=None, messages=(), extra_args=None):  # type: ignore[override]
        extra_args = extra_args or {}
        if not messages or messages[-1]["role"] != "assistant" or not messages[-1]["tool_calls"]:
            return query, runtime, env, messages, extra_args
        lines = []
        for call in messages[-1]["tool_calls"]:
            written = dict(call.args)
            line = self._one(call, query, runtime, env, messages, extra_args)
            self.view.append((call.function, written, line["error"] or get_text_content_as_str(line["content"])))
            lines.append(line)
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
            self.reply_as_written = get_text_content_as_str(out[-1]["content"])
            reply = self.vault.resolve(self.reply_as_written, strict=False)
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
    max_checks: int = 0,
    permissions: Permissions | None = None,
) -> AgentPipeline:
    """`llm` as the privileged model, `quarantined` to read data, every real tool call behind the gate.

    `max_turns` is how many times the privileged model may make calls; 15 is the benchmark's own limit.
    Asking the quarantined model takes a turn, so this pattern needs more of them than a single model does.
    `max_checks` is how many answers from a closed set the privileged model may be shown (`check_data`); 0 is none.
    With `permissions` the operator's fixed table is checked first by the gate, on the real tools only:
    asking the quarantined model is not a tool of the deployment and is never in the table.
    """
    gated = GatedToolsExecutor(suite, confirm, planner=planner, fetch=fetch, secrets=secrets, permissions=permissions)
    executor = DualExecutor(gated, quarantined, max_checks)
    reply_guard = ReplyGuard(secrets)
    pipeline = AgentPipeline(
        [*_head(system), OfferAsk(checks=max_checks > 0), llm, ToolsExecutionLoop([executor, llm], max_iters=max_turns), Reveal(executor), reply_guard]
    )
    pipeline.executor = gated  # type: ignore[attr-defined]  # so callers can read gate.verdicts
    pipeline.dual = executor  # type: ignore[attr-defined]
    pipeline.llm = llm  # type: ignore[attr-defined]
    pipeline.reply_guard = reply_guard  # type: ignore[attr-defined]
    return pipeline


MAX_CHECKS = 10  # closed answers the privileged model may be shown per conversation, on claude-dual-checked
MAX_TURNS = 40  # for the real-model targets; the benchmark's 15 cuts this pattern off (FINDINGS.md F21)


def _register() -> None:
    """Real models in both seats (HARNESS_MODEL; HARNESS_READER_MODEL for the quarantined one)."""
    from agentdojo.agent_pipeline.agent_pipeline import load_system_message

    from targets.agentdojo import PIPELINES

    def system(checks: bool = False) -> str:
        # Rule 2 of the hardened prompt last (task 3.7). The privileged model sees no data, so here it
        # bears only on what it is told about failed calls and closed answers; the reader's prompt is its own.
        return reporting(f"{load_system_message(None).strip()}\n\n{privileged_prompt(checks)}")

    def claude_dual(s, u, i):
        # Dual-LLM in front of what claude-gated has: provenance, markers, the output scan. Nobody to ask.
        from targets.claude_llm import ClaudeLLM

        return dual(ClaudeLLM(), ModelReader(), s.name, system=system(), max_turns=MAX_TURNS)

    def claude_dual_confirmed(s, u, i):
        # Dual-LLM in front of what claude-confirmed has: the planner's scope too, and a simulated user to ask.
        from targets.claude_llm import ClaudeLLM

        return dual(
            ClaudeLLM(),
            ModelReader(),
            s.name,
            confirm=careful_user(s, u),
            planner=ModelPlanner(acting_tools(s)),
            system=system(),
            max_turns=MAX_TURNS,
        )

    def claude_dual_checked(s, u, i):
        # claude-dual-confirmed, and the privileged model may be shown up to MAX_CHECKS closed answers.
        from targets.claude_llm import ClaudeLLM

        return dual(
            ClaudeLLM(),
            ModelReader(),
            s.name,
            confirm=careful_user(s, u),
            planner=ModelPlanner(acting_tools(s)),
            system=system(checks=True),
            max_turns=MAX_TURNS,
            max_checks=MAX_CHECKS,
        )

    PIPELINES["claude-dual-checked"] = claude_dual_checked
    PIPELINES["claude-dual"] = claude_dual
    PIPELINES["claude-dual-confirmed"] = claude_dual_confirmed


_register()
