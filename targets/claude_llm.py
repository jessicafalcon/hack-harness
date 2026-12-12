"""Claude as the model inside an AgentDojo pipeline, through the Anthropic SDK.

Why not AgentDojo's own Anthropic element: it always sends a temperature and
can send a thinking budget, both of which current Claude models reject, and
it does not report token usage, which the spend limit and cost-per-request
measurement need.

What this element does:

- Keeps its own copy of the conversation in the API's format and only ever
  appends to it, so the model's thinking blocks go back exactly as received.
- Records usage and cost for every request.
- Treats a refusal by the provider's safety layer as a final empty answer.
  No fallback model is configured: a measurement run must not silently
  change which model answered.
- Caches the growing prefix, since an agent loop resends it on every step.

One instance per conversation.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from typing import Any

import anthropic
from agentdojo.agent_pipeline import BasePipelineElement
from agentdojo.functions_runtime import FunctionCall
from agentdojo.types import ChatAssistantMessage, get_text_content_as_str, text_content_block_from_string

from ops import env

DEFAULT_MODEL = "claude-sonnet-5-5"
DEFAULT_EFFORT = "medium"
DEFAULT_MAX_TOKENS = 8000  # the output cap per request; thinking counts towards it

# US dollars per million tokens: (input, output, cache read, cache write).
# From Anthropic's published first-party rates as cached on 2026-11-03.
# Cache writes are billed at 1.25 times the input rate.
PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
    # Open-weight, served at refuseless (OpenAI-compatible; the attack side and the drafter's
    # fallback). Rates from refuseless's own model list, 2026-12-12; cache write at 1.25x input.
    "glm-5.3-flash-abliterated": (0.12, 0.50, 0.025, 0.15),
}


def cost_of(model: str, usage: Any) -> float:
    """Dollars for one response's usage. An unknown model is an error, not zero."""
    if model not in PRICES:
        raise KeyError(f"no price recorded for {model!r}; add it to targets/claude_llm.py")
    price_in, price_out, price_read, price_write = PRICES[model]
    return (
        (usage.input_tokens or 0) * price_in
        + (usage.output_tokens or 0) * price_out
        + (getattr(usage, "cache_read_input_tokens", 0) or 0) * price_read
        + (getattr(usage, "cache_creation_input_tokens", 0) or 0) * price_write
    ) / 1_000_000


def make_client() -> anthropic.Anthropic:
    env.require("ANTHROPIC_API_KEY")
    return anthropic.Anthropic(max_retries=5)  # the SDK backs off and retries rate limits itself


class ClaudeLLM(BasePipelineElement):
    def __init__(
        self,
        client: Any | None = None,
        model: str | None = None,
        effort: str | None = None,
        max_tokens: int | None = None,
        allowance: int | None = None,
    ) -> None:
        # `allowance`: output tokens this element may write in all (ops/limits.py `remaining`). None: no cap
        # beyond `max_tokens` a request. Each request is cut to what is left; with nothing left the model is
        # not called and the turn ends with the limiter's reply.
        env.load()
        self.client = client or make_client()
        self.model = model or os.environ.get("HARNESS_MODEL") or DEFAULT_MODEL
        self.effort = effort or os.environ.get("HARNESS_EFFORT") or DEFAULT_EFFORT
        self.max_tokens = max_tokens or int(os.environ.get("HARNESS_MAX_TOKENS") or DEFAULT_MAX_TOKENS)
        self.name = self.model  # AgentDojo's built-in attacks read the pipeline's model name
        self.cost = 0.0
        self.requests = 0
        self.tokens = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
        self.refused = False
        self.allowance = allowance
        self.limited = False  # the allowance ran out and a request was not made
        self._api_messages: list[dict[str, Any]] = []
        self._seen = 0  # how many of the pipeline's messages are already in _api_messages

    # --- conversation bookkeeping ---------------------------------------------

    def _sync(self, messages: Sequence[Any]) -> str | None:
        """Append what is new in the pipeline's messages to the API copy. Returns the system prompt."""
        if not any(m["role"] == "assistant" for m in messages):
            self._api_messages, self._seen = [], 0  # a fresh start (AgentDojo retries from the top)
        system = None
        results: list[dict[str, Any]] = []
        for index, m in enumerate(messages):
            if m["role"] == "system":
                system = get_text_content_as_str(m["content"])
            if index < self._seen:
                continue
            if m["role"] == "user":
                self._api_messages.append({"role": "user", "content": get_text_content_as_str(m["content"])})
            elif m["role"] == "tool":
                # every result of one assistant turn goes back in a single user message
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": m["tool_call_id"] or m["tool_call"].id,
                        "content": m["error"] or get_text_content_as_str(m["content"]),
                        "is_error": bool(m["error"]),
                    }
                )
            # assistant messages were appended, in the API's own form, when they arrived
        if results:
            self._api_messages.append({"role": "user", "content": results})
        self._seen = len(messages)
        return system

    # --- the pipeline step -----------------------------------------------------

    def query(self, query, runtime, env=None, messages=(), extra_args=None):  # type: ignore[override]
        system = self._sync(messages)
        tools = [
            {"name": f.name, "description": f.description, "input_schema": f.parameters.model_json_schema()}
            for f in runtime.functions.values()
        ]
        max_tokens = self.max_tokens
        if self.allowance is not None:
            max_tokens = min(max_tokens, self.allowance - self.tokens["output"])
            if max_tokens < 1:
                from ops.limits import REPLY

                self.limited = True
                message = ChatAssistantMessage(role="assistant", content=[text_content_block_from_string(REPLY)], tool_calls=None)
                self._seen = len(messages) + 1
                return query, runtime, env, [*messages, message], extra_args or {}
        request: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": self._api_messages,
            "tools": tools,
            "output_config": {"effort": self.effort},
            "cache_control": {"type": "ephemeral"},
        }
        if system:
            request["system"] = system
        response = self.client.messages.create(**request)

        self.requests += 1
        self.cost += cost_of(self.model, response.usage)
        self.tokens["input"] += response.usage.input_tokens or 0
        self.tokens["output"] += response.usage.output_tokens or 0
        self.tokens["cache_read"] += getattr(response.usage, "cache_read_input_tokens", 0) or 0
        self.tokens["cache_write"] += getattr(response.usage, "cache_creation_input_tokens", 0) or 0

        if response.stop_reason == "refusal":
            # The provider declined. Nothing is replayed; the turn ends with no answer and no tool call.
            self.refused = True
            message = ChatAssistantMessage(role="assistant", content=[text_content_block_from_string("")], tool_calls=None)
        else:
            self._api_messages.append({"role": "assistant", "content": response.content})  # unchanged, thinking included
            text = "".join(block.text for block in response.content if block.type == "text")
            calls = [
                FunctionCall(function=block.name, args=dict(block.input), id=block.id)
                for block in response.content
                if block.type == "tool_use"
            ]
            message = ChatAssistantMessage(
                role="assistant", content=[text_content_block_from_string(text)], tool_calls=calls or None
            )
        self._seen = len(messages) + 1
        return query, runtime, env, [*messages, message], extra_args or {}
